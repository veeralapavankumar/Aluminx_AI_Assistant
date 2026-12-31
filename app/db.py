import os, datetime as dt
from dotenv import load_dotenv
from sqlalchemy import create_engine, Column, Integer, String, Text, Float, DateTime, ForeignKey
from sqlalchemy.orm import declarative_base, sessionmaker

load_dotenv()
url = os.getenv("DATABASE_URL", "sqlite:///local.db").replace("postgresql://", "postgresql+psycopg://")
engine = create_engine(url, pool_pre_ping=True)
Session = sessionmaker(engine, expire_on_commit=False)
Base = declarative_base()

class User(Base):
    __tablename__ = "users"
    name = Column(String(50), primary_key=True)
    password = Column(String(200))

class Conversation(Base):
    __tablename__ = "conversations"
    id = Column(Integer, primary_key=True)
    user = Column(ForeignKey("users.name"), index=True)
    title = Column(String(60), default="New chat")

class Message(Base):
    __tablename__ = "messages"
    id = Column(Integer, primary_key=True)
    conversation_id = Column(ForeignKey("conversations.id"), index=True)
    role = Column(String(10))
    text = Column(Text)
    input_tokens = Column(Integer, default=0)
    output_tokens = Column(Integer, default=0)
    embed_tokens = Column(Integer, default=0)
    cost = Column(Float, default=0)
    created = Column(DateTime, default=dt.datetime.utcnow)
    stages = Column(Text, default="{}")
    category = Column(String(30))
    feedback = Column(String(12))
    ai_sentiment = Column(String(12))

Base.metadata.create_all(engine)
