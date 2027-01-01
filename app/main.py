import os, io, json, hmac, hashlib, secrets, logging, collections
from fastapi import FastAPI, HTTPException, Header, Depends, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from .db import Session, User, Conversation, Message
from pypdf import PdfReader
from docx import Document
from .agent import answer, recommend, llm

app = FastAPI()
SECRET = os.environ["APP_SECRET"].encode()

class Login(BaseModel):
    name: str = Field(min_length=3, max_length=40, pattern=r"^\w+$")
    password: str = Field(min_length=6, max_length=100)

class Ask(BaseModel):
    text: str = Field(min_length=1, max_length=2000)

def sign(name):
    return hmac.new(SECRET, name.encode(), hashlib.sha256).hexdigest()

def hashed(password, salt):
    return salt + "$" + hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 200_000).hex()

def current_user(authorization: str = Header("")):
    name, _, sig = authorization.partition(":")
    if not hmac.compare_digest(sig.encode(), sign(name).encode()):
        raise HTTPException(401, "Please log in again")
    return name

def owned(db, cid, user):
    c = db.get(Conversation, cid)
    if not c or c.user != user:
        raise HTTPException(404, "Chat not found")
    return c

@app.get("/")
def home():
    return FileResponse("static/index.html")

@app.post("/login")
def login(body: Login):
    with Session() as db:
        u = db.get(User, body.name)
        if not u:   # first login creates the account
            db.add(User(name=body.name, password=hashed(body.password, secrets.token_hex(8))))
            db.commit()
        elif not hmac.compare_digest(u.password, hashed(body.password, u.password.split("$")[0])):
            raise HTTPException(401, "Wrong password")
    return {"token": f"{body.name}:{sign(body.name)}"}

@app.get("/chats")
def chats(user=Depends(current_user)):
    with Session() as db:
        rows = db.query(Conversation).filter_by(user=user).order_by(Conversation.id.desc())
        return [{"id": c.id, "title": c.title} for c in rows]

@app.post("/chats")
def new_chat(user=Depends(current_user)):
    with Session() as db:
        c = Conversation(user=user)
        db.add(c); db.commit()
        return {"id": c.id}

def failure(e):
    if getattr(e, "code", None) == 429:
        return HTTPException(429, "AI limit reached (per minute or monthly budget). Please try again later.")
    return HTTPException(502, "The AI or jobs service didn't respond. Please try again in a minute.")

def as_dict(m):
    keys = ("id", "role", "text", "input_tokens", "output_tokens", "embed_tokens", "cost", "feedback")
    return {k: getattr(m, k) for k in keys}

def totals(stages):
    e = stages.get("embed", {}).get("in", 0)
    return dict(input_tokens=sum(s["in"] for s in stages.values()) - e,
                output_tokens=sum(s["out"] for s in stages.values()), embed_tokens=e,
                cost=sum(s["cost"] for s in stages.values()), stages=json.dumps(stages))

@app.get("/chats/{cid}")
def messages(cid: int, user=Depends(current_user)):
    with Session() as db:
        owned(db, cid, user)
        return [as_dict(m) for m in db.query(Message).filter_by(conversation_id=cid).order_by(Message.id)]

def save(db, c, question, text, stages, category):
    if c.title == "New chat":
        c.title = question[:40]
    reply = Message(conversation_id=c.id, role="assistant", text=text, category=category, **totals(stages))
    db.add(Message(conversation_id=c.id, role="user", text=question))
    db.add(reply); db.commit()
    return as_dict(reply)

@app.post("/chats/{cid}")
def send(cid: int, body: Ask, user=Depends(current_user)):
    with Session() as db:
        c = owned(db, cid, user)
        last = db.query(Message).filter_by(conversation_id=cid).order_by(Message.id.desc()).limit(10).all()
        try:
            result = answer(body.text, [(m.role, m.text) for m in reversed(last)])
        except Exception as e:
            logging.error("answer failed: %s", type(e).__name__)   # never log the MCP link
            raise failure(e)
        return save(db, c, body.text, *result)

