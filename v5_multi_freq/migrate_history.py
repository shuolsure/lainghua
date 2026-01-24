from research_manager import ResearchManager
import os, shutil

base_path = os.path.dirname(os.path.abspath(__file__))

# --- 核心频率配置文件 (时空常数) ---
# 为不同数据集定义差异化的参数精度，确保 Alpha 的真实性
FREQ_PROFILES = {
    'day': {
        "entry_threshold": -0.006,  # 3天跌 0.6%
        "chase_threshold": 0.01,    # 5天涨 1%
        "grid_step": 0.015,         # 1.5% 网格
        "purify_buffer": 0.0        # 日线级别直接提纯
    },
    '30min': {
        "entry_threshold": -0.003,  # 90分钟跌 0.3%
        "chase_threshold": 0.005,   # 150分钟涨 0.5%
        "grid_step": 0.008,         # 0.8% 网格（更密）
        "purify_buffer": 0.001      # 必须反弹超过均价 0.1% 才提纯，防止过度交易
    },
    '15min': {
        "entry_threshold": -0.002,  # 45分钟跌 0.2%
        "chase_threshold": 0.003,   # 75分钟涨 0.3%
        "grid_step": 0.005,         # 0.5% 网格（最密）
        "purify_buffer": 0.001      # 必须反弹超过均价 0.1% 才提纯
    }
}

common_insight = {
    "summary": "通过 V5 时空适配架构，实现了跨频率的 Alpha 捕捉。",
    "pros": ["参数精度自动对齐", "逻辑高度复用"],
    "cons": ["高频维度受微观波动影响大"],
    "risks": ["过拟合风险"],
    "lessons": "时空常数是量化工程的第一物理法则。",
    "next": "探索高频维度的非线性裂变。"
}

for freq, freq_params in FREQ_PROFILES.items():
    print(f"\n>>> 正在启动 [{freq.upper()}] 宇宙的常数校准回测...")
    
    # 初始化对应频率的管理器
    mgr = ResearchManager(frequency=freq)

    # 00: 静态基准
    mgr.record_experiment(
        "00_BENCH", "00: 静态基准", "#8b949e", {}, freq_params,
        {"steps": ["30% 市值暴露", "现金管理 3%"]}, common_insight
    )

    # 01: 非对称提纯
    mgr.record_experiment(
        "01_ASYM", "01: 非对称提纯", "#58a6ff", {"asymmetric_purify": True}, freq_params,
        {"steps": ["牛市不减仓", "趋势跟随"]}, common_insight
    )

    # 02: 动能追涨
    mgr.record_experiment(
        "02_CHASE", "02: 动能追涨", "#3fb950", {"momentum_chase": True}, freq_params,
        {"steps": ["右侧入场", "强动能捕获"]}, common_insight
    )

    # 03: 盈利裂变
    mgr.record_experiment(
        "03_FISS", "03: 盈利裂变", "#d2a8ff", {"profit_fission": True}, freq_params,
        {"steps": ["赢家加注", "浮盈背书"]}, common_insight
    )

    # 04: 波动率网格
    mgr.record_experiment(
        "04_GRID", "04: 波动率网格", "#fac858", {"atr_grid": True}, freq_params,
        {"steps": ["ATR 动态步长", "自适应网格"]}, common_insight
    )

    # 05: 状态自适应
    mgr.record_experiment(
        "05_REGIME", "05: 状态自适应", "#ee6666", {"regime_switch": True}, freq_params,
        {"steps": ["多模切换", "全逻辑集成"]}, common_insight
    )

    # 06: 全局断路器
    mgr.record_experiment(
        "06_BREAKER", "06: 全局断路器", "#73c0de", {"global_safety": True, "momentum_chase": True}, freq_params,
        {"steps": ["水位控制", "最后防线"]}, common_insight
    )

    mgr.build_lab_page()

print(f"\n✅ V5.1 时空常数校准迁移完成！")
