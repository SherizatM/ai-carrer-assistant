from mcp.server.mcpserver import MCPServer

from app import tools

mcp = MCPServer("career-assistant")

@mcp.tool()
def search_vacancies(query: str, limit: int = 5) -> list[dict]:
    return tools.search_vacancies(query, limit)

@mcp.tool()
def get_vacancy(vacancy_id: int) -> str:
    return tools.get_vacancy(vacancy_id)

@mcp.tool()
def search_notes(query: str) -> list[dict]:
    return tools.search_notes(query)

@mcp.tool()
def list_applications() -> list[dict]:
    return tools.list_applications()

@mcp.tool()
def filter_vacancies(min_salary: int | None = None, currency: str | None = None,
                     format: str | None = None, keyword: str | None = None) -> list[dict]:
    return tools.filter_vacancies(min_salary, currency, format, keyword)

if __name__ == "__main__":
    mcp.run()