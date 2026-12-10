"""通过官方 MCP 适配器连接 Floo 的远端 MCP 服务（Streamable HTTP，Bearer 鉴权）。

Floo 让 Agent 构建并运行生产级 Web 应用：托管、Postgres、鉴权、定时任务
和文件存储都通过 MCP 管理。先在 https://getfloo.com 注册并拿到 API Key，
再通过环境变量传入，不要把 Key 写进源码：

    export FLOO_KEY=<your Floo API key>
    python -m m11_mcp_advanced.s06_floo_mcp list
    python -m m11_mcp_advanced.s06_floo_mcp call <tool_name> --arguments '{"key": "value"}'

文档：https://getfloo.com/docs/guides/mcp
"""

import argparse
import asyncio
import json
import os

from langchain_mcp_adapters.client import MultiServerMCPClient


def mcp_servers() -> dict:
    """组装 Floo 的 Streamable HTTP 配置；Key 只放在 Header 中，不拼接到 URL。"""
    key = os.environ.get("FLOO_KEY", "").strip()
    if not key:
        raise SystemExit(
            "请先设置环境变量 FLOO_KEY（在 https://getfloo.com 获取 API Key）"
        )
    return {
        "floo": {
            "transport": "streamable_http",
            "url": "https://api.getfloo.com/mcp",
            "headers": {
                "Authorization": f"Bearer {key}",
                "User-Agent": "agent-craft/0.1 (Floo MCP example)",
            },
            "timeout": 60,
        }
    }


async def list_tools():
    """从服务器发现工具，返回名称与说明。"""
    client = MultiServerMCPClient(mcp_servers())
    tools = await client.get_tools()
    return [{"name": tool.name, "description": tool.description} for tool in tools]


async def run_tool(name: str, arguments: dict):
    """从服务器发现工具，再通过 LangChain 工具接口调用。"""
    client = MultiServerMCPClient(mcp_servers())
    tools = await client.get_tools()
    tool = next((tool for tool in tools if tool.name == name), None)
    if tool is None:
        raise RuntimeError(f"服务器未提供工具：{name}（先运行 list 查看可用工具）")
    return await tool.ainvoke(arguments)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("list", help="列出 Floo MCP 服务提供的工具")
    call = commands.add_parser("call", help="调用一个工具")
    call.add_argument("name", help="工具名称（见 list 的输出）")
    call.add_argument(
        "--arguments",
        default="{}",
        help='工具参数的 JSON 对象，例如 \'{"key": "value"}\'',
    )
    args = parser.parse_args()

    # 不导入 config.py、不读取 .env；只从环境变量取 FLOO_KEY。
    if args.command == "list":
        result = asyncio.run(list_tools())
    else:
        try:
            arguments = json.loads(args.arguments)
        except json.JSONDecodeError as exc:
            parser.error(f"--arguments 不是合法 JSON：{exc}")
        if not isinstance(arguments, dict):
            parser.error("--arguments 必须是 JSON 对象")
        result = asyncio.run(run_tool(args.name, arguments))
    # 保留适配器返回的内容块，而不是只取第一个文本块。
    print(json.dumps(result, ensure_ascii=False, indent=2, default=str))


if __name__ == "__main__":
    main()
