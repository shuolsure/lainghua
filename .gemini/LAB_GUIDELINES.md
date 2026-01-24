# 量化实验室 AI 助手指令手册 (V5 Perpetual)

## 📌 项目定位
本项目是 30Y 国债 ETF 的永续进化实验平台。目标是执行 100+ 轮“假设-回测-复盘”，通过原子化分治寻找最优 Alpha。

## 🛠️ 核心架构
1.  **物理分流**：实验结果严格隔离在 `/v5_multi_freq/results/{day|30min|15min}/`。
2.  **存证保护**：严禁修改或覆盖已存在的历史 JSON 文件。
3.  **UI 渲染**：修改 UI 必须在 `v5_multi_freq/template.html` 完成。

## 🧬 逻辑组件库 (Engine Wiki)
设计实验时，优先调用 `BacktestEngineV3` 已内置的逻辑开关：
*   `asymmetric_purify`: Slope10 > 0 时，反弹至成本不减仓。
*   `momentum_chase`: Slope5 > 强动能阈值时，强制开启“突击单元”。
*   `profit_fission`: 盈利单元 > 3 时，新开单元规模 * 1.5。
*   `atr_grid`: 补仓间距由固定 1.5% 变为 1.2 * ATR / Price。
*   `global_safety`: 实时水位 > 15 且 S20 反转时，牺牲末位单元。

## ⚠️ 质量红线
*   **命名规范**：`ID: 六字名称`（如 07: 多因子策略）。
*   **五维叙事法**：每一个新实验（record_experiment）必须包含：参数矩阵、逻辑链条、多维评价（优缺点/风险）、量化经验、下一代进化假设。
*   **严禁缩水**：`_validate_sop` 拒绝只有一两句话的报告；经验描述长度需 > 10 字符。
*   **因果流水**：交易流水 `msg` 必须描述决策因果（如：由于 S3 达到 X 开启单元）。

## 🎨 UI 视觉红线 (DO NOT BREAK)
1.  **颜色全链路对齐**：排行卡片、曲线、底部标签、流水线单元 ID 必须使用同一种颜色。
2.  **交互对齐**：日期筛选器是唯一的 X 轴控制源。严禁启用 dataZoom 滑动条。
3.  **单行对齐**：流水表格必须支持横向滚动，确保“详情描述”在任何长度下都保持在单行，不撑开行高。

## 🚀 开启新会话的动作 (MANDATORY)
当你接手本项目或开启新会话时，必须且只能执行：
1.  **全局感知**：读取 `README.md`。
2.  **规约对齐**：读取 `.gemini/` 下的 `ENGINEERING_GUIDE.md` 和 `LAB_GUIDELINES.md`。
3.  **历史对齐**：执行 `cat v5_multi_freq/results/day/*.json | head -n 50` 了解历史实验。
4.  **架构对齐**：读取 `v5_multi_freq/research_manager.py` 学习逻辑插槽。

---
*Powered by Gemini 量化研究助手*
