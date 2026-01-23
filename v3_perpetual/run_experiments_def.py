from research_manager import ResearchManager

mgr = ResearchManager('/Users/edward/Documents/Gemini/lianghua/day/511090_30年国债ETF_hfq.csv')

# --- 实验 04: AMNS-D (ATR-Adaptive Grid) ---
mgr.record_experiment(
    "AMNS_04", "AMNS-04:自适应网格", "#fac858", 
    {"atr_grid": True}, {},
    {
        "title": "波动率联动补仓逻辑",
        "desc": "将补仓间距与 ATR 指标挂钩，动态适应市场波动深度。",
        "steps": ["计算 10 日平均真实波幅 (ATR)", "补仓阈值 = 1.2 * ATR / 价格", "其余执行 AMNS 标准逻辑"]
    },
    {
        "summary": "解决了固定步长在‘阴跌’中过早消耗资金的问题。",
        "pros": ["波动率对齐：在急跌中补仓更厚，在缓跌中补仓更稳", "抗风险：规避了窄幅震荡中的频繁无效补仓"],
        "cons": ["反弹滞后：若 ATR 过大导致补仓位过深，可能错过小级别反弹"],
        "risks": ["ATR 失真：在市场流动性极度匮乏时，波动率指标可能失效"],
        "lessons": "波动率是市场的呼吸，量化间距也应随之律动。",
        "next": "结合趋势斜率进行逻辑状态切换。"
    }
)

# --- 实验 05: AMNS-05 (Regime Switching) ---
mgr.record_experiment(
    "AMNS_05", "AMNS-05:状态机自适应", "#ee6666", 
    {"regime_switch": True}, {},
    {
        "title": "趋势/震荡双模切换逻辑",
        "desc": "根据 Slope10 强弱，在‘进攻型’与‘防御型’逻辑间动态切换。",
        "steps": ["Slope10 > 0: 开启追涨+不提纯+裂变", "Slope10 <= 0: 仅保留基础埋伏+强制提纯", "全天候状态监控"]
    },
    {
        "summary": "这是目前逻辑最完备的综合体，试图兼顾牛市爆发力与熊市周转率。",
        "pros": ["逻辑自适应：在顺风期加速，在逆风期刹车", "高夏普比预期：过滤了震荡市的无效追涨损耗"],
        "cons": ["切换成本：在斜率零点附近的剧烈摇摆可能导致频繁调仓"],
        "risks": ["趋势误判：在牛市末期的假突破中可能会全马力撞墙"],
        "lessons": "没有完美的策略，只有完美适配当前状态的规则。",
        "next": "引入全局仓位层面的极限风控。"
    }
)

# --- 1. 实验 06: AMNS-06 (Global Safety Valve) ---
mgr.record_experiment(
    "AMNS_06", "AMNS-06:全局断路器", "#73c0de", 
    {"global_safety": True, "momentum_chase": True}, {},
    {
        "title": "宏观风险阻断逻辑",
        "desc": "在微观单元止盈外，增加基于总持仓水位的宏观风控阀门。",
        "steps": ["监控实时水位 (Inventory)", "若水位 > 15 且 S20 趋势反转", "强制出清最后开启的 5 个单元", "旨在极端债灾中保全 80% 本金"]
    },
    {
        "summary": "这是策略的‘最后一道保险’，针对类似 2022 年债市剧变设计。",
        "pros": ["防止全仓深套：在灾难初期果断断臂求生", "回收流动性：极端情况下比单笔止盈反应更快"],
        "cons": ["牺牲潜力：在深调但未反转的行情中，可能会割在‘地板’上"],
        "risks": ["断路器过敏：若参数设置太灵敏，会导致频繁的‘假止损’损耗"],
        "lessons": "在大级别的崩溃面前，局部最优必须服从整体安全。",
        "next": "尝试跨标的（10Y/30Y）配对对冲。"
    }
)

mgr.build_lab_page()
print("新三组实验已固化，lab_v3.html 已更新。")
