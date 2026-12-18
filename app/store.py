import json
from pathlib import Path
from app.db import connect_db
DATA = Path(__file__).resolve().parent.parent / "data"


RESUME = (DATA / "resume.md").read_text(encoding="utf-8")

conn = connect_db()

def short_salary(v: dict) -> str:
    sign = {"RUB": "₽", "USD": "$", "EUR": "€", "KZT": "₸"}[v["currency"]]
    return f"{v['salary_from']:,}-{v['salary_to']:,} {sign}".replace(",", " ")

def card(v: dict) -> dict:
    return {"id": v["id"], "title": v["title"], "company": v["company"], "format": v["format"], "salary": short_salary(v)}