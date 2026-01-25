# 🛠️ V6 Agentic 量化实验室：开发者导航与工程红线

## 1. 项目愿景 (The Vision)
本实验室旨在消除“灵感”与“代码”之间的摩擦。我们构建了一个**闭环科研站**：
**文字方案 (NLP) ➔ 标准协议 (JSON) ➔ 自动化回测 (Engine) ➔ 叙事化复盘 (Skill)**。

---

## 2. 核心架构：V6 Agentic Loop
V6 采用了“内核 MCP + 前端网桥”的分布式设计，开发者必须理解以下通讯链路：

1.  **灵感捕捉**：网页 UI 通过 `GET` 请求（信标技术）将文字发送至 `mcp_server.py`。
2.  **自动建模**：`autopilot.py` (或集成的 server) 调用 `skills/blueprint_parser.py` 将口语转化为符合 `schema.py` 的 JSON 协议，并写入 `proposal.json`。
3.  **人机共创**：网页 UI 轮询到 `proposal.json` 后弹出参数编辑器，用户确认/修改。
4.  **指令下达**：网页通过隐藏的 `<iframe>` 发送 `POST` 表单（劫持技术）至 `/run` 接口，绕过所有跨域限制。
5.  **结果存证**：引擎执行回测，将结果固化为 `results/` 下的永续 JSON。

---

## 3. 工程目录索引
*   **`/engine`**: 动力核心。`research_manager_v6.py` 负责协议解析与回测循环。
*   **`/server`**: 通讯塔。`mcp_server.py` 处理 Web 通讯；`v6_mcp_server.py` 提供标准 MCP 接口。
*   **`/skills`**: 助手大脑。`blueprint_parser.py` (建模专家) 与 `review_expert.py` (复盘专家)。
*   **`/results`**: 化石库。按频率（day/30min/15min）隔离存储的所有历史实验结果。
*   **`/frontend`**: 视觉中心。`app.html` 是所有实验室页面的母本。

---

## 4. 严禁逾越的“红线” (Critical Red Lines)

### 🔴 物理隔离与不可篡改
*   **严禁修改或覆盖已存在的 JSON 结果文件**。每个实验必须拥有唯一的 ID（如 `AUTO_时间戳`）。历史数据是进化的基石，不可被二次解释。

### 🔴 通讯协议一致性
*   所有新功能必须适配 `engine/schema.py` 定义的 JSON 结构。如果需要增加新开关，必须先在 `schema.py` 中定义，并保持对旧协议的向下兼容。

### 🔴 视觉与色彩契约
*   UI 必须保持“单源日期控制”。所有图表、日志高亮、曲线颜色必须保持视觉一致性，确保在 `app.html` 中统一管理样式。

### 🔴 计算精度
*   高频利息结算公式强制执行：`0.03 / (252 * Bars_Per_Day)`。严禁在分钟线维度使用粗暴的日线利息贴现。

---

## 5. 开发 SOP (How to Develop)

1.  **新增逻辑插槽**：
    *   在 `schema.py` 增加字段 ➔ 在 `research_manager_v6.py` 的 `run()` 循环中实现逻辑 ➔ 在 `blueprint_parser.py` 中增加对应的文字映射逻辑。
2.  **修改 UI**：
    *   只修改 `frontend/app.html` ➔ 运行 `refresh_ui.py` 脚本，将修改批量同步到所有频率的 `.html` 页面。
3.  **调试通讯**：
    *   检查 `server/server.log` 确认 POST 请求是否送达；检查 `proposal.json` 确认建模是否成功。

---

## 6. 当前研究前沿 (Research Frontier)
*   **实验 14 状态**：已完成 15min 维度的动能反转逻辑测试。
*   **进化重点**：目前的建模逻辑（BlueprintParser）对复杂口语的映射尚有提升空间；V7 的目标是引入“压力测试自动化 SOP”。

---
*Powered by Gemini 量化研究助手 @ 2026-01-25*