@app.post("/chats/{cid}/resume")
def resume(cid: int, file: UploadFile, user=Depends(current_user)):
    data = file.file.read(5_000_001)
    name = (file.filename or "").lower()
    if len(data) > 5_000_000 or not name.endswith((".pdf", ".docx")):
        raise HTTPException(400, "Upload a PDF or DOCX under 5 MB.")
    with Session() as db:
        c = owned(db, cid, user)
        try:
            if name.endswith(".pdf"):
                text = "\n".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(data)).pages)
            else:
                d = Document(io.BytesIO(data))
                cells = [x.text for t in d.tables for r in t.rows for x in r.cells]
                text = "\n".join([p.text for p in d.paragraphs] + cells)
            if len(text.strip()) < 100:
                raise HTTPException(400, "No readable text found. Scanned resumes aren't supported.")
            reply, stages = recommend(text)
        except HTTPException:
            raise
        except Exception as e:
            logging.error("resume failed: %s %s", type(e).__name__, str(e)[:300])
            raise failure(e)
        return save(db, c, "Uploaded my resume", reply, stages, "Jobs")

class Feedback(BaseModel):
    value: str = Field(pattern="^(Happy|Neutral|Not happy)$")

@app.post("/messages/{mid}/feedback")
def feedback(mid: int, body: Feedback, user=Depends(current_user)):
    with Session() as db:
        msg = db.get(Message, mid)
        if not msg or msg.role != "assistant":
            raise HTTPException(404, "Message not found")
        owned(db, msg.conversation_id, user)
        msg.feedback = body.value
        db.commit()

def evaluate(db):
    """AI sentiment only for replies without human feedback."""
    pending = db.query(Message).filter_by(role="assistant", feedback=None, ai_sentiment=None).limit(20).all()
    if not pending:
        return
    items = []
    for m in pending:
        near = db.query(Message).filter(Message.conversation_id == m.conversation_id,
                Message.id >= m.id - 1, Message.id <= m.id + 2).order_by(Message.id)
        items.append({"id": m.id, "talk": [f"{x.role}: {x.text[:300]}" for x in near]})
    stages = {}
    out = llm(stages, "sentiment", json.dumps(items),
        'For each item judge the user\'s likely satisfaction with the reply. '
        'Return JSON {"results":[{"id":1,"sentiment":"Happy"|"Neutral"|"Not happy"}]}', True)
    found = {r["id"]: r["sentiment"] for r in out["results"]}
    for m in pending:
        m.ai_sentiment = found.get(m.id, "Neutral")
    first = pending[0]
    all_stages = {**json.loads(first.stages), **stages}
    for k, v in totals(all_stages).items():
        setattr(first, k, v)
    db.commit()

@app.get("/dashboard")
def dashboard_page():
    return FileResponse("static/dashboard.html")

@app.get("/stats")
def stats(x_admin_key: str = Header("")):
    key = os.getenv("ADMIN_KEY", "")
    if not key or not hmac.compare_digest(x_admin_key.encode(), key.encode()):
        raise HTTPException(401, "Wrong admin key")
    with Session() as db:
        try:
            evaluate(db)
        except Exception as e:
            db.rollback()
            logging.error("sentiment failed: %s", type(e).__name__)
        rows = db.query(Message).filter_by(role="assistant").all()
        count = lambda values: dict(collections.Counter(v for v in values if v))
        chats, stage_cost = {}, collections.Counter()
        for m in rows:
            c = chats.setdefault(m.conversation_id, dict(chat=m.conversation_id, queries=0, input=0, output=0, cost=0))
            c["queries"] += 1; c["input"] += m.input_tokens; c["output"] += m.output_tokens; c["cost"] += m.cost
            for name, s in json.loads(m.stages).items():
                stage_cost[name] += s["cost"]
        return {"Totals": {"Conversations": len(chats), "Queries": len(rows),
                    "Tokens": sum(m.input_tokens + m.output_tokens + m.embed_tokens for m in rows),
                    "Cost (USD)": round(sum(m.cost for m in rows), 6)},
                "Question types": count(m.category for m in rows),
                "Human Provided": count(m.feedback for m in rows),
                "AI Evaluated": count(None if m.feedback else m.ai_sentiment for m in rows),
                "Cost by stage (USD)": {k: round(v, 6) for k, v in stage_cost.items()},
                "conversations": list(chats.values())}
