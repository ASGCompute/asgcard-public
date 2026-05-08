# LangChain × ASG Card — virtual-card issuance via MCP

A LangGraph ReAct agent that uses the published `@asgcard/mcp-server`
to issue and manage virtual MasterCards programmatically. Closes part 1
of [#3](https://github.com/ASGCompute/asgcard-public/issues/3) — the
LangChain example.

## What it shows

An LLM-driven agent walking the recommended ASG Card flow autonomously:

1. **`get_wallet_status`** — confirm the Stellar wallet is funded with USDC.
2. **`get_pricing`** — read current card + top-up pricing.
3. **`create_card`** — issue a virtual MasterCard, paying via x402 + USDC on Stellar.
4. **`list_cards`** — confirm the card landed and report last4 / expiry.

The agent picks the right tool from the auto-generated MCP tool surface
based on the prompt and tool descriptions, demonstrating the full
issue-and-confirm loop with no human in the critical path.

## Prerequisites

This example **does not run in mock mode** — `@asgcard/mcp-server` issues
real cards with real USDC on Stellar mainnet. You need:

1. **A funded Stellar wallet.** Easiest path:
   ```bash
   npx @asgcard/cli onboard -y --client codex
   ```
   That writes `~/.asgcard/wallet.json` (which the MCP server
   auto-detects), prints the wallet address, and links you to fund it
   with USDC. Alternatively, set `STELLAR_PRIVATE_KEY` directly and skip
   the CLI.
2. **An OpenAI API key** for the LLM driving the agent — swappable for
   any LangChain chat model in the import + `ChatOpenAI(...)` line.
3. **Node.js on `PATH`** so the example can launch the MCP server via
   `npx`.

## Setup (under 5 minutes)

```bash
cd examples/langchain
pip install -r requirements.txt

# Either: load STELLAR_PRIVATE_KEY directly
export STELLAR_PRIVATE_KEY=S...
# Or: use the saved wallet from `npx @asgcard/cli onboard`

export OPENAI_API_KEY=sk-...
python main.py
```

Expected output: the four-tool flow with each call's response visible
plus a final summary (last4 + expiry only — never the full PAN).

## Configuration

| Env var               | Default                       | Purpose                                                              |
| --------------------- | ----------------------------- | -------------------------------------------------------------------- |
| `STELLAR_PRIVATE_KEY` | (resolved from `wallet.json`) | Stellar secret for x402 USDC payments                                 |
| `ASGCARD_API_URL`     | `https://api.asgcard.dev`     | API base URL                                                         |
| `STELLAR_RPC_URL`     | `https://mainnet.sorobanrpc.com` | Soroban RPC                                                       |
| `ASGCARD_AMOUNT_USD`  | `10`                          | Card load amount                                                     |
| `ASGCARD_NAME`        | `AI Agent`                    | Name on card                                                         |
| `ASGCARD_EMAIL`       | `agent@example.com`           | Email associated with the card                                       |
| `OPENAI_MODEL`        | `gpt-4o-mini`                 | LLM model                                                            |
| `OPENAI_API_KEY`      | (required)                    | LLM credentials                                                      |

## Files

- `main.py` — async ReAct agent wiring `langchain-mcp-adapters` to a
  stdio MCP transport (`npx @asgcard/mcp-server`).
- `requirements.txt` — `langchain-mcp-adapters`, `langchain-openai`, `langgraph`.

## Security

The system prompt explicitly instructs the agent to **never echo the full
PAN even if the tool returns it** (`get_card_details` is rate-limited
5/hr and intentionally returns sensitive fields). If you adapt this
example, keep that constraint in the prompt.

## Acceptance-criteria mapping (issue #3)

- [x] **LangChain agent with ASG Card** — this PR.
- [ ] CrewAI agent with ASG Card — natural follow-up using the same MCP
      surface; happy to ship next.
- [ ] AutoGPT plugin for ASG Card — separate scope; AutoGPT's plugin
      model is closer to a tool registry than an MCP client. Recommend
      sequencing after CrewAI is in.

## See also

- `mcp-server/README.md` — full list of 11 ASG Card MCP tools and the
  recommended agent flow.
- [ASG Card SDK docs](https://github.com/ASGCompute/asgcard-public#sdk-usage)
  — direct TypeScript usage if you don't want an LLM in the loop.
