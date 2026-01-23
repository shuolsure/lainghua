from research_manager import ResearchManager

# --- [第一步：初始化管理器] ---
# 自动定位路径与加载数据
mgr = ResearchManager('/Users/edward/Documents/Gemini/lianghua/day/511090_30年国债ETF_hfq.csv')

# --- [第二步：定义实验参数与假设] ---
STRATEGY_ID = "07_YOUR_ID" # 编号规则：NN_ID
STRATEGY_NAME = "07: 你的六字名称"
STRATEGY_COLOR = "#FFFFFF" # 赋予一个独特的识别色

# 逻辑配置开关 (在 BacktestEngineV3 中预设的钩子)
config = {
    "momentum_chase": False,
    "asymmetric_purify": False,
    "profit_fission": False,
    "atr_grid": False,
    "global_safety": False
}

# 覆盖默认硬参数 (如需修改)
params = {
    "n_units": 20,
    "unit_size": 20000,
    "grid_step": 0.015,
    "stop_start": 0.015
}

# --- [第三步：编写叙事文案 (必须符合 SOP)] ---
logic = {
    "title": "你的策略逻辑标题",
    "desc": "一句话描述该实验的核心目标",
    "steps": [
        "1. 入场逻辑描述...",
        "2. 补仓逻辑描述...",
        "3. 提纯/止盈逻辑描述..."
    ],
    "evolution": "【核心进化】描述本次逻辑相对于父版本的具体改动点。"
}

insight = {
    "summary": "回测结果的总体定性评价。",
    "pros": ["优点1", "优点2"],
    "cons": ["缺点1"],
    "risks": ["潜在风险点描述"],
    "lessons": "提炼一条量化实战经验（不少于15字）。",
    "next": "针对本版短板提出的下一个实验假设。"
}

# --- [第四步：执行实验并固化] ---
# 运行后会自动生成 JSON, 刷新 HTML, 并更新知识母表
mgr.record_experiment(STRATEGY_ID, STRATEGY_NAME, STRATEGY_COLOR, config, params, logic, insight)
mgr.build_lab_page()

print(f"实验 {STRATEGY_NAME} 已成功固化，请刷新 lab_v3.html 查看。")
