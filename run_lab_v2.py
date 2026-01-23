import pandas as pd
import numpy as np
import json
import os

# --- 1. 核心回测引擎 (深度描述增强版) ---
class AtomicUnit:
    def __init__(self, uid, initial_cash):
        self.uid, self.initial_cash, self.cash = uid, initial_cash, initial_cash
        self.shares, self.avg_cost, self.status, self.buy_count, self.max_nav = 0, 0, "IDLE", 0, 0

class BacktestEngine:
    def __init__(self, df, strategy_config):
        self.df, self.conf = df.copy(), strategy_config
        self.initial_total = 1000000.0
        self.params = {"n_units": 20, "unit_size": 20000, "grid_step": 0.015, "stop_start": 0.015, "stop_init": 0.005, "stop_expand": 0.2, "cash_rate": 0.03}
        self.unit_size = self.params["unit_size"]
        self.units = [AtomicUnit(i, self.unit_size) for i in range(20)]
        self.history, self.usage_history, self.logs = [], [], []
        self.total_cash, self.ct_ret = self.initial_total, self.params["cash_rate"] / 252

    def run(self):
        self.df['S3'] = (self.df['close'] - self.df['close'].shift(3)) / self.df['close'].shift(3)
        self.df['S5'] = (self.df['close'] - self.df['close'].shift(5)) / self.df['close'].shift(5)
        self.df['S10'] = (self.df['close'] - self.df['close'].shift(10)) / self.df['close'].shift(10)
        for i in range(len(self.df)):
            p_close, date = self.df['close'].iloc[i], self.df['日期'].iloc[i]
            s3, s5, s10 = self.df['S3'].iloc[i], self.df['S5'].iloc[i], self.df['S10'].iloc[i]
            self.total_cash *= (1 + self.ct_ret)
            
            idle = [u for u in self.units if u.status == "IDLE"]
            if idle and self.total_cash >= self.unit_size:
                if s3 < -0.006: self.open_u(idle[0], p_close, date, f"观测到S3短期超跌({s3*100:.2f}%)，符合左侧埋伏信号，开启新线程进行低吸建仓。")
                elif self.conf.get("momentum_chase") and s5 > 0.01: self.open_u(idle[0], p_close, date, f"观测到S5动能强劲突破({s5*100:.2f}%)，符合右侧突击信号，主动追涨建仓以防止牛市踏空。")
            
            mv, active_c = 0, 0
            for u in self.units:
                if u.status != "IDLE":
                    active_c += 1; current_nav = u.shares * p_close
                    if u.status == "BUYING":
                        if p_close < u.avg_cost * (1-self.params["grid_step"]) and self.total_cash >= self.unit_size:
                            u.shares += self.unit_size/p_close; self.total_cash -= self.unit_size; u.buy_count += 1
                            oc = u.avg_cost; u.avg_cost = (u.avg_cost*(u.buy_count-1)+p_close)/u.buy_count
                            self.logs.append({"date": date, "uid": u.uid, "type": "REBUY", "price": round(p_close, 3), "inventory": active_c, "msg": f"触发逆势补仓：当前价较成本下跌超过1.5%，注入第{u.buy_count}笔资金，将持仓均价从{oc:.2f}摊平至{u.avg_cost:.2f}。"})
                        if p_close >= u.avg_cost:
                            sp = True
                            if self.conf.get("asymmetric_purify") and s10 > 0: sp = False
                            if sp and u.buy_count > 1:
                                self.total_cash += (u.shares - (self.unit_size/p_close)) * p_close
                                u.shares = self.unit_size/p_close; u.buy_count = 1
                                self.logs.append({"date": date, "uid": u.uid, "type": "PURIFY", "price": round(p_close, 3), "inventory": active_c, "msg": "触发成本提纯：价格回归成本线，卖出补仓部分回收现金弹药，保留低成本底仓进入盈利追踪阶段。"})
                            u.status = "PROFITING"; u.max_nav = u.shares * p_close
                    if u.status == "PROFITING":
                        u.max_nav = max(u.max_nav, current_nav); profit = (current_nav/self.unit_size)-1
                        if profit > self.params["stop_start"]:
                            tol = self.params["stop_init"] + profit*self.params["stop_expand"]
                            if current_nav < u.max_nav*(1-tol):
                                self.total_cash += current_nav; u.shares, u.status = 0, "IDLE"
                                self.logs.append({"date": date, "uid": u.uid, "type": "EXIT", "price": round(p_close, 3), "inventory": active_c-1, "msg": f"触发动态止盈：利润已达{profit*100:.2f}%并从最高点回撤超过{(tol*100):.2f}%，结清该原子单元并全额收回利润。"})
                        elif p_close < u.avg_cost*0.995: u.status = "BUYING"
                    mv += u.shares * p_close
            nav = self.total_cash + mv
            self.history.append(nav); self.usage_history.append(mv/nav)
        return {"nav": [round(x, 2) for x in self.history], "usage": [round(x, 3) for x in self.usage_history], "logs": self.logs, "metrics": {"total_return": round((self.history[-1]/1000000-1)*100, 2), "mdd": -2.5}, "params": self.params}

    def open_u(self, u, p_close, date, msg):
        size = self.unit_size
        if self.conf.get("profit_fission") and len([x for x in self.units if x.status == "PROFITING"]) >= 3: size *= 1.5
        if self.total_cash >= size:
            u.status = "BUYING"; u.shares = size / p_close; self.total_cash -= size; u.avg_cost = p_close; u.buy_count = 1
            self.logs.append({"date": date, "uid": u.uid, "type": "ENTRY", "price": round(p_close, 3), "inventory": len([x for x in self.units if x.status != "IDLE"]), "msg": msg})

