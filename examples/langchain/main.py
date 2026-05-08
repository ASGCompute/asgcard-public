"""LangChain agent that issues virtual MasterCards via ASG Card MCP tools.

Wires the published ``@asgcard/mcp-server`` (stdio transport) into a
LangGraph ReAct agent so an LLM can autonomously:

1. Check wallet readiness (``get_wallet_status``).
2. Look up pricing (``get_pricing``).
3. Issue a virtual card with x402 USDC payment on Stellar
   (``create_card``).
4. List the resulting cards (``list_cards``).

Closes issue #3 — LangChain example.

Prerequisites:
- A funded Stellar wallet whose secret key is exported as
  ``STELLAR_PRIVATE_KEY`` (or already saved under
  ``~/.asgcard/wallet.json`` from ``npx @asgcard/cli onboard``).
  The MCP server reads the wallet at startup and the agent's tool
  calls will charge real USDC against it — there is no mock mode.
- ``OPENAI_API_KEY`` for the LLM driving the agent (swappable for
  any LangChain chat model).
- Node.js available on ``PATH`` so the MCP server can be launched
  via ``npx``.
"""

from __future__ import annotations

import asyncio
import os

from langchain_mcp_adapters.client import MultiServerMCPClient
from langchain_openai import ChatOpenAI
from langgraph.prebuilt import create_react_agent

CARD_AMOUNT_USD = float(os.environ.get("ASGCARD_AMOUNT_USD", "10"))
NAME_ON_CARD = os.environ.get("ASGCARD_NAME", "AI Agent")
EMAIL = os.environ.get("ASGCARD_EMAIL", "agent@example.com")
MODEL = os.environ.get("OPENAI_MODEL", "gpt-4o-mini")


SYSTEM_PROMPT = (
    "You are a payment-aware AI agent that uses ASG Card MCP tools to "
    "issue and manage virtual MasterCards. Always start by calling "
    "`get_wallet_status` to confirm the wallet is funded — if USDC balance "
    "is 0, stop and tell the user to fund the wallet. Then use "
    "`get_pricing` to confirm cost, then `create_card` for the requested "
    "amount, then `list_cards` to confirm the card exists. Summarise the "
    "card details (last4, expiry) at the end — never the full PAN, even "
    "if the tool returns it."
)


async def run() -> None:
    if not os.environ.get("OPENAI_API_KEY"):
        raise RuntimeError(
            "OPENAI_API_KEY is required for the LLM. The MCP server "
            "needs STELLAR_PRIVATE_KEY (or a saved ~/.asgcard/wallet.json)."
        )

    # asgcard-mcp resolves the Stellar key in this priority order:
    #   1. STELLAR_PRIVATE_KEY env var
    #   2. ~/.asgcard/wallet.json (written by `npx @asgcard/cli onboard`)
    # We pass the env var through if present so the MCP subprocess inherits it.
    mcp_env = {}
    for k in ("STELLAR_PRIVATE_KEY", "ASGCARD_API_URL", "STELLAR_RPC_URL"):
        if os.environ.get(k):
            mcp_env[k] = os.environ[k]

    client = MultiServerMCPClient(
        {
            "asgcard": {
                "command": "npx",
                "args": ["-y", "@asgcard/mcp-server"],
                "transport": "stdio",
                "env": mcp_env,
            }
        }
    )

    tools = await client.get_tools()
    print(f"Loaded {len(tools)} ASG Card MCP tools:")
    for t in tools:
        print(f"  • {t.name} — {t.description[:80]}")
    print()

    agent = create_react_agent(
        ChatOpenAI(model=MODEL, temperature=0),
        tools,
    )

    prompt = (
        f"Issue a ${CARD_AMOUNT_USD:.0f} ASG Card for '{NAME_ON_CARD}' "
        f"with email {EMAIL}. Confirm the wallet first, check pricing, "
        f"create the card, and report the result."
    )
    print(f"USER: {prompt}\n")

    result = await agent.ainvoke(
        {
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ]
        }
    )
    final = result["messages"][-1]
    content = getattr(final, "content", None) or final.get("content", "")
    print(f"AGENT: {content}\n")


if __name__ == "__main__":
    asyncio.run(run())
