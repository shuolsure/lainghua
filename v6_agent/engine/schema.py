# lianghua/v6_agent/engine/schema.py

"""
V6 Strategy Protocol (JSON Schema)
定义了文字方案转化为可执行逻辑的标准化契约。
"""

V6_PROTOCOL_SCHEMA = {
    "metadata": {
        "id": "STRATEGY_ID",
        "name": "策略名称",
        "author": "Agent/User",
        "version": "6.0"
    },
    "hypothesis": {
        "goal": "实验目标描述",
        "logic_chain": ["逻辑步骤1", "逻辑步骤2"],
        "expected_alpha": "预期收益来源分析"
    },
    "engine_config": {
        "frequency": "day/30min/15min",
        "data_source": "511090",
        "aux_source": "511260",
        "initial_cash": 1000000.0
    },
    "parameters": {
        "n_units": 20,              # 最大持仓单元数
        "unit_size": 20000,         # 每个单元的基础规模
        "entry_threshold": -0.006,  # 入场阈值 (S3)
        "chase_threshold": 0.01,    # 动能追涨阈值 (S5)
        "grid_step": 0.015,         # 补仓步长
        "purify_buffer": 0.0,       # 提纯缓冲区 (防抖动)
        "stop_start": 0.015,        # 止盈启动点
        "stop_init": 0.005,         # 初始回撤容忍度
        "stop_expand": 0.2          # 利润扩张系数
    },
    "feature_flags": {
        "asymmetric_purify": True,  # 非对称提纯开关
        "momentum_chase": False,    # 动能追涨开关
        "profit_fission": False,    # 盈利裂变开关
        "atr_grid": False,          # 波动率网格开关
        "v_capture": False          # V形捕捉开关
    },
    "custom_slots": {
        "v_entry_threshold": -0.0025,
        "aux_threshold": -0.001,
        "v_profit_target": 0.003,
        "max_hold_bars": 16
    }
}
