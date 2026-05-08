# CrewAI × ASG Card — multi-agent virtual-card issuance

A two-agent CrewAI crew that issues virtual MasterCards via the published
`@asgcard/mcp-server`:

- **`treasury_agent`** — checks wallet readiness and pricing, gates the
  spend with a `PROCEED` / `STOP` verdict.
- **`card_issuer`** — only acts after `treasury_agent` clears, then
  calls `create_card` and confirms via `list_cards`.

Closes part 2 of [#3](https://github.com/ASGCompute/asgcard-public/issues/3).
Companion to the LangChain example in
[`examples/langchain/`](../langchain/README.md).

## Why two agents

Single-agent issuance works (see the LangChain example) — but a crew
makes the **separation of concerns** explicit, which is closer to how
production agent systems should operate around money:

- The agent that **decides whether to spend** is not the agent that
  **executes the spend**. This pattern generalises beyond ASG Card to
  any payment-aware multi-agent system.
- Treasury can refuse the issuance if the wallet is empty without the
  card-issuer ever getting a chance to call `create_card`.

## Setup (under 5 minutes)

This example **does not run in mock mode** — `@asgcard/mcp-server`
issues real cards on Stellar mainnet. You need:

1. **A funded Stellar wallet.** Easiest path:
   ```bash
   npx @asgcard/cli onboard -y --client codex
   ```
   That writes `~/.asgcard/wallet.json`, which the MCP server
   auto-detects.
2. **An OpenAI API key** for the LLM driving both agents — swappable
   for any LiteLLM-compatible model identifier in the `MODEL` env var.
3. **Node.js on `PATH`** so the example can launch the MCP server via
   `npx`.

```bash
cd examples/crewai
pip install -r requirements.txt

export STELLAR_PRIVATE_KEY=S...   # or use saved ~/.asgcard/wallet.json
export OPENAI_API_KEY=sk-...
python main.py
```

Expected output: verbose CrewAI trace showing the treasury agent's
`get_wallet_status` + `get_pricing` calls, its verdict, then the card
issuer's `create_card` + `list_cards` calls and a final summary.

## Configuration

| Env var               | Default                       | Purpose                                                  |
| --------------------- | ----------------------------- | -------------------------------------------------------- |
| `STELLAR_PRIVATE_KEY` | (resolved from `wallet.json`) | Stellar secret for x402 USDC payments                     |
| `ASGCARD_API_URL`     | `https://api.asgcard.dev`     | API base URL                                             |
| `STELLAR_RPC_URL`     | `https://mainnet.sorobanrpc.com` | Soroban RPC                                           |
| `ASGCARD_AMOUNT_USD`  | `10`                          | Card load amount                                         |
| `ASGCARD_NAME`        | `AI Agent`                    | Name on card                                             |
| `ASGCARD_EMAIL`       | `agent@example.com`           | Email associated with the card                           |
| `OPENAI_MODEL`        | `gpt-4o-mini`                 | LLM model (LiteLLM-compatible identifier)                |
| `OPENAI_API_KEY`      | (required)                    | LLM credentials                                          |

## Files

- `main.py` — CrewAI `Crew` with two `Agent`s and two `Task`s in
  sequential `Process` mode, tools loaded via
  `crewai_tools.MCPServerAdapter` over a stdio MCP transport.
- `requirements.txt` — `crewai`, `crewai-tools`, `mcp`.

## Security

The card-issuer's backstory explicitly instructs it to **never echo
the full PAN even if `get_card_details` would return more**. If you
adapt this example, keep that constraint — the MCP tool returns
sensitive fields under a 5/hr rate limit but it's still the agent's
job not to print them in plain logs.

## Acceptance-criteria mapping (issue #3)

- [x] **LangChain agent with ASG Card** — shipped in PR #14.
- [x] **CrewAI agent with ASG Card** — this PR.
- [ ] AutoGPT plugin for ASG Card — different shape (tool registry,
      not MCP client). Recommend sequencing as a separate PR after
      this one lands.

## See also

- [`examples/langchain/`](../langchain/README.md) — single-agent
  LangChain ReAct over the same MCP tools.
- `mcp-server/README.md` — full list of 11 ASG Card MCP tools.
