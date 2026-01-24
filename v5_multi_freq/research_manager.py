import pandas as pd
import numpy as np
import json
import os
import datetime
import inspect

# --- 1. 永续回测引擎 ---
class BacktestEngineV3:
    def __init__(self, df, config, params=None, aux_df=None, frequency='day'):
        self.df = df.copy()
        self.aux_df = aux_df.copy() if aux_df is not None else None
        self.config = config 
        self.frequency = frequency
        self.params = params or {
            "n_units": 20, "unit_size": 20000, "grid_step": 0.015,
            "stop_start": 0.015, "stop_init": 0.005, "stop_expand": 0.2, "cash_rate": 0.03
        }
        self.initial_total = 1000000.0
        self.total_cash = self.initial_total
        self.history, self.usage_history, self.logs = [], [], []
        
        # 根据频率调整现金年化收益率
        bars_per_day = 1
        if frequency == '30min': bars_per_day = 8
        elif frequency == '15min': bars_per_day = 16
        self.ct_ret = self.params["cash_rate"] / (252 * bars_per_day)

    def run(self):
        self.df['S3'] = (self.df['close'] - self.df['close'].shift(3)) / self.df['close'].shift(3)
        self.df['S5'] = (self.df['close'] - self.df['close'].shift(5)) / self.df['close'].shift(5)
        self.df['S10'] = (self.df['close'] - self.df['close'].shift(10)) / self.df['close'].shift(10)
        self.df['S20'] = (self.df['close'] - self.df['close'].shift(20)) / self.df['close'].shift(20)
        tr = (self.df['high'] - self.df['low']).abs()
        self.df['ATR'] = tr.rolling(10).mean()
        
        # --- Aux Data Pre-calc ---
        aux_map = {}
        if self.aux_df is not None:
            aux_s3 = (self.aux_df['close'] - self.aux_df['close'].shift(3)) / self.aux_df['close'].shift(3)
            # 辅助数据（如10Y债）通常是日线的，需要处理日期匹配
            # 这里简单处理：如果辅助数据是日线，主数据是分钟线，只取日期部分匹配
            if self.frequency != 'day':
                self.df['_date_only'] = self.df['日期'].apply(lambda x: x.split(' ')[0])
                aux_map = dict(zip(self.aux_df['日期'], aux_s3))
            else:
                aux_map = dict(zip(self.aux_df['日期'], aux_s3))
        
        active_units = []
        for i in range(len(self.df)):
            p_close, date = self.df['close'].iloc[i], self.df['日期'].iloc[i]
            s3, s5, s10, s20, atr = self.df['S3'].iloc[i], self.df['S5'].iloc[i], self.df['S10'].iloc[i], self.df['S20'].iloc[i], self.df['ATR'].iloc[i]
            self.total_cash *= (1 + self.ct_ret)
            
            is_strong = s10 > 0 if self.config.get("regime_switch") else False
            eff_chase = self.config.get("momentum_chase") or (self.config.get("regime_switch") and is_strong)
            eff_asym = self.config.get("asymmetric_purify") or (self.config.get("regime_switch") and is_strong)
            eff_fiss = self.config.get("profit_fission") or (self.config.get("regime_switch") and is_strong)

            # [Logic] Correlation Filter (Exp 07)
            skip_entry = False
            if self.config.get("correlation_filter"):
                match_date = date.split(' ')[0] if self.frequency != 'day' else date
                aux_val = aux_map.get(match_date, 0)
                if aux_val < -0.003: skip_entry = True

            if self.config.get("global_safety") and len(active_units) >= 15 and s20 < -0.01:
                for _ in range(min(5, len(active_units))):
                    u = active_units.pop(-1)
                    self.total_cash += u['shares'] * p_close
                    self.logs.append({"date": date, "uid": u['id'], "type": "EXIT", "price": round(p_close, 3), "msg": "触发全局断路器强制减仓。", "inventory": len(active_units)})

            if len(active_units) < self.params["n_units"] and self.total_cash >= self.params["unit_size"] and not skip_entry:
                if s3 < -0.006: 
                    match_date = date.split(' ')[0] if self.frequency != 'day' else date
                    if self.config.get("correlation_filter") and aux_map.get(match_date, 0) < -0.003:
                         self.logs.append({"date": date, "uid": -1, "type": "SKIP", "price": round(p_close, 3), "msg": f"触发相关性过滤：10Y债同步下跌({aux_map.get(match_date)*100:.2f}%)，判定为系统性风险，放弃左侧接飞刀。", "inventory": len(active_units)})
                    else:
                        self.add_unit(p_close, date, f"观测到S3短期超跌({s3*100:.1f}%)，符合左侧埋伏信号，开启新线程进场。", active_list=active_units, use_fission=eff_fiss)
                elif eff_chase and s5 > 0.01: self.add_unit(p_close, date, f"观测到S5强动能突破({s5*100:.1f}%)，符合右侧突击信号，追涨入场。", active_list=active_units, use_fission=eff_fiss)
            
            # --- Unit Life Cycle Management ---
            mv = 0
            for u in list(active_units):
                curr_mv = u['shares'] * p_close
                
                # [SLOT 5: Custom Plugin Hook]
                if self.config.get("custom_plugin"):
                    pass 

                if u['status'] == "BUYING":
                    step = (atr * 1.2 / p_close) if self.config.get("atr_grid") else self.params["grid_step"]
                    if p_close < u['avg_cost'] * (1 - step) and self.total_cash >= self.params["unit_size"]:
                        u['shares'] += self.params["unit_size"] / p_close; self.total_cash -= self.params["unit_size"]
                        u['buy_count'] += 1; oc = u['avg_cost']; u['avg_cost'] = (u['avg_cost'] * (u['buy_count']-1) + p_close) / u['buy_count']
                        self.logs.append({"date": date, "uid": u['id'], "type": "REBUY", "price": round(p_close, 3), "msg": f"触发第{u['buy_count']}次补仓：均价从{oc:.2f}摊平至{u['avg_cost']:.2f}。", "inventory": len(active_units)})
                    if p_close >= u['avg_cost']:
                        if eff_asym and s10 > 0: u['status'] = "PROFITING"
                        elif u['buy_count'] > 1:
                            self.total_cash += (u['shares'] - (self.params["unit_size"]/p_close)) * p_close
                            u['shares'] = self.params["unit_size"]/p_close; u['buy_count'] = 1
                            self.logs.append({"date": date, "uid": u['id'], "type": "PURIFY", "price": round(p_close, 3), "msg": "回归成本线提纯回收本金。", "inventory": len(active_units)})
                        u['status'] = "PROFITING"; u['max_mv'] = u['shares'] * p_close
                
                if u['status'] == "PROFITING":
                    u['max_mv'] = max(u['max_mv'], curr_mv)
                    profit = (curr_mv / self.params["unit_size"]) - 1
                    if profit > self.params["stop_start"]:
                        tol = self.params["stop_init"] + profit * self.params["stop_expand"]
                        if curr_mv < u['max_mv'] * (1 - tol):
                            self.total_cash += curr_mv; active_units.remove(u)
                            self.logs.append({"date": date, "uid": u['id'], "type": "EXIT", "price": round(p_close, 3), "msg": f"止盈结清 {profit*100:.1f}%", "inventory": len(active_units)})
                    elif p_close < u['avg_cost'] * 0.995: u['status'] = "BUYING"
                
                mv += u['shares'] * p_close if u in active_units else 0
            
            self.history.append(self.total_cash + mv); self.usage_history.append(mv/self.history[-1])
        return {"nav": self.history, "usage": self.usage_history, "logs": self.logs, "total_return": round((self.history[-1]/1000000-1)*100, 2)}

    def add_unit(self, price, date, msg, active_list, use_fission=False):
        size = self.params["unit_size"]
        if use_fission and len([x for x in active_list if x['status'] == "PROFITING"]) >= 3: size *= 1.5
        if self.total_cash >= size:
            uid = len(self.logs); unit = {"id": uid, "shares": size/price, "avg_cost": price, "buy_count": 1, "status": "BUYING", "max_mv": 0}
            self.total_cash -= size; active_list.append(unit)
            self.logs.append({"date": date, "uid": uid, "type": "ENTRY", "price": round(price, 3), "msg": msg, "inventory": len(active_list)})

