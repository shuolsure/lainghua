# lianghua/v6_agent/skills/blueprint_parser.py

class BlueprintParser:
    def __init__(self, market_stats=None):
        self.stats = market_stats

    def suggest_parameters(self, user_intent):
        atr_step = self.stats.get("suggested_grid_step", 0.015) if self.stats else 0.015
        
        if "激进" in user_intent:
            atr_step *= 0.8
            entry_threshold = -0.003
        elif "稳健" in user_intent:
            atr_step *= 1.2
            entry_threshold = -0.01
        else:
            entry_threshold = -0.006

        return {
            "n_units": 20,               # 补全缺失参数
            "unit_size": 20000,          # 补全缺失参数
            "entry_threshold": round(entry_threshold, 4),
            "grid_step": round(atr_step, 4),
            "stop_start": round(atr_step * 1.5, 4),
            "stop_init": 0.005,
            "stop_expand": 0.2
        }

    def generate_protocol(self, strategy_id, name, user_text, hypothesis_goal):
        params = self.suggest_parameters(user_text)
        protocol = {
            "metadata": {
                "id": strategy_id,
                "name": name,
                "author": "V6_Autopilot"
            },
            "hypothesis": {
                "goal": hypothesis_goal,
                "logic_chain": ["自动建模：根据灵感提取核心参数", "自动对齐：适配当前 ATR 波动率"],
                "expected_alpha": "波动回归"
            },
            "engine_config": {
                "frequency": "15min",
                "data_source": "511090"
            },
            "parameters": params,
            "feature_flags": {
                "asymmetric_purify": True,
                "momentum_chase": False,
                "atr_grid": True,
                "v_capture": False
            }
        }
        return protocol