"""Job ranking in plain Python: no model call, same input gives the same score."""
import re, json

SKILLS = ["python", "java", "javascript", "typescript", "sql", "react", "node.js", "fastapi", "django", "flask",
    "machine learning", "deep learning", "nlp", "llm", "rag", "generative ai", "langchain", "langgraph", "mcp",
    "pytorch", "tensorflow", "pandas", "docker", "kubernetes", "aws", "azure", "gcp", "git", "rest api",
    "chromadb", "vector database", "power bi", "excel", "statistics", "data analysis"]
URL = re.compile(r"https?://[^\s\"')\]<>]+")

def has(skill, text):
    return re.search(rf"(?<![\w]){re.escape(skill.lower())}(?![\w])", text.lower()) is not None

def find_dicts(x):
    if isinstance(x, dict):
        if any(k in x for k in ("url", "link", "job_url", "apply_link")):
            return [x]
        x = list(x.values())
    return [d for i in x for d in find_dicts(i)] if isinstance(x, list) else []

def parse(raw):
    """Accepts one portal response: JSON, or text blocks that each contain a link."""
    try:
        items = find_dicts(json.loads(raw))
        return [{"title": str(d.get("title") or d.get("job_title") or "Job"),
                 "company": str(d.get("company") or d.get("company_name") or ""),
                 "location": str(d.get("location") or ""),
                 "url": d.get("url") or d.get("link") or d.get("job_url") or d.get("apply_link"),
                 "text": json.dumps(d)} for d in items]
    except ValueError:
        jobs = []
        for block in re.split(r"\n\s*\n|\n(?=\s*\d+[.)]\s)", raw):
            link = URL.search(block)
            if link:
                title = re.sub(r"^[\s\d.)#*-]+|\*", "", block.strip().split("\n")[0])
                jobs.append({"title": title[:100], "company": "", "location": "", "url": link[0], "text": block})
        return jobs

def score(job, profile):
    text = job["text"]
    mine = {s.lower() for s in profile.get("skills", [])}
    wanted = {s for s in SKILLS + list(mine) if has(s, text)}
    matched, missing = sorted(wanted & mine), sorted(wanted - mine)
    skill = len(matched) / max(len(wanted), 3)
    need = re.search(r"(\d+)\s*(?:\+|-\s*\d+)?\s*(?:years|yrs)", text.lower())
    gap = max(0, int(need[1]) - float(profile.get("experience_years") or 0)) if need else 0
    experience = max(0, 1 - gap / 3)
    words = set(re.findall(r"\w+", " ".join(profile.get("target_roles", [])).lower()))
    role = len(words & set(re.findall(r"\w+", job["title"].lower()))) / max(len(words), 1)
    total = round(60 * skill + 25 * experience + 15 * min(1, role * 2))
    return dict(job, score=total, matched=matched, missing=missing[:6],
                years=int(need[1]) if need else None)

def rank(profile, responses, top=5):
    unique = {j["url"]: j for raw in responses for j in parse(raw)}
    return sorted((score(j, profile) for j in unique.values()), key=lambda j: -j["score"])[:top]