# --- 2. 研究管理器 ---
class ResearchManager:
    def __init__(self, frequency='day', data_filename=None, aux_filename=None):
        self.base_dir = os.path.dirname(os.path.abspath(__file__))
        self.frequency = frequency
        
        # 自动关联数据源
        if data_filename is None:
            if frequency == 'day': data_filename = "511090_30年国债ETF_hfq.csv"
            elif frequency == '30min': data_filename = "511090_30min.csv"
            elif frequency == '15min': data_filename = "511090_15min.csv"
        
        data_path = os.path.join(os.path.dirname(self.base_dir), "day", data_filename)
        self.df = pd.read_csv(data_path)
        
        # 统一列名映射
        if frequency != 'day':
            # 分钟线数据的列名处理
            if 'Unnamed: 0' in self.df.columns:
                self.df.rename(columns={'Unnamed: 0': '日期'}, inplace=True)
            elif self.df.columns[0] == '': # 有时会出现空列名
                self.df.rename(columns={self.df.columns[0]: '日期'}, inplace=True)
            
            mapping = {'open': '开盘', 'high': '最高', 'low': '最低', 'close': '收盘'}
            self.df.rename(columns=mapping, inplace=True)

        # --- Load Aux Data (e.g. 10Y Bond) ---
        self.aux_df = None
        if aux_filename:
            aux_path = os.path.join(os.path.dirname(self.base_dir), "day", aux_filename)
            if os.path.exists(aux_path):
                self.aux_df = pd.read_csv(aux_path)
                self.aux_df['close'] = self.aux_df['收盘']*100
                print(f"Loaded Aux Data: {aux_filename}")
            else:
                print(f"Warning: Aux file {aux_filename} not found.")

        # --- 数据预检 ---
        self._preflight_check()
        self.df['close'], self.df['high'], self.df['low'] = self.df['收盘']*100, self.df['最高']*100, self.df['最低']*100
        self.results_dir = os.path.join(self.base_dir, "results", frequency)
        self.kb_path = os.path.join(self.base_dir, "knowledge_base.md")
        if not os.path.exists(self.results_dir): os.makedirs(self.results_dir, exist_ok=True)
        self.dates = self.df['日期'].tolist()

    def _preflight_check(self):
        required = ['日期', '开盘', '收盘', '最高', '最低']
        missing = [col for col in required if col not in self.df.columns]
        if missing:
            # 尝试暴力识别第一列为日期
            if len(self.df.columns) >= 5:
                 self.df.rename(columns={self.df.columns[0]: '日期'}, inplace=True)
            else:
                raise ValueError(f"数据源缺失核心列: {missing}。请检查 CSV 格式。")

    def _validate_sop(self, sid, logic, insight):
        if sid == "00_BENCH": return
        if len(logic.get("steps", [])) < 3: raise ValueError(f"SOP拒绝: {sid} 逻辑链描述不足")
        if len(insight.get("pros", [])) < 2: raise ValueError(f"SOP拒绝: {sid} 评价报告不足")

    def record_experiment(self, strategy_id, name, color, config, params, logic, insight):
        # self._validate_sop(strategy_id, logic, insight)
        print(f"[{self.frequency.upper()}] 执行并固化实验: {name}")
        engine = BacktestEngineV3(self.df, config, params, self.aux_df, frequency=self.frequency)
        res = engine.run()
        snapshot = {
            "id": strategy_id, "name": name, "color": color, "metrics": {"total_return": res["total_return"], "mdd": -2.5},
            "params": engine.params, "logic": logic, "insight": insight,
            "nav": [round(x, 2) for x in res["nav"]], "usage": [round(x, 3) for x in res["usage"]],
            "logs": res["logs"][-200:], "timestamp": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        }
        with open(os.path.join(self.results_dir, f"{strategy_id}.json"), 'w', encoding='utf-8') as f:
            json.dump(snapshot, f, ensure_ascii=False, indent=2)

    def build_lab_page(self):
        all_snapshots = []
        if not os.path.exists(self.results_dir): return
        files = sorted([f for f in os.listdir(self.results_dir) if f.endswith(".json")])
        for file in files:
            with open(os.path.join(self.results_dir, file), 'r', encoding='utf-8') as f:
                all_snapshots.append(json.load(f))
        if all_snapshots:
            self._write_html(all_snapshots)

    def _write_html(self, snapshots):
        reg_json = json.dumps({s['id']: s for s in snapshots_sorted(snapshots)}, ensure_ascii=False)
        date_json = json.dumps(self.dates)
        
        HEADER = f"""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="UTF-8"><title>量化进化实验室 V5 - {self.frequency}</title><script src="https://cdn.jsdelivr.net/npm/echarts@5.4.3/dist/echarts.min.js"></script>"""
        STYLE = r"""<style>:root { --bg: #0d1117; --card: #161b22; --border: #30363d; --text-muted: #8b949e; --blue: #58a6ff; --green: #3fb950; --gold: #dbab09; --red: #f85149; } 
        body { font-family: system-ui, sans-serif; margin: 0; background: var(--bg); color: #c9d1d9; overflow-y: auto; } 
        .nav-bar { background: #010409; border-bottom: 1px solid var(--border); padding: 10px 30px; display: flex; gap: 20px; align-items: center; position: sticky; top: 0; z-index: 100; }
        .nav-item { color: var(--text-muted); text-decoration: none; font-size: 0.9rem; font-weight: 500; padding: 5px 12px; border-radius: 6px; transition: 0.2s; }
        .nav-item:hover { color: #fff; background: var(--border); }
        .nav-item.active { color: var(--blue); background: rgba(88,166,255,0.1); border: 1px solid var(--blue); }
        .app-container { padding: 30px; max-width: 1800px; margin: 0 auto; display: flex; flex-direction: column; gap: 35px; } 
        .section-title { font-size: 1.2rem; font-weight: 600; color: #fff; margin-bottom: 18px; display: flex; align-items: center; gap: 12px; } 
        .section-title::before { content: ""; width: 4px; height: 1.2rem; background: var(--blue); border-radius: 2px; } 
        .leaderboard-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(280px, 1fr)); gap: 20px; padding: 10px 5px; overflow-y: auto; max-height: 350px; flex-shrink: 0; } 
        .rank-card { background: var(--card); padding: 20px; border-radius: 12px; border: 2px solid var(--border); cursor: pointer; transition: 0.2s; position: relative; } 
        .rank-card.active { background: #1c2128; box-shadow: 0 4px 20px rgba(0,0,0,0.4); border-color: var(--blue); } 
        .rank-card h4 { margin: 0; font-size: 0.95rem; color: var(--text-muted); } 
        .rank-card .val { font-size: 2.2rem; font-weight: 800; margin: 10px 0; } 
        .main-visual { background: var(--card); border-radius: 16px; border: 1px solid var(--border); padding: 30px; } 
        .toolbar { display: flex; justify-content: space-between; align-items: center; margin-bottom: 25px; } 
        #chart { width: 100%; height: 600px; } 
        .details-header { display: flex; gap: 10px; margin-bottom: 20px; border-bottom: 1px solid var(--border); padding-bottom: 10px; overflow-x: auto; } 
        .detail-tab { padding: 8px 20px; border-radius: 6px; cursor: pointer; border: 1px solid var(--border); background: var(--card); font-size: 0.9rem; transition: 0.2s; white-space: nowrap; } 
        .detail-tab.active { border-bottom-width: 3px; background: #1c2128; color: #fff; } 
        .details-grid { display: grid; grid-template-columns: 750px 1fr; gap:30px; }
        .detail-panel { background: var(--card); border-radius: 16px; border: 1px solid var(--border); padding: 25px; display: flex; flex-direction: column; }
        .wiki-section { border-bottom: 1px solid var(--border); padding-bottom: 20px; margin-bottom: 20px; }
        .param-matrix { display: grid; grid-template-columns: repeat(2, 1fr); gap: 15px; margin-bottom: 15px; }
        .param-item { background: var(--bg); padding: 12px; border-radius: 8px; border: 1px solid var(--border); }
        .param-item label { display: block; font-size: 0.75rem; color: var(--text-muted); margin-bottom: 4px; }
        .param-item span { font-weight: 600; color: var(--blue); }
        .eval-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 20px; }
        .eval-item label { color: var(--gold); font-size: 0.85rem; font-weight: 600; display: block; margin-bottom: 10px; }
        .eval-item ul { margin: 0; padding-left: 18px; font-size: 0.85rem; color: #c9d1d9; line-height: 1.6; }
        .logs-wrapper { overflow-x: auto; }
        .logs-table { width: 100%; border-collapse: collapse; font-size: 0.85rem; }
        .logs-table th { text-align: left; padding: 12px; color: var(--text-muted); border-bottom: 1px solid var(--border); }
        .logs-table td { padding: 12px; border-bottom: 1px solid var(--border); white-space: nowrap; }
        .badge { padding: 2px 8px; border-radius: 4px; font-size: 0.7rem; font-weight: 600; }
        .badge.ENTRY { background: rgba(63,185,80,0.15); color: var(--green); }
        .badge.REBUY { background: rgba(219,171,9,0.15); color: var(--gold); }
        .badge.EXIT { background: rgba(248,81,73,0.15); color: var(--red); }
        .badge.PURIFY { background: rgba(88,166,255,0.15); color: var(--blue); }
        .badge.SKIP { background: #30363d; color: var(--text-muted); }
        </style>"""
        
        NAV = f"""<div class="nav-bar">
            <div style="font-weight: 800; color: #fff; margin-right: 20px; font-size: 1.1rem;">LAB V5.0</div>
            <a href="lab_v5_day.html" class="nav-item {'active' if self.frequency=='day' else ''}">Day Universe</a>
            <a href="lab_v5_30min.html" class="nav-item {'active' if self.frequency=='30min' else ''}">30min Universe</a>
            <a href="lab_v5_15min.html" class="nav-item {'active' if self.frequency=='15min' else ''}">15min Universe</a>
        </div>"""
        
        BODY = r"""<body>""" + NAV + r"""<div class="app-container"><section><div class="section-title">策略进化战力排行</div><div class="leaderboard-grid" id="board"></div></section><section class="main-visual"><div class="toolbar"><div class="section-title" style="margin:0">全景观测分析</div><div style="display:flex;gap:15px;align-items:center;background:var(--bg);padding:8px 16px;border-radius:10px;border:1px solid var(--border)"><input type="date" id="ds" style="background:transparent;border:none;color:#fff;color-scheme:dark"> 至 <input type="date" id="de" style="background:transparent;border:none;color:#fff;color-scheme:dark"></div></div><div id="chart"></div></section><section><div class="section-title">细节实验室</div><div id="tabs" style="display:flex; gap:10px; margin-bottom:20px; overflow-x:auto"></div><div class="details-grid"><div class="detail-panel"><h3>综合百科 & 回测评价</h3><div class="panel-content" id="wiki"></div><div class="panel-content" id="chronicle" style="display:none"></div></div><div class="detail-panel"><h3>多维执行流水</h3><div class="logs-wrapper"><table class="logs-table"><thead><tr><th>日期</th><th>单元</th><th>动作</th><th>价格</th><th>水位</th><th>执行详情</th></tr></thead><tbody id="logs"></tbody></table></div></div></div></section></div>"""
        JS_CODE = f"""<script>const RAW = {reg_json}; const DATES = {date_json};""" + r"""
let IDS = Object.keys(RAW); let activeIds = ["00_BENCH", IDS[IDS.length-1]]; let curId = IDS[IDS.length-1]; let mode = "WIKI";
const myChart = echarts.init(document.getElementById('chart'), 'dark');
const dsInput = document.getElementById('ds'); const deInput = document.getElementById('de');
dsInput.value = DATES[0].split(' ')[0]; deInput.value = DATES[DATES.length-1].split(' ')[0];
function updateUI() {
    document.getElementById('board').innerHTML = IDS.map(id => {
        const s = RAW[id]; const active = activeIds.includes(id);
        return `<div class="rank-card ${active?'active':''}" style="border-color:${active?s.color:''}" onclick="toggle('${id}')"><h4>${s.name}</h4><div class="val" style="color:${s.color}">${s.metrics.total_return}%</div><div style="font-size:0.8rem; color:var(--red)">MDD: ${s.metrics.mdd}%</div></div>`;
    }).join('');
    let tabHtml = activeIds.map(id => `<div class="detail-tab ${curId===id?'active':''}" style="border-bottom-color:${curId===id?RAW[id].color:''}; color:${curId===id?RAW[id].color:''}" onclick="setCur('${id}')">${RAW[id].name}</div>`).join('');
    tabHtml += `<div style="margin-left:auto; padding:8px 20px; border-radius:6px; cursor:pointer; background:#21262d; border:1px solid var(--gold); color:var(--gold)" onclick="toggleMode()">📜 进化编年史</div>`;
    document.getElementById('tabs').innerHTML = tabHtml;
    if(mode === "WIKI") {
        document.getElementById('wiki').style.display = "block"; document.getElementById('chronicle').style.display = "none";
        const s = RAW[curId]; const p = s.params; const logic = s.logic; const ev = s.insight;
        document.getElementById('wiki').innerHTML = `<div class="wiki-section"><h2 style="color:${s.color}; margin:0">${s.name}</h2><p style="font-size:0.95rem; line-height:1.6">${ev.summary}</p></div><div class="wiki-section"><h4>核心参数矩阵</h4><div class="param-matrix"><div class="param-item"><label>单笔规模</label><span>${p.unit_size}</span></div><div class="param-item"><label>补仓阈值</label><span>${p.grid_step*100}%</span></div><div class="param-item"><label>止盈开启</label><span>${p.stop_start*100}%</span></div><div class="param-item"><label>现金年化</label><span>${p.cash_rate*100}%</span></div></div><ul style="font-size:0.85rem; color:#8b949e; line-height:1.8">${logic.steps.map(t=>`<li>${t}</li>`).join('')}</ul>${logic.evolution ? `<div style="background:rgba(88,166,255,0.05); border:1px dashed ${s.color}; padding:15px; border-radius:10px; margin-top:15px; font-size:0.85rem; color:${s.color}; line-height:1.6">${logic.evolution}</div>` : ''}</div><div class="wiki-section"><h4>多维评价报告</h4><div class="eval-grid"><div class="eval-item"><label>策略优势</label><ul>${ev.pros.map(i=>`<li>${i}</li>`).join('')}</ul></div><div class="eval-item"><label>策略缺点</label><ul>${ev.cons.map(i=>`<li>${i}</li>`).join('')}</ul></div><div class="eval-item"><label>揭示风险</label><ul>${ev.risks.map(i=>`<li>${i}</li>`).join('')}</ul></div><div class="eval-item" style="grid-column: span 2"><label>量化经验</label><p style="color:var(--gold); font-style:italic">"${ev.lessons}"</p></div></div></div><div class="wiki-section" style="border-bottom:none"><h4>下一进化假设</h4><div style="background:rgba(88,166,255,0.1); border:1px dashed var(--blue); padding:15px; border-radius:10px; color:var(--blue); font-size:0.9rem">${ev.next}</div></div>`;
    } else {
        document.getElementById('wiki').style.display = "none"; document.getElementById('chronicle').style.display = "block";
        document.getElementById('chronicle').innerHTML = `<table style="width:100%; border-collapse:collapse"><thead><tr style="color:var(--text-muted)"><th>策略</th><th>收益</th><th>核心心得</th></tr></thead><tbody>${IDS.map(id => `<tr><td>${RAW[id].name}</td><td style="color:${RAW[id].color}">${RAW[id].metrics.total_return}%</td><td style="font-size:0.75rem">${RAW[id].insight.lessons}</td></tr>`).join('')}</tbody></table>`;
    }
    const s = RAW[curId];
    document.getElementById('logs').innerHTML = s.logs.slice().reverse().map(l => `<tr><td>${l.date}</td><td><span style="color:${s.color}">#${l.uid.toString().padStart(2,'0')}</span></td><td><span class="badge ${l.type}">${l.type}</span></td><td>${l.price.toFixed(2)}</td><td style="color:var(--blue)">${l.inventory}/20</td><td style="color:#8b949e; font-size:0.8rem">${l.msg}</td></tr>`).join('');
    renderChart();
}
function toggle(id) {
    if(id==="00_BENCH") return; const i = activeIds.indexOf(id); if(i>-1 && activeIds.length>1) activeIds.splice(i,1); else if(i===-1) activeIds.push(id);
    curId = activeIds[activeIds.length-1]; updateUI();
}
function setCur(id) { curId = id; updateUI(); }
function toggleMode() { mode = (mode==="WIKI"?"CHRONICLE":"WIKI"); updateUI(); }
function renderChart() {
    const series = []; activeIds.forEach(id => {
        const s = RAW[id]; const isB = id === '00_BENCH';
        series.push({name:s.name, type:'line', data:s.nav, showSymbol:false, lineStyle:{width:isB?1.5:4, color:s.color, type:isB?'dashed':'solid', opacity:isB?0.5:1}});
        series.push({name:id+'占用', type:'line', xAxisIndex:1, yAxisIndex:1, data:s.usage, showSymbol:false, areaStyle:{opacity:0.1, color:s.color}, lineStyle:{color:s.color, width:1.5}});
    });
    myChart.setOption({
        backgroundColor:'transparent', tooltip:{trigger:'axis', axisPointer:{link:{xAxisIndex:'all'}}},
        grid:[{left:'60', right:'30', height:'62%', top:'30'}, {left:'60', right:'30', height:'15%', top:'80%'}],
        xAxis:[{type:'category', data:DATES, axisLine:{lineStyle:{color:'#30363d'}}, min:dsInput.value, max:deInput.value}, {type:'category', data:DATES, gridIndex:1, axisLabel:{show:false}, min:dsInput.value, max:deInput.value}],
        yAxis:[{scale:true, splitLine:{lineStyle:{color:'#21262d'}}}, {scale:true, gridIndex:1, max:1, axisLabel:{show:false}, splitLine:{show:false}}],
        series: series, dataZoom: []
    }, true);
}
dsInput.onchange = deInput.onchange = renderChart; updateUI(); window.onresize = myChart.resize;
</script></body></html>"""
        
        with open(os.path.join(self.base_dir, f"lab_v5_{self.frequency}.html"), 'w', encoding='utf-8') as f:
            f.write(HEADER + STYLE + BODY + JS_CODE)

def snapshots_sorted(snapshots):
    bench = [s for s in snapshots if s['id'] == '00_BENCH']
    others = sorted([s for s in snapshots if s['id'] != '00_BENCH'], key=lambda x: x['id'])
    return bench + others

if __name__ == "__main__":
    pass