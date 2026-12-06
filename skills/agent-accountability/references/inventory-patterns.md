# Inventory patterns

`inventory.py` uses the Python `ast` module. It does not import the target and it does not run it. A tool registered with `dir()`, `getattr`, or a string built at runtime is absent from the list. Every report includes that note.

## Python definitions

| Kind | What is matched |
| --- | --- |
| `langchain_style_tool` | A function decorated with `@tool`, `@tool("name")`, `@tool(name="name")`, or `@something.tool` when the object is not `mcp`, `server`, `app`, and not a name assigned from `FastMCP(...)`. |
| `function_tool` | `@function_tool` or `@function_tool(...)` from the OpenAI Agents SDK shape. |
| `mcp_tool` | `@mcp.tool`, `@server.tool`, `@app.tool`, `@billing.tool` when `billing = FastMCP(...)`, and each `name == "literal"` or `match`/`case` string branch inside an `@server.call_tool` handler. |
| `mcp_handler` | The function decorated with `@server.call_tool` or `@mcp.call_tool`. |
| `openai_tool` | A dict with `"type": "function"` and a nested `"function": {"name": ...}`, or a flat dict `{"type": "function", "name": ...}`. |
| `anthropic_tool` | A dict with a string `"name"` and an `"input_schema"` value. The schema value may be any expression, including a name. |
| `tool_class` | A class whose base is `BaseTool` or `StructuredTool`. The name is the string assigned to `name`, or the class name when that assignment is missing. |
| `tool_constructor` | `Tool(name="...")`, `types.Tool(name="...")` and any other `*.Tool(name=...)`, or `StructuredTool.from_function`. When `from_function` has no `name`, the inventory uses the `func` function's name. |
| `tool_handler` | A `name` / `tool_name` / `tool` comparison, or a `match`/`case` string, inside a function whose name contains `tool`, starts with `handle`, or contains `dispatch`. Also a comparison of `.name` or `.function.name` with a string, in any function. |
| `decorated_function` | `@decision_point`, `@agent_tool`, `@register_tool`, or `@decision_record`. |
| `call_site` | A call whose function name is one of the names or callables above, or an attribute call named `invoke`, `ainvoke`, `run`, or `arun`. |

An attribute call named `run` is reported even when the receiver is not a tool. The detail line says the scan cannot confirm the receiver. `subprocess.run` in a file that is otherwise of interest will show up. Drop it when you know the receiver.

## TypeScript

`.ts` and `.tsx` files are scanned as text.

- `server.tool("name"` and `mcp.tool("name"`
- `server.registerTool("name"` and `mcp.registerTool("name"`
- a `name: "..."` field within eight lines of `inputSchema` or `input_schema`

Hits use kind `typescript_tool`. Confirm each one in the source before instrumenting it. The scanner does not parse TypeScript and does not see computed names.

## Known misses

The note on every report still applies: a tool registered only at runtime is absent. These shapes are also absent:

- a tool defined in another module, when this file neither decorates it nor calls the inventoried name
- a tool name assigned in `__init__` or after the class body
- a decorator that is an alias (`my_tool = tool` then `@my_tool`), other than a name assigned from `FastMCP(...)`
- `match`/`case` strings in a function that is not a tool-call handler
- JavaScript `.js` files
- a TypeScript name that is a variable (`server.tool(nameVariable)`, `server.registerTool(nameVariable)`)

## Output

Text columns are separated by tabs: kind, name, `path:line`, detail. The proposal section follows. `--format json` includes `items` and `proposals`.
