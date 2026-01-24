from research_manager import ResearchManager
import os

# --- 1. 专项环境配置 ---
FREQ = '15min'
STRATEGY_ID = '07_V_SHAPE'
base_path = os.path.dirname(os.path.abspath(__file__))

# --- 2. 实验假设设计 (The Science) ---
hypo = {
    "goal": "验证在 15min 高频维度下，通过跨标的相关性过滤（10Y债锚点），捕捉非理性踩踏后的‘秒级回升’ Alpha。",
    "design": "采用‘空间换时间’策略。当 30Y 出现 45 分钟内超 0.25% 的急跌，且 10Y 债并未同步崩塌时，判定为流动性踩踏，入场博取 0.3% 的日内反抽。",
    "params_why": [
        "v_entry_threshold (-0.25%): 15min 维度的显著偏离标准。",
        "aux_threshold (-0.1%): 10Y 债的‘宏观底线’，防止在债灾中接飞刀。",
        "v_profit_target (0.3%): 放弃长波段，只吃最确定的均值回归段。",
        "max_hold_bars (16): 强制 4 小时平仓，利用极短的暴露时间降低隔夜风险。"
    ],
    "expectation": "预期净值曲线将摆脱平滑斜线，呈现出与市场踩踏事件高度同步的、阶梯状的波段收益脉冲。"
}

def run_precision_experiment():
    # 挂载 10Y 债辅助数据
    mgr = ResearchManager(frequency=FREQ, aux_filename=f"511260_{FREQ}.csv")

    # 精修版参数：将利息设为 0 以观察纯策略波动 (或保持 3% 但关注波段)
    v_params = {
        "unit_size": 20000,
        "v_entry_threshold": -0.0025,
        "aux_threshold": -0.001,
        "v_profit_target": 0.003,
        "max_hold_bars": 16, # 4小时
        "cash_rate": 0.0 # 专项测试：归零利息，看纯 Alpha 波动
    }

    print(f"\n🚀 正在执行 [{FREQ}] 专项精修实验: {STRATEGY_ID}")
    
    mgr.record_experiment(
        STRATEGY_ID, "07: 深V捕捉器 (15min 精修)", "#ff7675",
        {"v_capture": True}, v_params,
        {
            "steps": [
                "【1. 偏离触发】监控 30Y 跌幅是否超过 0.25%。",
                "【2. 锚点确认】引入 10Y 债作为过滤，跌幅需小于 0.1%。",
                "【3. 限时离场】4 小时内未获利 0.3% 则强制平仓。"
            ]
        },
        {
            "summary": "15min 专项版，剥离了固定利息干扰，直击日内踩踏逻辑。",
            "pros": ["Alpha 纯度极高", "回撤与时间高度解耦"],
            "cons": ["极度依赖盘中波动率"],
            "risks": ["连续踩踏导致的时间止损累积"],
            "lessons": "在高频维度，不赚钱的持仓每分钟都是风险。",
            "next": "引入成交量因子增强踩踏判别的准确率。"
        },
        hypothesis=hypo # 注入实验假设
    )

    mgr.build_lab_page()
    print(f"✅ 专项实验固化完成，请查看 lab_v5_{FREQ}.html")

if __name__ == "__main__":
    run_precision_experiment()
