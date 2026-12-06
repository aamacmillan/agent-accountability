"""Fixture corpus for the static inventory. It is parsed, not imported."""


def tool(fn=None, name=None):
    def deco(func):
        return func

    if callable(fn):
        return deco(fn)
    return deco


class mcp:
    @staticmethod
    def tool(fn=None, name=None):
        def deco(func):
            return func

        if callable(fn):
            return deco(fn)
        return deco


class server:
    @staticmethod
    def call_tool():
        def deco(fn):
            return fn

        return deco


class BaseTool:
    pass


@tool
def search_docs(query: str) -> str:
    return query


@tool("order_lookup")
def lookup(order_id: str) -> str:
    return order_id


@tool(name="kw_tool")
def kw_fn() -> str:
    return "x"


@mcp.tool()
def read_policy(topic: str) -> str:
    return topic


@mcp.tool(name="named_mcp")
def mcp_named() -> str:
    return "y"


@server.call_tool()
async def handle(name: str, arguments: dict):
    if name == "ping":
        return {"ok": True, "arguments": arguments}
    return None


class SearchTool(BaseTool):
    name = "web_search"


class AnnotatedTool(BaseTool):
    name: str = "annotated_tool"


class Weird(BaseTool):
    pass


def build():
    return Tool(name="calculator", func=search_docs)


def register():
    return StructuredTool.from_function(search_docs, name="structured_search")


OPENAI_TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "get_weather",
            "parameters": {"type": "object"},
        },
    }
]

ANTHROPIC_TOOLS = [
    {
        "name": "get_time",
        "description": "Current time.",
        "input_schema": {"type": "object", "properties": {}},
    }
]


def handle_tool_call(tool_name, arguments):
    if tool_name == "get_weather":
        return arguments
    return None


def run_search(query: str) -> str:
    return search_docs(query)


def use_lookup(order_id: str) -> str:
    return lookup(order_id)
