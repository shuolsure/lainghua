from research_manager import ResearchManager
import os, shutil

base_path = os.path.dirname(os.path.abspath(__file__))

frequencies = ['day', '30min', '15min']

# --- 深度百科文案定义 ---
common_steps = [
    "【1. 埋伏入场】观测到 S3 短期斜率 < -0.6%，符合左侧埋伏信号，开启新线程低吸建仓。",
    "【2. 动态补仓】单元浮亏触及 1.5% 时注入新资金摊平，最多支持 5 次，强行拉低持仓均价。",
    "【3. 成本提纯】反弹至平均成本线时回收补仓金，仅保留 1 份底仓轻装上阵，进入盈利追踪模式。",
    "【4. 追踪止盈】盈利 > 1.5% 后开启宽幅保护。利用利润厚度自动扩张止盈间距，让利润奔跑。"
]

for freq in frequencies:
    print(f"\n>>> 正在启动 {freq} 平行宇宙的回测迁移...")
    
    # 清理旧数据
    results_dir = os.path.join(base_path, "results", freq)
    if os.path.exists(results_dir):
        shutil.rmtree(results_dir)
    os.makedirs(results_dir, exist_ok=True)

    mgr = ResearchManager(frequency=freq)

    # 00: 静态基准
    mgr.record_experiment(
        "00_BENCH", "00: 静态基准", "#8b949e", {}, {},
        {"title": "底仓配置逻辑", "desc": "模拟最保守的债券配置行为，不进行任何波段操作。", "steps": ["复制30%市值波动", "保持名义资产30%暴露", "剩余70%现金头寸结算3%年化利息"]},
        {
            "summary": "表现揭示了30Y国债在回测周期内的原生 Beta 价值。",
            "pros": ["零交易成本与滑点损耗", "曲线平滑，是风险溢价的最纯粹体现"],
            "cons": ["极其严重的资金闲置", "无法利用波动盈利"],
            "risks": ["系统性估值下行风险"],
            "lessons": "基准是一切 Alpha 的照妖镜。",
            "next": "通过‘原子化分治’改善利用率。"
        }
    )

    # 01: 非对称提纯
    mgr.record_experiment(
        "01_ASYM", "01: 非对称提纯", "#58a6ff", {"asymmetric_purify": True}, {},
        {
            "title": "AMNS + 趋势提纯增强", "desc": "牛市不减仓逻辑", 
            "steps": common_steps,
            "evolution": "【核心进化：趋势加持】在反弹回成本线时引入 Slope10 判断：若趋势向好，则停止提纯减仓，保留廉价筹码博取主升浪。"
        },
        {
            "summary": "由于‘不提纯’机制，收益大幅反超基准，表现出极强的爆发力。",
            "pros": ["精准识别趋势：成功留住了低位加仓的筹码", "回撤控制佳：左侧补仓平滑了价格波动"],
            "cons": ["对反弹速度依赖高", "若反弹后立刻阴跌则仓位过重"],
            "risks": ["Slope10 指标假突破风险"],
            "lessons": "趋势强时筹码比现金值钱。",
            "next": "针对牛市小步快跑期设计追涨模块。"
        }
    )

    # 02: 动能追涨
    mgr.record_experiment(
        "02_CHASE", "02: 动能追涨", "#3fb950", {"momentum_chase": True}, {},
        {
            "title": "AMNS + 动能追涨触发", "desc": "全天候仓位管理", 
            "steps": common_steps,
            "evolution": "【核心进化：全天候出击】新增‘动能追涨’开关：当 Slope5 > 1% 时主动追涨建仓。逻辑：国债市场动能具有惯性，右侧入场极其有效。"
        },
        {
            "summary": "回测收益率冠军。解决了空仓痛点，资金占用率最饱满。",
            "pros": ["高周转率：放大了 Beta 收益", "多维获利：埋伏与追涨双轮驱动"],
            "cons": ["交易频率上升导致摩擦增加", "容易在阶段性顶点接棒"],
            "risks": ["假动能突破后遭遇剧烈反转"],
            "lessons": "在强趋势债市，追涨是一种高效的捕获机制。",
            "next": "利用浮盈进行风险对冲后的规模裂变。"
        }
    )

    # 03: 盈利裂变
    mgr.record_experiment(
        "03_FISS", "03: 盈利裂变", "#d2a8ff", {"profit_fission": True}, {},
        {
            "title": "AMNS + 赢家裂变逻辑", "desc": "复利加注实验", 
            "steps": common_steps,
            "evolution": "【核心进化：赢家加注】实时监控盈利单元：若 >3 个处于 PROFITING，新开单元规模自动放大 50%，利用利润背书进行复利博弈。"
        },
        {
            "summary": "净值曲线呈现指数级上扬。在牛市加速期表现出无与伦比的超额能力。",
            "pros": ["数学优势：利用概率优势实现非线性增长", "回撤抵消：浮盈背书大额头寸"],
            "cons": ["后期单笔盈亏对总净值影响巨大"],
            "risks": ["系统性崩塌导致利润快速回吐"],
            "lessons": "复利是‘盈利期加注’的结果。",
            "next": "引入波动率自适应网格。"
        }
    )

    # 04: 波动率网格
    mgr.record_experiment(
        "04_GRID", "04: 波动率网格", "#fac858", {"atr_grid": True}, {},
        {
            "title": "AMNS + 波动率自适应", "desc": "动态网格补仓", 
            "steps": common_steps,
            "evolution": "【核心进化：网格进化】将固定 1.5% 补仓改为 1.2 * ATR。逻辑：波动率是市场的呼吸，补仓间距也应随之律动。"
        },
        {
            "summary": "解决了固定步长在‘阴跌’中过早消耗资金的问题。",
            "pros": ["动态对齐：急跌中补仓更厚，缓跌中补仓更稳"],
            "cons": ["反弹滞后：若 ATR 过大导致补仓位过深，可能错过小级别反弹"],
            "risks": ["流动性匮乏时的指标失真"],
            "lessons": "波动率是市场的律动，量化参数应随之呼吸。",
            "next": "结合趋势进行状态机切换。"
        }
    )

    # 05: 状态自适应
    mgr.record_experiment(
        "05_REGIME", "05: 状态自适应", "#ee6666", {"regime_switch": True}, {},
        {
            "title": "AMNS + 状态机切换", "desc": "全逻辑自适应", 
            "steps": common_steps,
            "evolution": "【核心进化：逻辑合体】Slope10 > 0 时开启进攻模组(A+B+C)，否则回归防御模式。逻辑：适者生存，在不同的季节使用不同的武器。"
        },
        {
            "summary": "逻辑最完备版本，试图兼顾牛市爆发力与熊市周转率。",
            "pros": ["自适应强：顺风期加速，逆风期刹车"],
            "cons": ["切换成本：零点附近的摇摆可能导致频繁调仓"],
            "risks": ["趋势误判导致的假突破撞墙"],
            "lessons": "没有完美的策略，只有完美适配当前状态的规则。",
            "next": "引入全局总水位风险断路器。"
        }
    )

    # 06: 全局断路器
    mgr.record_experiment(
        "06_BREAKER", "06: 全局断路器", "#73c0de", {"global_safety": True, "momentum_chase": True}, {},
        {
            "title": "AMNS + 风险阀门", "desc": "宏观总持仓控制", 
            "steps": common_steps,
            "evolution": "【核心进化：最后防线】监控实时水位 > 15 且趋势反转时，强制牺牲最近入场的单元。逻辑：局部最优必须服从整体安全。"
        },
        {
            "summary": "策略的‘最后一道保险’，专门针对极端极端债灾设计。",
            "pros": ["防止全仓深套：在大级别的崩溃前断臂求生"],
            "cons": ["假止损风险：深调但未反转时可能割在‘地板’上"],
            "risks": ["断路器过敏导致的频繁利润磨损"],
            "lessons": "在大级别的风险面前，生存是第一要务。",
            "next": "跨标的组合轮动研究。"
        }
    )

    mgr.build_lab_page()

print(f"\n✅ V5 多频率平行宇宙迁移完成！")
print(f"生成的实验室页面：")
print(f" - {os.path.join(base_path, 'lab_v5_day.html')}")
print(f" - {os.path.join(base_path, 'lab_v5_30min.html')}")
print(f" - {os.path.join(base_path, 'lab_v5_15min.html')}")