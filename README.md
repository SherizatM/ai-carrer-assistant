<img width="1160" height="527" alt="image" src="https://github.com/user-attachments/assets/144c7e50-9185-48cd-a8d6-e0c65ef104a0" /># AI-карьерный ассистент

Чат-ассистент для поиска работы в IT. Ищет вакансии в базе, сравнивает их с резюме, пишет сопроводительные письма, отвечает по заметкам с прошлых собеседований и ведёт трекер откликов.

Учебный проект по AI Engineering: LLM-агент на LangGraph с tool calling, гибридный RAG на pgvector, structured output, трейсинг стоимости, автоматические evals и MCP-серверы на Python и Go.

## Возможности

- **Агент с инструментами** — 9 инструментов: поиск и фильтрация вакансий, резюме, заметки, трекер откликов.
- **Подтверждение опасных действий** — добавить, изменить или удалить отклик агент может только после «да» от пользователя (проверка в графе, а не только в промпте).
- **Гибридный RAG по заметкам** — векторный поиск (bge-m3 + pgvector) и полнотекстовый (PostgreSQL `tsvector`), результаты объединяются через Reciprocal Rank Fusion. В ответе указывается файл-источник.
- **Семантический поиск вакансий** по эмбеддингам и точная фильтрация по зарплате, формату и ключевому слову.
- **Разбор вакансии** через structured output: навыки, грейд, процент совпадения с резюме, сильные стороны, пробелы и вопросы работодателю.
- **Стриминг** ответа и вызовов инструментов в веб-интерфейс (SSE).
- **Трейсинг** — каждый шаг агента пишется в таблицу `traces`: токены, стоимость в $, вызванные инструменты, время.
- **Evals** — набор тест-кейсов с проверкой вызовов инструментов и LLM-судьёй на галлюцинации.
- **MCP** — инструменты доступны в Claude Desktop и других MCP-клиентах (сервер на Python и отдельный сервер статистики на Go).

## Стек

Python 3.12+, FastAPI, LangGraph, LangChain Anthropic, Anthropic SDK, PostgreSQL 17 + pgvector, Ollama (bge-m3), MCP Python SDK, Go + pgx, ванильный JS.

## Архитектура

```
web (HTML/JS) ──SSE──▶ FastAPI ──▶ LangGraph-агент ──▶ Claude API
                                       │
                                       ▼ tools
                           PostgreSQL + pgvector ◀── Ollama (эмбеддинги)
                                       ▲
             MCP-клиент ──▶ mcp_server.py / go-mcp
```

Граф агента: `model → (tools | ask_confirm) → model → … → END`. Лимит — 8 шагов.

## Быстрый старт

Нужны: [uv](https://docs.astral.sh/uv/), Docker, [Ollama](https://ollama.com/) и ключ Anthropic API.

```bash
git clone https://github.com/SherizatM/ai-career-assistant.git
cd ai-career-assistant

# 1. Переменные окружения
cp .env.example .env          # впиши свой ANTHROPIC_API_KEY

# 2. База и модель эмбеддингов
docker compose up -d
ollama pull bge-m3

# 3. Зависимости и данные
uv sync
uv run python -m app.seed     # загрузит вакансии и проиндексирует заметки

# 4. Запуск
uv run uvicorn app.main:app --reload
```

Открой http://localhost:8000.

### Переменные окружения

| Переменная | По умолчанию | Описание |
|---|---|---|
| `ANTHROPIC_API_KEY` | — | Ключ Anthropic API |
| `MODEL` | `claude-sonnet-5-5` | Модель агента |
| `DATABASE_URL` | `postgresql://postgres:secret@localhost:5434/ai_chat` | PostgreSQL |
| `OLLAMA_URL` | `http://localhost:11434` | Ollama |
| `EMBED_MODEL` | `bge-m3` | Модель эмбеддингов (1024 измерения) |

## Примеры запросов

- «Найди вакансии AI-инженера на удалёнке и скажи, какая лучше подходит под моё резюме»
- «Какие вакансии с зарплатой от 3000 $?»
- «Что спрашивали на собесе в Степь Логистик?»
- «Напиши сопроводительное к вакансии #8»
- «Добавь отклик на #8» → агент переспросит → «да»

## Evals

```bash
uv run python -m evals.run
```

Кейсы лежат в `evals/cases.json`. Проверяется, что агент вызвал нужные инструменты, упомянул нужные id, не добавил отклик без подтверждения, а LLM-судья (Haiku) сверяет каждый факт ответа с данными из инструментов.

## MCP

### Python-сервер (вакансии, заметки, отклики — только чтение)

Пример конфига для Claude Desktop (`claude_desktop_config.json`):

```json
{
  "mcpServers": {
    "career-assistant": {
      "command": "uv",
      "args": ["--directory", "/path/to/ai-career-assistant", "run", "mcp_server.py"]
    }
  }
}
```

### Go-сервер (статистика откликов по статусам)

```bash
cd go-mcp
go build -o applications-mcp .
```

```json
{
  "mcpServers": {
    "application-stats": {
      "command": "/path/to/ai-career-assistant/go-mcp/applications-mcp",
      "env": { "DATABASE_URL": "postgresql://postgres:secret@localhost:5434/ai_chat" }
    }
  }
}
```

## Структура

```
app/
  agent.py       LangGraph-агент, системный промпт, подтверждение действий
  tools.py       инструменты агента и их JSON-схемы
  rag.py         нарезка заметок и гибридный поиск (вектор + full-text + RRF)
  embeddings.py  эмбеддинги через Ollama
  db.py          подключение и схема БД
  store.py       общее соединение, резюме, форматирование карточек
  tracing.py     логирование токенов и стоимости
  main.py        FastAPI: чат (SSE), вакансии, разбор, отклики
  seed.py        загрузка данных
data/            демо-вакансии, резюме, заметки с собеседований
evals/           тест-кейсы и прогон
go-mcp/          MCP-сервер статистики на Go
web/             фронтенд
mcp_server.py    MCP-сервер на Python
```

## Ограничения и планы

- Одно соединение с БД на всё приложение — для учебного проекта достаточно, для нагрузки нужен пул.
- Нет авторизации: проект рассчитан на локальный запуск одним пользователем.
- История чата хранится только в браузере.

## Лицензия

MIT
