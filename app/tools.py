import json
from app.embeddings import embed
from app.store import RESUME, card, conn
import numpy as np
from app.rag import search_notes


TOOLS = [
    {
        "name": "filter_vacancies",
        "description": "Отфильтровать вакансии из базы по точным условиям: минимальная зарплата, валюта, формат работы, слово в тексте. Возвращает ВСЕ подходящие - используй, когда нужно посчитать вакансии или нужны точные условия.",
        "input_schema": {
            "type": "object",
            "properties": {
                "min_salary": {"type": "integer", "description": "Нижняя граница зарплаты"},
                "currency": {"type": "string", "enum": ["USD", "KZT", "RUB"]},
                "format": {"type": "string", "enum": ["удалённо", "гибрид", "офис"]},
                "keyword": {"type": "string", "description": "Слово которое должно быть в названии, например Go или RAG"},
            }
        }
    },
    {
        "name": "get_resume",
        "description": "Вернуть пользователю его резюме. Вызывай когда надо сравнить резюме и вакансию или написать сопроводительное письмо",
        "input_schema": {"type": "object","properties": {}}
    },
    {
        "name": "get_vacancy",
        "description": "Вернуть полный текст вакансии по id",
        "input_schema": {"type": "object","properties": {
            "vacancy_id": {"type": "integer"},
            },
        "required": ["vacancy_id"],
        }
    },
    {
        "name": "add_application",
        "description": "Добавить отклик в трекер откликов. Вызывай только когда пользователь попросит откликнуться или добавить вакансию в трекер",
        "input_schema": {
            "type": "object",
            "properties": {
                "company": {"type": "string"},
                "position": {"type": "string"},
                "vacancy_id": {"type": "integer", "description": "id вакансии из базы, если она там есть"},
                "notes": {"type": "string", "description": "Короткая заметка: почему подходит, на что обратить внимание"},
            },
            "required": ["company", "position"]
        }
    },
    {
        "name": "list_applications",
        "description": "Показать все отклики пользователя из трекера",
        "input_schema": {"type": "object","properties": {}}
    },
    {
        "name": "update_application_status",
        "description": "Поменять статус отклика пользователя",
        "input_schema": {"type": "object","properties": {
            "application_id": {"type": "integer"},
            "status": {"type": "string", "enum": ["sent", "interview", "offer", "reject"]},
        },
        "required": ["application_id", "status"],
        },
    },
    {
        "name": "delete_application",
        "description": "Удалить отклик пользователя",
        "input_schema": {"type": "object","properties": {
            "application_id": {"type": "integer"},
            },
        "required": ["application_id"],
        }
    },
    {
        "name": "search_vacancies",
        "description": "Найти вакансии по смыслу запроса. Вызывай когда пользователь описывает вакансию словами. Возвращает самые похожие а не все подходящие",
        "input_schema": {"type": "object","properties": {
            "query": {"type": "string", "description": "Что ищет, своими словами"},
            "limit": {"type": "integer", "description": "Сколько вакансий вернуть, по умолчанию 5"}
        },
        "required": ["query"]
        }
    },
    {
        "name": "search_notes",
        "description": "Найти в заметках пользователя с прошлых собеседований, что спрашивали в компании: вопросы, задачи, этапы. Вызывай на вопросы про подготовку к собеседованию и про конкретные компании",
        "input_schema": {"type": "object",
                         "properties": {"query": {"type": "string", "description": "Что ищем, например вопросы по компании или 'Вопросы про RAG'"}},
                         "required": ["query"]
        }
    }
]

def filter_vacancies(min_salary = None, currency = None, format = None, keyword = None):
    sql_query = "SELECT id, title, company, format, salary_from, salary_to, currency FROM vacancies WHERE true"
    params = []

    if min_salary is not None:
        sql_query += " AND salary_to >= %s"
        params.append(min_salary)
    if currency:
        sql_query += " AND currency = %s"
        params.append(currency)
    if format:
        sql_query += " AND format = %s"
        params.append(format)
    if keyword:
        sql_query += " AND (title ILIKE %s OR text ILIKE %s)"
        params += [f"%{keyword}%", f"%{keyword}%"]

    rows = conn.execute(sql_query + " ORDER BY id", params).fetchall()
    return [card(r) for r in rows]

def get_resume():
    return RESUME

def get_vacancy(vacancy_id):
    row = conn.execute("SELECT text FROM vacancies WHERE id = %s", (vacancy_id,)).fetchone()
    return row["text"] if row else "Вакансия не найдена"

def add_application(company, position, vacancy_id = None, notes=""):
    row = conn.execute(
        """
        INSERT INTO applications (company, position, vacancy_id, notes)
        VALUES (%s, %s, %s, %s) RETURNING id, company, position, vacancy_id, status, notes
        """, (company, position, vacancy_id, notes)
    ).fetchone()
    return {"added": row}

def list_applications():
    return conn.execute(
        "SELECT id, company, position, vacancy_id, status, notes FROM applications ORDER BY id DESC").fetchall()

def update_application_status(application_id, status):
    return conn.execute(
        "UPDATE applications SET status = %s WHERE id = %s RETURNING *", (status, application_id)
    ).fetchone()

def delete_application(application_id):
    return conn.execute(
        "DELETE FROM applications WHERE id = %s RETURNING id", (application_id,)).fetchone()

def search_vacancies(query, limit=5):
    query_vector = np.array(embed([query])[0])

    rows = conn.execute(
        """
        SELECT id, title, company, format, salary_from, salary_to, currency, 1 - (embedding <=> %s) AS similarity
        FROM vacancies ORDER BY embedding <=> %s
        LIMIT %s
        """,
        (query_vector, query_vector, limit)
    ).fetchall()

    return [{**card(r), "similarity": round(r["similarity"], 2)} for r in rows]


FUNCTIONS = {
    "filter_vacancies": filter_vacancies,
    "get_resume": get_resume,
    "get_vacancy": get_vacancy,
    "add_application": add_application,
    "list_applications": list_applications,
    "update_application_status": update_application_status,
    "delete_application": delete_application,
    "search_vacancies": search_vacancies,
    "search_notes": search_notes,
}

def run_tool(name:str, args: dict) -> str:
    result = FUNCTIONS[name](**args)
    return result if isinstance(result, str) else json.dumps(result, ensure_ascii=False, default=str)

