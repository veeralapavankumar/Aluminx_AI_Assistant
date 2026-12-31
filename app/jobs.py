import os, asyncio
from dotenv import load_dotenv
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

load_dotenv()
ALLOWED = {"search_jobs_by_keyword", "search_jobs_by_resume"}   # post_job can never be called

async def _run(tool=None, value=None):
    async with streamablehttp_client(os.environ["ALUMNX_MCP_URL"]) as (read, write, _):
        async with ClientSession(read, write) as s:
            await s.initialize()
            tools = {t.name: t.inputSchema for t in (await s.list_tools()).tools if t.name in ALLOWED}
            if not tool:
                return tools
            schema = tools[tool]
            arg = (schema.get("required") or list(schema["properties"]))[0]
            r = await s.call_tool(tool, {arg: value})
            text = "\n".join(c.text for c in r.content if c.type == "text")
            if r.isError:
                raise RuntimeError(f"{tool} failed")
            return text

def search(tool, value):
    if tool not in ALLOWED:
        raise ValueError("Tool not allowed")
    return asyncio.run(asyncio.wait_for(_run(tool, value), 60))

if __name__ == "__main__":   # python -m app.jobs  -> shows the tool inputs
    print(asyncio.run(_run()))
