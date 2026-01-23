from research_manager import ResearchManager
import os, shutil

base_path = '/Users/edward/Documents/Gemini/lianghua/v3_perpetual'
results_dir = os.path.join(base_path, "results")

# 清空旧结果
if os.path.exists(results_dir):
    shutil.rmtree(results_dir)
os.makedirs(results_dir)

mgr = ResearchManager('/Users/edward/Documents/Gemini/lianghua/day/511090_30年国债ETF_hfq.csv')

# --- 重新录入策略 (遵循 00: 名称 规则) ---

# 00: 静态基准
mgr.record_experiment("00_BENCH", "00: 静态基准", "#8b949e", {}, {}, 
    {"title": "底座逻辑", "desc": "不做动作", "steps": ["复制30%市值"]},
    {"summary": "业绩基准线", "pros": ["零摩擦"], "cons": ["低效"], "risks": ["Beta风险"], "lessons": "及格线", "next": "择时"})

# 01: 非对称提纯
mgr.record_experiment("01_ASYM", "01: 非对称提纯", "#58a6ff", {"asymmetric_purify": True}, {},
    {"title": "AMNS+趋势提纯", "desc": "牛市保留筹码", "steps": ["回撤入场", "补仓", "趋势向好不提纯", "追踪止盈"]},
    {"summary": "留住低位血筹", "pros": ["波段收益大"], "cons": ["依赖反弹"], "risks": ["阴跌"], "lessons": "筹码重要", "next": "解决踏空"})

# 02: 动能追涨
mgr.record_experiment("02_CHASE", "02: 动能追涨", "#3fb950", {"momentum_chase": True}, {},
    {"title": "AMNS+主动追涨", "desc": "捕捉右侧动能", "steps": ["回撤埋伏", "Slope5>1%追涨", "全量提纯", "动态止盈"]},
    {"summary": "解决了资金闲置", "pros": ["无空仓期"], "cons": ["高频磨损"], "risks": ["高位接棒"], "lessons": "追涨有效", "next": "裂变"})

# 03: 盈利裂变
mgr.record_experiment("03_FISS", "03: 盈利裂变", "#d2a8ff", {"profit_fission": True}, {},
    {"title": "AMNS+赢家加注", "desc": "复利裂变逻辑", "steps": ["基础原子逻辑", "盈利单元>3触发", "规模x1.5", "浮盈覆盖风险"]},
    {"summary": "加速收益释放", "pros": ["非线性增长"], "cons": ["回撤放大"], "risks": ["系统性崩塌"], "lessons": "赢家法则", "next": "网格优化"})

# 04: 波动率网格
mgr.record_experiment("04_GRID", "04: 波动率网格", "#fac858", {"atr_grid": True}, {},
    {"title": "ATR联动补仓", "desc": "动态适应波动", "steps": ["计算ATR指标", "补仓间距=1.2*ATR", "动态步长调整"]},
    {"summary": "提高补仓精准度", "pros": ["适应不同振幅"], "cons": ["反弹滞后"], "risks": ["ATR失真"], "lessons": "波动率是呼吸", "next": "状态机"})

# 05: 状态自适应
mgr.record_experiment("05_REGIME", "05: 状态自适应", "#ee6666", {"regime_switch": True}, {},
    {"title": "趋势/震荡双模", "desc": "全逻辑自适应系统", "steps": ["Slope10判定状态", "多头开启A+B+C", "震荡回归标准模式"]},
    {"summary": "目前逻辑最完备版本", "pros": ["逻辑自适应"], "cons": ["切换成本"], "risks": ["假趋势撞墙"], "lessons": "适者生存", "next": "全局风控"})

# 06: 全局断路器
mgr.record_experiment("06_BREAKER", "06: 全局断路器", "#73c0de", {"global_safety": True, "momentum_chase": True}, {},
    {"title": "宏观风险阀门", "desc": "整体水位风控", "steps": ["监控实时水位", "高水位+趋势反转触发", "牺牲末位单元锁定利润"]},
    {"summary": "策略最后一道防线", "pros": ["防止全仓深套"], "cons": ["牺牲潜在收益"], "risks": ["频繁假止损"], "lessons": "整体安全第一", "next": "多因子"})

mgr.build_lab_page()
print("策略命名优化与 UI 重构已完成。")
