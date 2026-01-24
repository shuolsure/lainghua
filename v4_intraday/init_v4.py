from research_manager import ResearchManager
import os, shutil

# 重置 results 目录以确保干净迁移
base_path = os.path.dirname(os.path.abspath(__file__))
results_dir = os.path.join(base_path, "results")
if os.path.exists(results_dir):
    shutil.rmtree(results_dir)
os.makedirs(results_dir)

# Initialize with 30min data
mgr = ResearchManager(data_filename='511090_30min.csv')

# --- 深度百科文案定义 ---
common_steps = [
    "【1. 埋伏入场】观测到 S3 短期斜率 < -0.6%，符合左侧埋伏信号，开启新线程低吸建仓。",
    "【2. 动态补仓】单元浮亏触及 1.5% 时注入新资金摊平，最多支持 5 次，强行拉低持仓均价。",
    "【3. 成本提纯】反弹至平均成本线时回收补仓金，仅保留 1 份底仓轻装上阵，进入盈利追踪模式。",
    "【4. 追踪止盈】盈利 > 1.5% 后开启宽幅保护。利用利润厚度自动扩张止盈间距，让利润奔跑。"
]

# 00: 静态基准 (Baseline for Intraday)
mgr.record_experiment(
    "00_BENCH", "00: 静态基准(Intraday)", "#8b949e", {}, {},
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

mgr.build_lab_page()
print("V4 (Intraday) 初始化完成，基准测试已运行。")
