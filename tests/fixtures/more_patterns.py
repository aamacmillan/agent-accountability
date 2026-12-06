"""Additional static patterns. Parsed, not imported."""


def function_tool(fn=None):
    def deco(func):
        return func

    if callable(fn):
        return deco(fn)
    return deco


class FastMCP:
    def __init__(self, name):
        self.name = name

    def tool(self, fn=None):
        def deco(func):
            return func

        if callable(fn):
            return deco(fn)
        return deco


billing = FastMCP("billing")


@function_tool
def get_balance(account: str) -> str:
    return account


@billing.tool()
def charge_card(amount: int) -> int:
    return amount


FLAT = {"type": "function", "name": "flat_fn", "description": "Flat tool.", "parameters": {}}

schema = {"type": "object"}
EXPR = {"name": "expr_schema", "description": "Schema is a name.", "input_schema": schema}


def web_query(q: str) -> str:
    return q


registered = StructuredTool.from_function(func=web_query)


def list_tools():
    return [types.Tool(name="listed_tool")]


def dispatch_tool(name, arguments):
    match name:
        case "from_match":
            return arguments
    return None


def on_event(block):
    if block.function.name == "from_attr":
        return None
    if block.name == "from_name_attr":
        return None
    return None
