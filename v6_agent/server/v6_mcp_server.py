# lianghua/v6_agent/server/v6_mcp_server.py
import json
import os
import sys
from mcp.server.fastmcp import FastMCP

# 确保能导入 engine 模块
sys.path.append(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "engine"))
from research_manager_v6 import ResearchManagerV6

# 创建一个 FastMCP 服务
mcp = FastMCP("QuantLab_V6")

# --- 定义工具 (Tools) ---

@mcp.tool()
def get_market_analysis(symbol: str, freq: str):
    """获取指定标的的市场波动率分析，用于参数建模建议。"""
    # 这里直接调用我们之前的逻辑
    from mcp_server import get_market_stats
    return get_market_stats(symbol, freq)

@mcp.tool()
def execute_v6_backtest(protocol_json: str):
    """
    根据传入的 V6 协议 JSON 执行回测。
    此操作会自动生成回测结果并更新交互式 UI 页面。
    """
    try:
        protocol = json.loads(protocol_json)
        mgr = ResearchManagerV6(protocol)
        result = mgr.run_and_save()
        return f"✅ 回测执行成功！收益率: {result['metrics']['total_return']}%，已存证至 {result['metadata']['id']}.json"
    except Exception as e:
        return f"❌ 执行失败: {str(e)}"

@mcp.resource("file://task_inbox.json")
def get_user_inspirations():
    """读取用户在网页端提交的原始灵感任务。"""
    inbox_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "task_inbox.json")
    if os.path.exists(inbox_path):
        with open(inbox_path, 'r', encoding='utf-8') as f:
            return f.read()
    return "目前没有待处理的灵感。"

if __name__ == "__main__":
    mcp.run()
