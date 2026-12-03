"""Conexão com o MongoDB e utilitários de conversão."""
import os
from datetime import date, datetime

from dotenv import load_dotenv
from pymongo import MongoClient, ReturnDocument

load_dotenv()


def get_db():
    client = MongoClient(os.getenv("MONGO_URI", "mongodb://127.0.0.1:27017"),
                         serverSelectionTimeoutMS=8000)
    return client[os.getenv("MONGO_DB", "universidade")]


def to_dt(v):
    """O driver não grava datetime.date; converte para datetime (00:00)."""
    if isinstance(v, date) and not isinstance(v, datetime):
        return datetime(v.year, v.month, v.day)
    return v


def clean(d):
    """Remove campos None (no Mongo, ausência de campo = NULL)."""
    return {k: v for k, v in d.items() if v is not None}


def next_seq(db, nome):
    """Equivalente ao SERIAL/SEQUENCE do PostgreSQL (coleção `counters`)."""
    return db.counters.find_one_and_update(
        {"_id": nome}, {"$inc": {"seq": 1}}, upsert=True,
        return_document=ReturnDocument.AFTER)["seq"]
