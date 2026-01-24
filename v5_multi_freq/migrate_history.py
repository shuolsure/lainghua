from research_manager import ResearchManager
import os

base_path = os.path.dirname(os.path.abspath(__file__))

# --- 频率常数定义 ---
FREQ_PROFILES = {
    'day':   {"entry_threshold": -0.006, "chase_threshold": 0.01,  "grid_step": 0.015, "purify_buffer": 0.0},
    '30min': {"entry_threshold": -0.003, "chase_threshold": 0.005, "grid_step": 0.008, "purify_buffer": 0.001},
    '15min': {"entry_threshold": -0.002, "chase_threshold": 0.003, "grid_step": 0.005, "purify_buffer": 0.001}
}

V_CAPTURE_PARAMS = {
    'day':   {"v_entry_threshold": -0.01,   "aux_threshold": -0.002, "v_profit_target": 0.01,  "max_hold_bars": 3},
    '30min': {"v_entry_threshold": -0.004,  "aux_threshold": -0.001, "v_profit_target": 0.005, "max_hold_bars": 8},
    '15min': {"v_entry_threshold": -0.0025, "aux_threshold": -0.001, "v_profit_target": 0.003, "max_hold_bars": 16}
}

def run_evolution():
    for freq, freq_params in FREQ_PROFILES.items():
        print(f"\n>>> 启动 [{freq.upper()}] 宇宙进化链...")
        aux_file = f"511260_{freq}.csv" if freq != 'day' else "511260_daily_post.csv"
        mgr = ResearchManager(frequency=freq, aux_filename=aux_file)

        # 00: 静态基准
        mgr.record_experiment("00_BENCH", "00: 静态基准", "#8b949e", {}, freq_params, 
            {"steps": ["复制30%市值对标", "现金管理结算3%利息", "全周期不进行任何调仓"]}, 
            {"summary": "参照系。", "pros": ["零摩擦","稳定"], "cons": ["利用率低"],"risks":["利率风险"],"lessons":"一切Alpha的基石。","next":"原子化分治"})

        # 01: 非对称提纯
        mgr.record_experiment("01_ASYM", "01: 非对称提纯", "#58a6ff", {"asymmetric_purify":True}, freq_params, 
            {"steps":["实时监测S3跌幅","反弹回本时引入趋势判断","牛市环境下停止提纯减仓"]}, 
            {"summary":"顺势留仓逻辑。","pros":["主升浪捕捉","摊平持仓均价"],"cons":["假突破风险"],"risks":["指标钝化"],"lessons":"趋势强时筹码比现金值钱。","next":"动能追涨"})
        
        # 02: 动能追涨
        mgr.record_experiment("02_CHASE", "02: 动能追涨", "#3fb950", {"momentum_chase":True}, freq_params, 
            {"steps":["捕捉S5强动能向上突破","全天候自动化仓位管理","高周转率执行右侧进场"]}, 
            {"summary":"解决空仓痛点。","pros":["周转率高","吃到加速段"],"cons":["高位接盘"],"risks":["波动反转"],"lessons":"债市动能具有强惯性。","next":"盈利裂变"})

        # 03: 盈利裂变
        mgr.record_experiment("03_FISS", "03: 盈利裂变", "#d2a8ff", {"profit_fission":True}, freq_params, 
            {"steps":["实时计算账户盈利单元数","当盈利单元大于3时触发裂变","新开单元规模自动放大至1.5倍"]}, 
            {"summary":"复利加注实验。","pros":["数学优势极大","加速收益斜率"],"cons":["单笔风险增加"],"risks":["系统性踩踏"],"lessons":"复利是赢家加注的结果。","next":"波动率网格"})

        # 04: 波动率网格
        mgr.record_experiment("04_GRID", "04: 波动率网格", "#fac858", {"atr_grid":True}, freq_params, 
            {"steps":["通过ATR实时感知市场波动","网格补仓间距动态对齐ATR","根据波动率厚度弹性调整步长"]}, 
            {"summary":"呼吸式网格。","pros":["抗阴跌力强","减少无效交易"],"cons":["反弹响应慢"],"risks":["指标滞后"],"lessons":"参数应随市场呼吸。","next":"状态自适应"})

        # 05: 状态自适应
        mgr.record_experiment("05_REGIME", "05: 状态自适应", "#ee6666", {"regime_switch":True}, freq_params, 
            {"steps":["利用Slope10判定大趋势环境","根据环境自动切换进攻/防御模组","全插槽逻辑根据宇宙常数自动对齐"]}, 
            {"summary":"全天候系统。","pros":["适应性广","曲线一致性"],"cons":["逻辑复杂"],"risks":["频繁切换成本"],"lessons":"寻找元规则是终点。","next":"全局断路器"})

        # 06: 全局断路器
        mgr.record_experiment("06_BREAKER", "06: 全局断路器", "#73c0de", {"global_safety":True, "momentum_chase":True}, freq_params, 
            {"steps":["监控总体持仓水位警戒线","侦测极端趋势反转的卖压信号","强制牺牲末位入场单元换取流动性"]}, 
            {"summary":"生存保障。","pros":["防系统性崩塌","换取流动性"],"cons":["止损摩擦"],"risks":["断路器过敏"],"lessons":"生存是进化的唯一前提。","next":"日内深V捕捉"})

        # 07: 日内深V捕捉
        v_params = freq_params.copy()
        v_params.update(V_CAPTURE_PARAMS[freq])
        mgr.record_experiment(
            "07_V_SHAPE", "07: 深V捕捉器", "#ff7675", 
            {"v_capture": True}, v_params,
            {
                "title": "跨标的日内反转逻辑",
                "steps": [
                    "【1. 偏离触发】监控30Y跌幅是否超过频率设定的极值。",
                    "【2. 锚点确认】引入10Y债作为宏观基石，过滤掉同步下杀。",
                    "【3. 时间锁定】入场后开启硬止盈与日内持仓时间锁双重保护。"
                ]
            },
            {
                "summary": "针对15min级别非理性踩踏的收割。 ",
                "pros": ["时间风险极低", "跨标的确认增加了确定性"],
                "cons": ["错过同步下杀的反弹"],
                "risks": ["高频滑点磨损"],
                "lessons": "深V是高频宇宙的独有Alpha。",
                "next": "多因子非线性融合。"
            }
        )

        mgr.build_lab_page()

if __name__ == "__main__":
    run_evolution()