"""MCP client: starts mcp_server.server over stdio and calls the approved tools."""
from __future__ import annotations

import asyncio
import json
import os
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from m5_pulse.common import ROOT


def _params(secret: str) -> StdioServerParameters:
    env = {**os.environ, "MCP_APPROVAL_SECRET": secret, "PYTHONPATH": str(ROOT)}
    return StdioServerParameters(command=sys.executable, args=["-m", "mcp_server.server"], env=env, cwd=str(ROOT))


def _parse(result) -> dict:
    text = "".join(getattr(c, "text", "") for c in result.content)
    if result.isError:
        return {"status": "error", "error": text}
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return {"status": "ok", "raw": text}


async def _run(plan: dict, token: dict | None, actions: list[str], secret: str) -> dict:
    async with stdio_client(_params(secret)) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            tools = [t.name for t in (await session.list_tools()).tools]
            results = []
            for action in actions:
                if action == "append_to_doc":
                    res = await session.call_tool("append_to_doc", {"entry": plan["doc_entry"], "token": token})
                else:
                    e = plan["email"]
                    res = await session.call_tool("create_email_draft",
                                                  {"subject": e["subject"], "body": e["body"], "to": e["to"], "token": token})
                results.append({"tool": action, **_parse(res)})
            return {"server_tools": tools, "results": results}


def run_actions(plan: dict, token: dict | None, actions: list[str], secret: str) -> dict:
    return asyncio.run(_run(plan, token, actions, secret))


def list_tools(secret: str = "") -> list[str]:
    async def _list():
        async with stdio_client(_params(secret)) as (r, w):
            async with ClientSession(r, w) as s:
                await s.initialize()
                return [t.name for t in (await s.list_tools()).tools]
    return asyncio.run(_list())
