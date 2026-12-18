from fastapi import FastAPI,HTTPException
from fastapi.staticfiles import StaticFiles
from anthropic import APIError
from pydantic import BaseModel
import json
from pathlib import Path
from fastapi.responses import StreamingResponse
from app.store import RESUME, card, conn
from app.agent import client, MODEL, run_agent, SYSTEM

app = FastAPI()

class ChatRequest(BaseModel):
    messages: list[dict]

def event(data: dict) -> str:
    return f"data: {json.dumps(data, ensure_ascii= False)}\n\n"

@app.post("/api/chat")
def chat(request: ChatRequest):
    def events():
        try:
            for e in run_agent(request.messages):
                yield event(e)
        except APIError as e:
            yield event({"type": "error", "message": e.message})
        yield event({"type": "done"})
    return StreamingResponse(events(), media_type="text/event-stream")

@app.get("/api/vacancies")
def list_vacancies():
    rows = conn.execute("SELECT id, title, company, city, format, salary_from, salary_to, currency FROM vacancies ORDER by id").fetchall()
    return [{**card(r), "city": r["city"]} for r in rows]


@app.get("/api/vacancies/{vacancy_id}")
def get_vacancy(vacancy_id: int):
    row = conn.execute("SELECT id, title, company, format, salary_from, salary_to, currency, experience, text FROM vacancies WHERE id = %s", (vacancy_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Вакансия не найдена")
    return row

@app.get("/api/resume")
def get_resume():
    return {"text": RESUME}

@app.get("/api/applications")
def list_applications():
    return conn.execute(
        "SELECT id, company, position, vacancy_id, status, notes FROM applications ORDER by id DESC"
    ).fetchall()


class Match(BaseModel):
    score: int
    strengths: list[str]
    gaps: list[str]
    questions: list[str]

class VacancyAnalysis(BaseModel):
    title: str
    company: str
    salary_from: int | None
    salary_to: int | None
    currency: str | None
    format: str | None
    skills: list[str]
    seniority: str
    match: Match

class AnalyzeRequest(BaseModel):
    text: str

@app.post("/api/vacancies/analyze")
def analyze_vacancy(req: AnalyzeRequest) -> VacancyAnalysis:
    response = client.messages.parse(
        model = MODEL,
        max_tokens = 1500,
        system = SYSTEM,
        messages = [
            {"role": "user", "content":"Разбери вакансию и сравни ее с резюме. Оценку score давай честно. Также дай 3 вопроса которые стоит задать работодателю на собеседовании\n\n"
             f"<vacancy>\n{req.text}\n\n</vacancy>\n\n<resume>{RESUME}</resume>\n\n"}
        ],
        output_format = VacancyAnalysis,
    )
    return response.parsed_output






app.mount("/", StaticFiles(directory=Path(__file__).resolve().parent.parent / "web", html=True), name="web")
