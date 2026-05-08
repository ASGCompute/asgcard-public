"""CrewAI agent crew that issues virtual MasterCards via ASG Card MCP tools.

Two specialised CrewAI agents collaborating over the same MCP tool
surface a single LangChain agent uses in `examples/langchain/`:

- ``treasury_agent`` checks wallet readiness and pricing first.
- ``card_issuer`` issues the card and confirms it landed.

Closes part 2 of issue #3 — CrewAI example. Companion to the LangChain
example in ``examples/langchain/``.

Prerequisites:
- A funded Stellar wallet whose secret key is exported as
  ``STELLAR_PRIVATE_KEY`` (or already saved under
  ``~/.asgcard/wallet.json`` from ``npx @asgcard/cli onboard``).
  The MCP server reads the wallet at startup and tool calls charge
  real USDC against it — no mock mode.
- ``OPENAI_API_KEY`` for the LLM driving both agents.
- Node.js on ``PATH`` so the MCP server can be launched via ``npx``.
"""

from __future__ import annotations

import asyncio
import os

from crewai import Agent, Crew, Process, Task
from crewai_tools import MCPServerAdapter
from mcp import StdioServerParameters

CARD_AMOUNT_USD = float(os.environ.get("ASGCARD_AMOUNT_USD", "10"))
NAME_ON_CARD = os.environ.get("ASGCARD_NAME", "AI Agent")
EMAIL = os.environ.get("ASGCARD_EMAIL", "agent@example.com")
MODEL = os.environ.get("OPENAI_MODEL", "gpt-4o-mini")


def build_mcp_params() -> StdioServerParameters:
    """Configure the stdio MCP transport that launches @asgcard/mcp-server.

    asgcard-mcp resolves the Stellar key in this priority order:
      1. STELLAR_PRIVATE_KEY env var
      2. ~/.asgcard/wallet.json (written by `npx @asgcard/cli onboard`)
    """
    env: dict[str, str] = {}
    for k in ("STELLAR_PRIVATE_KEY", "ASGCARD_API_URL", "STELLAR_RPC_URL"):
        if os.environ.get(k):
            env[k] = os.environ[k]

    # CrewAI's MCPServerAdapter accepts standard StdioServerParameters.
    return StdioServerParameters(
        command="npx",
        args=["-y", "@asgcard/mcp-server"],
        env=env,
    )


async def run() -> None:
    if not os.environ.get("OPENAI_API_KEY"):
        raise RuntimeError(
            "OPENAI_API_KEY is required for the LLM. The MCP server "
            "needs STELLAR_PRIVATE_KEY (or a saved ~/.asgcard/wallet.json)."
        )

    mcp_params = build_mcp_params()

    # MCPServerAdapter is a context manager — keeps the stdio subprocess
    # alive for the lifetime of the crew run.
    with MCPServerAdapter(mcp_params) as tools:
        print(f"Loaded {len(tools)} ASG Card MCP tools for the crew:")
        for t in tools:
            print(f"  • {t.name} — {t.description[:80]}")
        print()

        treasury_agent = Agent(
            role="Treasury Agent",
            goal=(
                "Confirm the Stellar wallet has sufficient USDC for a "
                f"${CARD_AMOUNT_USD:.0f} card before any spending happens."
            ),
            backstory=(
                "You are responsible for not letting the crew issue "
                "cards against an empty wallet. If the wallet isn't ready "
                "you stop the crew with a clear refusal message."
            ),
            tools=tools,
            llm=MODEL,
            verbose=True,
            allow_delegation=False,
        )

        card_issuer = Agent(
            role="Card Issuer",
            goal=(
                f"Issue exactly one ASG Card for ${CARD_AMOUNT_USD:.0f} "
                f"named '{NAME_ON_CARD}' to {EMAIL} and confirm it landed."
            ),
            backstory=(
                "You only act after the treasury agent has cleared the "
                "wallet. You never echo the full PAN — only last4 and "
                "expiry — even if get_card_details would return more. "
                "After create_card succeeds, call list_cards to confirm."
            ),
            tools=tools,
            llm=MODEL,
            verbose=True,
            allow_delegation=False,
        )

        treasury_task = Task(
            description=(
                "Use the get_wallet_status tool to read the Stellar "
                "wallet's USDC balance and the get_pricing tool to read "
                f"current card pricing. Decide whether ${CARD_AMOUNT_USD:.0f} "
                "is affordable. Output a single short paragraph: balance, "
                "card price, and a verdict 'PROCEED' or 'STOP'."
            ),
            expected_output=(
                "One paragraph with USDC balance, card price, and "
                "PROCEED/STOP verdict."
            ),
            agent=treasury_agent,
        )

        issue_task = Task(
            description=(
                "Read the treasury agent's verdict from context. If it is "
                "STOP, do nothing and report back. If PROCEED, call "
                "create_card with amount={amount}, nameOnCard='{name}', "
                "email='{email}'. Then call list_cards. Report the new "
                "card's last4 and expiry only."
            ).format(amount=CARD_AMOUNT_USD, name=NAME_ON_CARD, email=EMAIL),
            expected_output=(
                "Either 'No card issued: <reason>' or "
                "'Card issued: last4=XXXX, expiry=MM/YY'."
            ),
            agent=card_issuer,
            context=[treasury_task],
        )

        crew = Crew(
            agents=[treasury_agent, card_issuer],
            tasks=[treasury_task, issue_task],
            process=Process.sequential,
            verbose=True,
        )

        result = await asyncio.to_thread(crew.kickoff)
        print("\n━━━ Crew result ━━━")
        print(result)


if __name__ == "__main__":
    asyncio.run(run())
