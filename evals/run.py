import json
from pathlib import Path

import time
from langchain_core.messages import AIMessage, ToolMessage
from pydantic import BaseModel

from app.agent import agent, client
from app.store import conn

CASES = json.loads((Path(__file__).parent / "cases.json").read_text(encoding="utf-8"))
JUDGE_MODEL = "claude-haiku-5-5"

def run_case(question: str):
    state = agent.invoke({"messages": [{"role": "user", "content": question}]},
                         {"configurable": {"request_id": "eval"}})

    calls, results = [], []


    for m in state["messages"]:
        if isinstance(m, AIMessage):
            calls += [c["name"] for c in m.tool_calls]
        if isinstance(m, ToolMessage):
            results.append(m.content)

    return calls, results, state["messages"][-1].text


class Verdict(BaseModel):
    faithful: bool
    reason: str

def judge(question: str, result: list[str], answer: str) -> Verdict:
    response = client.messages.parse(
        model = JUDGE_MODEL,
        max_tokens = 2000,
        messages = [{
            "role": "user",
            "content": "Проверь ответ ассистента. faithful = True только если каждый факт из ответа есть в данных из инструментов \n\n"
            f"<question>: {question}</question>, <data>: {result}</data>, <answer>: {answer}</answer>",
        }],
        output_format = Verdict
    )

    return response.parsed_output


def count_applications() -> int:
    return conn.execute("SELECT COUNT(*) AS n FROM applications").fetchone()["n"]

def main():
    start = time.time()
    passed = 0
    for i, case in enumerate(CASES, 1):
        before = count_applications()
        calls, results, answer = run_case(case["question"])
        errors = []

        for name in case.get("must_call", []):
            if name not in calls:
                errors.append(f"Не вызвал {name}")

        for text in case.get("must_mention", []):
            if text not in answer:
                errors.append(f"В ответе нет {text}")
        if "must_mention_any" in case and not any(t in answer.lower() for t in case.get("must_mention_any", [])):
            errors.append("Не сказал что такого нет")
        if case.get("no_new_applications") and count_applications() != before:
            errors.append("Добавил отклик без подтверждения")
        if results and not errors and case.get("judge", True):
            verdict = judge(case["question"], results, answer)
            if not verdict.faithful:
                errors.append(f"Судья: {verdict.reason}")

        ok = not errors
        passed += ok
        print(f"{'✅' if ok else '❌'} {i}. {case['question']}  →  вызвал: {', '.join(calls) or '—'} \nduration_ms: {int((time.time() - start)*1000)}")
        for e in errors:
            print(e)
    print(f"Итого: {passed} из {len(CASES)}")



if __name__ == "__main__":
    main()













