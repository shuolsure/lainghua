from research_manager import ResearchManager

mgr = ResearchManager('/Users/edward/Documents/Gemini/lianghua/day/511090_30年国债ETF_hfq.csv')

# --- 通用逻辑定义 ---
common_steps = [
    "【1. 埋伏入场】当 S3 短线斜率 < -0.6% 时，捕捉情绪性回撤开启新线程埋伏建仓。",
    "【2. 动态补仓】单元浮亏触及 1.5% 时追加同等头寸，最多追加 5 次，旨在强行拉低持仓均价。",
    "【3. 成本提纯】若价格反弹回平均成本线，立即卖出补仓部分，回收现金弹药，保留 1 份底仓。",
    "【4. 追踪止盈】盈利 > 1.5% 后开启。初始容忍 0.5% 回撤，回撤容忍度随利润增加而线性扩张。"
]

# 1. 固化 BENCH
mgr.record_experiment(
    "BENCH", "静态基准", "#8b949e", {}, {},
    {"title": "底仓配置逻辑", "desc": "不做动作", "steps": ["复制30%市值波动", "保持名义资产30%暴露", "剩余70%现金头寸每日结算3%年化利息"]},
    {
        "summary": "基准表现揭示了30Y国债在回测周期内的原生 Beta 价值。",
        "pros": ["零管理成本与交易损耗", "曲线平滑，是风险溢价的最纯粹体现"],
        "cons": ["资金利用率极低", "回撤无法规避"],
        "risks": ["系统性估值下行风险"],
        "lessons": "基准是一切 Alpha 的照妖镜。",
        "next": "引入原子单元进行局部择时。"
    }
)

# 2. 固化 AMNS_A
mgr.record_experiment(
    "AMNS_A", "AMNS-A:非对称提纯", "#58a6ff", {"asymmetric_purify": True}, {},
    {
        "title": "AMNS + 趋势提纯增强", "desc": "牛市不减仓逻辑", 
        "steps": common_steps,
        "evolution": "【核心进化：趋势加持】反弹回成本线时判断：若 Slope10 > 0，则停止提纯动作，允许全量持仓博取牛市主升浪。"
    },
    {
        "summary": "回测显示该策略在牛市主升浪中由于‘不提纯’机制，收益大幅反超基准。",
        "pros": ["精准识别趋势：成功留住了低位加仓的筹码", "回撤控制佳：左侧补仓平滑了波动"],
        "cons": ["对反弹速度依赖高", "若反弹后立刻阴跌则仓位过重"],
        "risks": ["Slope10 指标假突破风险"],
        "lessons": "趋势强时筹码比现金值钱。",
        "next": "针对牛市平稳上涨期设计追涨模块。"
    }
)

# 3. 固化 AMNS_B
mgr.record_experiment(
    "AMNS_B", "AMNS-B:动能追兵", "#3fb950", {"momentum_chase": True}, {},
    {
        "title": "AMNS + 动能追涨触发", "desc": "全天候仓位管理", 
        "steps": common_steps,
        "evolution": "【核心进化：全天候出击】当 Slope5 > 1% 时，即使无回调也开启‘突击单元’。逻辑：国债市场动能具有惯性，右侧入场更有效。"
    },
    {
        "summary": "回测收益率冠军。解决了空仓痛点，资金占用率最饱满。",
        "pros": ["高周转率：放大了 Beta 收益", "多维获利：埋伏与追涨双轮驱动"],
        "cons": ["交易频率上升导致摩擦成本增加", "容易在阶段性顶点建仓"],
        "risks": ["假动能突破后遭遇剧烈反转"],
        "lessons": "在强趋势债市，追涨是一种高效的捕获机制。",
        "next": "利用浮盈进行风险对冲后的规模裂变。"
    }
)

# 4. 固化 AMNS_C
mgr.record_experiment(
    "AMNS_C", "AMNS-C:利润裂变", "#d2a8ff", {"profit_fission": True}, {},
    {
        "title": "AMNS + 赢家裂变逻辑", "desc": "复利加注实验", 
        "steps": common_steps,
        "evolution": "【核心进化：赢家加注】实时监控盈利单元。若 >3 个盈利，新开单元规模放大 50%。逻辑：利用市场利润作为安全垫，下重注。"
    },
    {
        "summary": "净值曲线呈现指数级上扬。在牛市加速期表现出无与伦比的超额能力。",
        "pros": ["数学优势：利用概率实现非线性增长", "回撤抵消：浮盈背书大额头寸"],
        "cons": ["后期单笔盈亏对总净值影响巨大"],
        "risks": ["系统性崩塌导致利润快速回吐"],
        "lessons": "复利是‘盈利期加注’的结果。",
        "next": "针对极端灾难场景设计‘总断路器’系统。"
    }
)

mgr.build_lab_page()
print("V3 架构与 V2 内容/UI 已全面对齐完成。")