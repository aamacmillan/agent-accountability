server.tool("draft_reply", { inputSchema: { type: "object" } });
server.registerTool("registered_tool");

export const extra = {
  name: "escalate",
  inputSchema: { reason: { type: "string" } },
};
