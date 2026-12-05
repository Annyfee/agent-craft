"""通过官方 MCP 适配器练习需要 Bearer Key 的网页搜索和网页正文读取（SpecStream）。"""

import argparse
import asyncio
import json
import os

from langchain_mcp_adapters.client import MultiServerMCPClient


# ?tools=search 只列出 search_web、read_pages、list_web_searches、get_web_search 四个工具。
MCP_URL = "https://api.specstream.ai/mcp?tools=search"


def build_servers(api_key: str) -> dict:
    """Key 只放在 Authorization Header 中，不拼接到 URL。"""
    return {
        "specstream": {
            "transport": "streamable_http",
            "url": MCP_URL,
            "headers": {
                "Authorization": f"Bearer {api_key}",
                "User-Agent": "agent-craft/0.1 (SpecStream MCP example)",
            },
            "timeout": 60,
        }
    }


async def run_tool(api_key: str, name: str, arguments: dict):
    """从服务器发现工具，再通过 LangChain 工具接口调用。"""
    client = MultiServerMCPClient(build_servers(api_key))
    tools = await client.get_tools()
    tool = next((tool for tool in tools if tool.name == name), None)
    if tool is None:
        raise RuntimeError(f"服务器未提供工具：{name}")
    return await tool.ainvoke(arguments)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    search = commands.add_parser("search", help="搜索网页")
    search.add_argument("q", help="要查找的问题，用自然语言描述")
    read = commands.add_parser("read", help="读取指定网页的正文")
    read.add_argument("urls", nargs="+", help="网页的 HTTP/HTTPS URL（每次最多 20 个）")
    args = parser.parse_args()

    # 不读取 .env；Key 从环境变量传入，避免写进源码或命令历史。
    api_key = os.environ.get("SPECSTREAM_API_KEY", "").strip()
    if not api_key:
        parser.error("请设置环境变量 SPECSTREAM_API_KEY")

    if args.command == "search":
        name, arguments = "search_web", {"q": args.q}
    else:
        if len(args.urls) > 20:
            parser.error("read 每次最多 20 个 URL")
        name, arguments = "read_pages", {"urls": args.urls}
    result = asyncio.run(run_tool(api_key, name, arguments))
    # 保留适配器返回的内容块（包括来源），而不是只取第一个文本块。
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
