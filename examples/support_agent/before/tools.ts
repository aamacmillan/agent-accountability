server.tool("draft_reply", "Draft a short reply.", {
  inputSchema: {
    order_id: { type: "string" },
  },
});

export const extra = {
  name: "escalate",
  inputSchema: {
    reason: { type: "string" },
  },
};
