# 量化实验室 AI 助手指令手册 (LAB_GUIDELINES)

## 📌 项目定位
本项目是 30Y 国债 ETF 的永续进化实验平台。目标是执行 100+ 轮“假设-回测-复盘”，通过原子化分治寻找最优 Alpha。

## 🛠️ 核心架构 (V3 Perpetual)
1.  **数据固化**：结果必须存储在 `/v3_perpetual/results/[ID].json`。**严禁修改已存在的 JSON 文件**。
2.  **引擎调度**：使用 `v3_perpetual/research_manager.py` 进行实验。新实验需作为逻辑钩子注入。
3.  **UI 维护**：
    *   `lab_v3.html` 是唯一展示入口。
    *   必须保持全链路色彩一致性（排行、曲线、日志 ID）。
    *   日期筛选器是唯一的时间控制源。

## 🧬 逻辑组件库 (Engine Wiki)
新助手在设计实验时，可直接调用 `BacktestEngineV3` 已内置的逻辑开关：
*   `asymmetric_purify`: Slope10 > 0 时，反弹至成本不减仓。
*   `momentum_chase`: Slope5 > 1% 时，强制开启“突击单元”。
*   `profit_fission`: 盈利单元 > 3 时，新开单元规模 * 1.5。
*   `atr_grid`: 补仓间距由固定 1.5% 变为 1.2 * ATR / Price。
*   `global_safety`: 实时水位 > 15 且 S20 反转时，牺牲末位单元。

## 💻 环境与移植
*   **路径管理**：脚本内统一使用 `os.path.dirname(os.path.abspath(__file__))` 获取路径。严禁写死 `/Users/edward/...` 等绝对路径。
*   **数据源**：默认数据存放于项目根目录下的 `day/` 文件夹。

## ⚠️ 质量红线
*   **命名规范**：`ID: 六字名称`（如 07: 多因子策略）。
*   **严禁缩水**：如果评价报告只有一两句话，必须拒绝固化。
*   **严禁断裂**：流水日志的 `msg` 必须描述具体的决策因果（如：由于 S3 达到 X 开启单元）。

## 🎨 UI 视觉红线 (DO NOT BREAK)
1.  **颜色对齐**：排行卡片、图表曲线、底部标签、流水线单元 ID 必须使用 `results/[ID].json` 中定义的同一种颜色。
2.  **交互对齐**：日期筛选器必须是唯一的 X 轴缩放控制源。严禁启用 dataZoom 滑动条。
3.  **单行对齐**：流水表格必须支持横向滚动，确保“详情描述”在任何长度下都保持在单行，不撑开行高。

## 🚀 开启新会话的动作
当你第一次接手此项目时，请执行：
1.  `cat v3_perpetual/results/*.json | head -n 50` 了解历史实验。
2.  `cat v3_perpetual/research_manager.py` 学习引擎逻辑。
3.  阅读本指南，确保你的每一次 `record_experiment` 都符合上述 SOP。
