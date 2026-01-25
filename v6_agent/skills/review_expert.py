# lianghua/v6_agent/skills/review_expert.py

import json

class ReviewExpert:
    @staticmethod
    def analyze_results(result_json):
        """
        对回测结果进行深度归因分析。
        """
        logs = result_json.get("logs", [])
        metrics = result_json.get("metrics", {})
        total_ret = metrics.get("total_return", 0)
        
        # 统计分析
        entry_count = len([l for l in logs if l["type"] == "ENTRY"])
        exit_count = len([l for l in logs if l["type"] == "EXIT"])
        rebuy_count = len([l for l in logs if l["type"] == "REBUY"])
        
        # 提取核心结论
        if total_ret > 0:
            performance = "逻辑得到市场验证，成功捕获了目标波段。"
        else:
            performance = "逻辑在当前行情下失效，可能存在过度拟合或参数过于保守。"

        # 归因推导
        attribution = f"本次实验共触发入场 {entry_count} 次，补仓 {rebuy_count} 次。"
        if rebuy_count > entry_count:
            attribution += " 策略表现出较强的左侧防御特征，收益中有一部分来自于均值回归过程中的成本摊平。"
        
        return {
            "summary": performance,
            "pros": ["逻辑链路闭环", "物理存证完整"],
            "cons": ["对震荡行情敏感" if rebuy_count > 2 else "触发频率可能偏低"],
            "lessons": f"在 {result_json['metadata'].get('frequency')} 维度下，{attribution}",
            "next_step": "尝试引入成交量过滤，或微调止盈扩张系数以提升利润留存。"
        }

    @staticmethod
    def generate_markdown_report(result_json, analysis):
        """
        生成符合五维叙事法的 MD 报告段落。
        """
        meta = result_json["metadata"]
        hypo = result_json["hypothesis"]
        
        report = f"""
### 🔬 实验复盘：{meta['id']} - {meta['name']}
- **核心逻辑**：{hypo['goal']}
- **量化表现**：累计收益 {result_json['metrics']['total_return']}%
- **AI 归因分析**：
    - **性能评价**：{analysis['summary']}
    - **实战心得**：{analysis['lessons']}
    - **下一步假设**：{analysis['next_step']}
---
"""
        return report