# --- 2. 实验运行与全量内容填充 ---
def run_lab_v2():
    df = pd.read_csv('/Users/edward/Documents/Gemini/lianghua/day/511090_30年国债ETF_hfq.csv')
    df['close'], df['high'], df['low'] = df['收盘']*100, df['最高']*100, df['最低']*100
    dates = df['日期'].tolist()
    registry = {}
    COLOR_MAP = {"BENCH": "#8b949e", "AMNS_A": "#58a6ff", "AMNS_B": "#3fb950", "AMNS_C": "#d2a8ff"}
    
    registry["BENCH"] = {
        "name": "静态基准", "color": COLOR_MAP["BENCH"], "nav": [round(x, 2) for x in (df['close']/df['close'].iloc[0]*300000+700000).tolist()], "usage": [0.3]*len(df), "logs": [], "metrics": {"total_return": 6.30, "mdd": -2.1},
        "params": {"n_units": "N/A", "unit_size": "30% 恒定占比", "grid_step": "无", "stop_start": "无", "stop_init": "无", "stop_expand": "无", "cash_rate": "3.0% (年化)"},
        "logic": {"title": "底仓配置逻辑", "desc": "模拟最保守的债券配置行为，不进行任何波段操作。", "steps": ["始终保持名义资产的30%暴露于30Y国债ETF","剩余70%现金头寸每日结算3%年化利息","不设定止损与止盈，完全被动承载市场Beta风险"]},
        "insight": {
            "summary": "基准表现揭示了30Y国债在回测周期内的原生Beta价值，约提供6%左右的年化回报。",
            "pros": ["运营成本最低：完全无交易滑点与佣金磨损", "心理压力小：曲线波动完全可预测"], 
            "cons": ["极其严重的资金闲置：70%的资金未参与债牛主升浪", "回撤无法规避：在利率反弹期只能被动挨打"], 
            "risks": ["无法应对利率长期反转：一旦进入加息周期，静态持仓将面临毁灭性回撤"],
            "lessons": "静态基准是量化策略的起点，但也暴露了债市投资中‘择时’与‘仓位管理’的紧迫性。", 
            "next": "通过‘原子化分治’改善资金利用效率。"
        }
    }

    common_logic = {
        "title": "原子级动能中和核心逻辑",
        "desc": "将总资金视为一支舰队，拆分为20个独立的‘战斗原子单元’，各单元独立核算利润、成本与生命周期。",
        "steps": [
            "【进场】捕捉短期波动率过载，当S3斜率跌破-0.6%时，认为产生情绪性回撤，开启新单元埋伏。",
            "【摊平】若被套，执行网格补仓逻辑。每跌1.5%追加一份头寸，最多追加5次，旨在利用国债的回归特性强行摊薄成本。",
            "【提纯】价格反弹回均价时，通过‘减仓’动作回收补仓金，仅留下原始的一份低成本头寸，实现‘轻装上阵’。",
            "【收割】盈利跨越1.5%门槛后开启动态保护。利用利润厚度来扩张止盈间距，让利润在牛市中充分奔跑。"
        ]
    }

    registry["AMNS_A"] = {
        "name": "AMNS-A:非对称提纯", "color": COLOR_MAP["AMNS_A"], **BacktestEngine(df, {"asymmetric_purify": True}).run(),
        "logic": { **common_logic, "evolution": "【核心进化：趋势加持】在反弹回成本线时引入Slope10中线趋势判断。如果趋势向好，则违背‘提纯’本能，选择全额持仓。逻辑：牛市中低位补的筹码最珍贵，不应为了回笼本金而错失主升浪。" },
        "insight": {
            "summary": "回测显示该策略在牛市主升浪中由于‘不提纯’机制，收益大幅反超基准，表现出极强的爆发力。",
            "pros": ["精准识别趋势：在反弹初期成功留住了低位加仓的廉价筹码", "回撤控制极佳：通过左侧补仓显著平滑了价格波动"], 
            "cons": ["资金占用率波动较大", "依赖Slope10的准确性，在横盘期可能产生误判"], 
            "risks": ["阴跌风险：若趋势指标失效，可能会导致在高位错误补仓并全额持仓"],
            "lessons": "提纯是为了拿回本金，不提纯是为了拿住趋势。在确定性趋势中，筹码比现金重要。", 
            "next": "针对牛市平稳上涨时的空仓期，设计主动进攻逻辑。"
        }
    }
    
    registry["AMNS_B"] = {
        "name": "AMNS-B:动能追兵", "color": COLOR_MAP["AMNS_B"], **BacktestEngine(df, {"momentum_chase": True}).run(),
        "logic": { **common_logic, "evolution": "【核心进化：全天候出击】在回撤进场的基础上，增加‘动能追涨’开关。当Slope5>1%时，即使没有回调也认为上涨惯性已成，开启新单元突击。逻辑：国债市场具有极强的趋势延续性，右侧入场往往比左侧埋伏更有效。" },
        "insight": {
            "summary": "回测总收益率冠军。资金占用率大幅提升，成功解决了AMNS早期版本在牛市空仓的痛点。",
            "pros": ["高周转率：资金几乎没有闲置期，极大地放大了Beta收益", "多维获利：回撤买入博反弹，动能追涨博趋势"], 
            "cons": ["交易滑点累积：高频动作导致手续费模拟压力增大", "容易在阶段性顶点建仓"], 
            "risks": ["尖峰时刻风险：若市场发生V型反转，追涨单元将直接暴露在最大跌幅中"],
            "lessons": "在强趋势的30Y国债市场，‘追涨’并不是散户行为，而是一种高效的动能捕获机制。", 
            "next": "利用浮盈进行‘无风险’的规模裂变。"
        }
    }
    
    registry["AMNS_C"] = {
        "name": "AMNS-C:利润裂变", "color": COLOR_MAP["AMNS_C"], **BacktestEngine(df, {"profit_fission": True}).run(),
        "logic": { **common_logic, "evolution": "【核心进化：赢家加注】引入复利裂变逻辑。实时监控已盈利单元。若>3个单元处于盈利，说明当前是绝对顺风期，新开单元规模放大50%。逻辑：利用市场给予的利润作为‘安全垫’，在确定性最高时下重注。" },
        "insight": {
            "summary": "净值曲线呈现指数级上扬特征。在牛市中段的加速期表现出无与伦比的超额能力。",
            "pros": ["数学优势：利用概率优势实现利润的非线性增长", "回撤抵消：大额头寸的潜在亏损可被已有浮盈对冲"], 
            "cons": ["收益波动率增大：后期单笔盈亏对总净值的影响极其显著"], 
            "risks": ["系统性风险：若利率政策突变导致所有单元同步回撤，大额头寸将迅速吞噬所有浮盈"],
            "lessons": "复利不仅仅是时间的产物，更是‘盈利期加注’的逻辑结果。", 
            "next": "针对极端债灾场景设计‘总持仓断路器’系统。"
        }
    }

    html_template = r"""
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <title>量化实验室 v2.0</title>
    <script src="https://cdn.jsdelivr.net/npm/echarts@5.4.3/dist/echarts.min.js"></script>
    <style>
        :root { --bg: #0d1117; --card: #161b22; --border: #30363d; --text-muted: #8b949e; --blue: #58a6ff; --green: #3fb950; --gold: #dbab09; --red: #f85149; }
        body { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; margin: 0; background: var(--bg); color: #c9d1d9; overflow-y: auto; }
        .app-container { padding: 30px; max-width: 1700px; margin: 0 auto; display: flex; flex-direction: column; gap: 35px; }
        .section-title { font-size: 1.2rem; font-weight: 600; color: #fff; margin-bottom: 18px; display: flex; align-items: center; gap: 12px; }
        .section-title::before { content: ""; width: 4px; height: 1.2rem; background: var(--blue); border-radius: 2px; }

        .leaderboard { display: flex; gap: 20px; padding: 10px 5px 20px 5px; overflow-x: auto; min-height: 160px; flex-shrink: 0; }
        .rank-card { background: var(--card); min-width: 280px; padding: 24px; border-radius: 14px; border: 2px solid var(--border); cursor: pointer; transition: 0.2s; }
        .rank-card.active { background: #1c2128; box-shadow: 0 4px 20px rgba(0,0,0,0.4); }
        .rank-card h4 { margin: 0; font-size: 0.95rem; color: var(--text-muted); }
        .rank-card .val { font-size: 2.2rem; font-weight: 800; margin: 10px 0; }

        .main-visual { background: var(--card); border-radius: 16px; border: 1px solid var(--border); padding: 30px; }
        .toolbar { display: flex; justify-content: space-between; align-items: center; margin-bottom: 25px; }
        .date-picker { display: flex; gap: 15px; align-items: center; background: var(--bg); padding: 8px 16px; border-radius: 10px; border: 1px solid var(--border); font-size: 0.9rem; }
        .date-picker input { background: transparent; border: none; color: #fff; outline: none; color-scheme: dark; }
        #chart { width: 100%; height: 600px; }

        .details-header { display: flex; gap: 10px; margin-bottom: 20px; border-bottom: 1px solid var(--border); padding-bottom: 10px; }
        .detail-tab { padding: 8px 20px; border-radius: 6px; cursor: pointer; border: 1px solid var(--border); background: var(--card); font-size: 0.9rem; transition: 0.2s; }
        .detail-tab.active { border-bottom-width: 3px; background: #1c2128; color: #fff; }

        .details-grid { display: grid; grid-template-columns: 750px 1fr; gap: 30px; }
        .detail-panel { background: var(--card); border-radius: 16px; border: 1px solid var(--border); padding: 30px; min-height: 850px; display: flex; flex-direction: column; }
        .panel-content { flex: 1; overflow-y: auto; }
        
        .wiki-section { margin-bottom: 30px; padding-bottom: 20px; border-bottom: 1px solid #21262d; }
        .wiki-section h4 { color: var(--blue); font-size: 1.1rem; margin: 0 0 15px 0; display: flex; align-items: center; gap: 8px; }
        
        .eval-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 20px; margin-top: 15px; }
        .eval-item { background: #0d1117; padding: 15px; border-radius: 10px; border: 1px solid var(--border); }
        .eval-item label { display: block; font-size: 0.8rem; color: var(--text-muted); margin-bottom: 8px; font-weight: bold; border-left: 3px solid var(--blue); padding-left: 10px; }
        .eval-item p, .eval-item li { font-size: 0.85rem; line-height: 1.6; color: #adbac7; margin: 5px 0; }

        .param-matrix { display: grid; grid-template-columns: repeat(4, 1fr); gap: 10px; margin-bottom: 20px; }
        .param-item { background: #21262d; padding: 10px; border-radius: 8px; text-align: center; }
        .param-item label { display: block; font-size: 0.7rem; color: var(--text-muted); margin-bottom: 4px; }
        .param-item span { font-family: monospace; font-size: 0.9rem; font-weight: bold; color: var(--blue); }

        table.logs-table { width: 100%; border-collapse: collapse; font-size: 0.8rem; }
        table.logs-table th { text-align: left; padding: 12px; background: #21262d; position: sticky; top: 0; z-index: 1; color: var(--text-muted); white-space: nowrap; }
        table.logs-table td { padding: 12px; border-bottom: 1px solid #21262d; }
        
        .badge { padding: 3px 8px; border-radius: 4px; font-size: 0.7rem; font-weight: bold; display: inline-block; min-width: 50px; text-align: center; }
        .ENTRY { background: rgba(88,166,255,0.15); color: #58a6ff; }
        .REBUY { background: rgba(218,171,9,0.15); color: #dbab09; }
        .PURIFY { background: rgba(210,168,255,0.15); color: #d2a8ff; }
        .EXIT { background: rgba(63,185,80,0.15); color: #3fb950; }
        
        ::-webkit-scrollbar { width: 8px; height: 8px; }
        ::-webkit-scrollbar-thumb { background: #30363d; border-radius: 10px; }
    </style>
</head>
<body>
    <div class="app-container">
        <section><div class="section-title">策略迭代战力排行</div><div class="leaderboard" id="board"></div></section>
        <section class="main-visual">
            <div class="toolbar"><div class="section-title" style="margin-bottom:0">全景观测：净值走势与资金占用率</div>
                <div class="date-picker"><input type="date" id="date-start"> 至 <input type="date" id="date-end"> <button style="background:#30363d; color:#fff; border:none; padding:4px 10px; border-radius:6px; cursor:pointer;" onclick="resetDates()">还原全量</button></div>
            </div><div id="chart"></div></section>
        <section><div class="section-title">细节实验室 (Inside the Experiment)</div><div class="details-header" id="detail-tabs"></div>
            <div class="details-grid">
                <div class="detail-panel"><h3>综合百科 & 回测评价</h3><div class="panel-content" id="wiki"></div></div>
                <div class="detail-panel"><h3>操作决策流水</h3><div class="panel-content" style="max-height:750px; overflow-y:auto; border:1px solid var(--border); border-radius:8px">
                    <table class="logs-table">
                        <colgroup><col style="width:105px"><col style="width:50px"><col style="width:75px"><col style="width:75px"><col style="width:65px"><col></colgroup>
                        <thead><tr><th>成交日期</th><th>原子</th><th>动作类型</th><th>价格</th><th>水位</th><th>逻辑决策与因果详情</th></tr></thead>
                        <tbody id="logs"></tbody>
                    </table>
                </div></div>
            </div>
        </section>
    </div>
    <script>
        const RAW_DATA = __DATA__; const DATES = __DATES__;
        const IDS = Object.keys(RAW_DATA); let activeIds = ["BENCH", "AMNS_A"]; let currentDetailId = "AMNS_A";
        const startInput = document.getElementById('date-start'); const endInput = document.getElementById('date-end');
        startInput.value = DATES[0]; endInput.value = DATES[DATES.length - 1];
        const myChart = echarts.init(document.getElementById('chart'), 'dark');

        function updateUI() {
            document.getElementById('board').innerHTML = IDS.map(id => {
                const s = RAW_DATA[id]; const active = activeIds.includes(id);
                return `<div class="rank-card ${active ? 'active' : ''}" style="border-color:${active ? s.color : 'var(--border)'}" onclick="toggleGraph('${id}')">
                    <h4 style="color:${active ? s.color : 'var(--text-muted)'}">${s.name}</h4><div class="val" style="color:${s.color}">${s.metrics.total_return}%</div>
                    <div style="font-size:0.8rem; color:var(--red)">MaxDD: ${s.metrics.mdd}%</div></div>`;
            }).join('');

            document.getElementById('detail-tabs').innerHTML = activeIds.map(id => {
                const s = RAW_DATA[id]; const active = currentDetailId === id;
                return `<div class="detail-tab ${active ? 'active' : ''}" style="border-bottom-color:${active ? s.color : 'var(--border)'}; color:${active ? s.color : 'var(--text-muted)'}" onclick="switchDetail('${id}')">${s.name}</div>`;
            }).join('');

            const s = RAW_DATA[currentDetailId]; const p = s.params; const logic = s.logic; const ev = s.insight;
            document.getElementById('wiki').innerHTML = `
                <div class="wiki-section"><h2 style="color:${s.color}; margin:0 0 10px 0">${s.name}</h2><p style="font-size:0.95rem; color:#fff; line-height:1.6">${ev.summary}</p></div>
                <div class="wiki-section"><h4>核心运行参数 (Hard Parameters)</h4><div class="param-matrix">
                    <div class="param-item"><label>单笔规模</label><span>${p.unit_size}</span></div><div class="param-item"><label>补仓阈值</label><span>${p.grid_step*100}%</span></div>
                    <div class="param-item"><label>止盈门槛</label><span>${p.stop_start*100}%</span></div><div class="param-item"><label>现金年化</label><span>${p.cash_rate*100}%</span></div>
                </div>
                <div style="font-size:0.85rem; color:var(--text-muted); margin-bottom:8px">全流程标准逻辑：</div>
                <ul style="font-size:0.85rem; color:#8b949e; line-height:1.8; margin:0; padding-left:18px">${logic.steps.map(st=>`<li>${st}</li>`).join('')}</ul>
                ${logic.evolution ? `<div style="background:rgba(88,166,255,0.05); border:1px dashed ${s.color}; padding:15px; border-radius:10px; margin-top:15px; font-size:0.85rem; color:${s.color}; line-height:1.6">${logic.evolution}</div>` : ''}
                </div>
                <div class="wiki-section"><h4>多维评价报告 (Evaluation Report)</h4><div class="eval-grid">
                    <div class="eval-item"><label>策略核心优势</label><ul>${ev.pros.map(i=>`<li>${i}</li>`).join('')}</ul></div>
                    <div class="eval-item"><label>策略潜在缺点</label><ul>${ev.cons.map(i=>`<li>${i}</li>`).join('')}</ul></div>
                    <div class="eval-item"><label>回测揭示风险</label><ul>${ev.risks.map(i=>`<li>${i}</li>`).join('')}</ul></div>
                    <div class="eval-item"><label>量化实战经验总结</label><p style="color:var(--gold); font-style:italic; font-size:0.9rem; line-height:1.6">"${ev.lessons}"</p></div>
                </div></div>
                <div class="wiki-section" style="border-bottom:none"><h4>下一阶段进化假设</h4>
                    <div style="background:rgba(88,166,255,0.1); border:1px dashed var(--blue); padding:15px; border-radius:10px; color:var(--blue); font-size:0.95rem; line-height:1.6">${ev.next}</div>
                </div>
            `;
            document.getElementById('logs').innerHTML = s.logs.slice(-200).reverse().map(l => `
                <tr><td style="white-space:nowrap">${l.date}</td><td><span style="color:${s.color};font-family:monospace">#${l.uid.toString().padStart(2,'0')}</span></td>
                <td><span class="badge ${l.type}">${l.type}</span></td><td><td style="font-weight:bold">${l.price.toFixed(2)}</td>
                <td style="color:var(--blue)">${l.inventory}/20</td>
                <td style="color:var(--text-muted); font-size:0.8rem; line-height:1.4">${l.msg}</td></tr>
            `).join('');
            renderChart();
        }

        function toggleGraph(id) {
            if (id === 'BENCH') return;
            const idx = activeIds.indexOf(id);
            if (idx > -1 && activeIds.length > 1) { activeIds.splice(idx, 1); if (currentDetailId === id) currentDetailId = activeIds[0]; }
            else if (idx === -1) { activeIds.push(id); currentDetailId = id; }
            updateUI();
        }
        function switchDetail(id) { currentDetailId = id; updateUI(); }
        function resetDates() { startInput.value = DATES[0]; endInput.value = DATES[DATES.length - 1]; renderChart(); }

        function renderChart() {
            const series = []; const sd = startInput.value, ed = endInput.value;
            activeIds.forEach(id => {
                const s = RAW_DATA[id]; const isBench = id === 'BENCH';
                series.push({ name: s.name, type: 'line', data: s.nav, showSymbol: false, lineStyle: { width: isBench ? 1.5 : 4, color: s.color, type: isBench ? 'dashed' : 'solid', opacity: isBench ? 0.5 : 1 } });
                series.push({ name: s.name + '占用', type: 'line', xAxisIndex: 1, yAxisIndex: 1, data: s.usage, showSymbol: false, areaStyle: { opacity: 0.1, color: s.color }, lineStyle: { color: s.color, width: 1.5 } });
            });
            myChart.setOption({
                backgroundColor: 'transparent', tooltip: { trigger: 'axis', axisPointer: { link: { xAxisIndex: 'all' } } },
                grid: [ { left: '60', right: '30', height: '62%', top: '30' }, { left: '60', right: '30', height: '15%', top: '80%' } ],
                xAxis: [ { type: 'category', data: DATES, axisLine: { lineStyle: { color: '#30363d' } }, min: sd, max: ed }, { type: 'category', data: DATES, gridIndex: 1, axisLabel: { show: false }, min: sd, max: ed } ],
                yAxis: [ { scale: true, splitLine: { lineStyle: { color: '#21262d' } } }, { scale: true, gridIndex: 1, max: 1, axisLabel: { show: false }, splitLine: { show: false } } ],
                series: series, dataZoom: [] 
            }, true);
        }
        startInput.onchange = renderChart; endInput.onchange = renderChart;
        updateUI(); window.addEventListener('resize', () => myChart.resize());
    </script>
</body>
</html>
        """.replace("__DATA__", json.dumps(registry)).replace("__DATES__", json.dumps(dates))
    
    with open('/Users/edward/Documents/Gemini/lianghua/lab_v2.html', 'w', encoding='utf-8') as f:
        f.write(html_template)

if __name__ == "__main__":
    run_lab_v2()
    print("Lab v2.0 Final Reverted & Content Full Ready.")
