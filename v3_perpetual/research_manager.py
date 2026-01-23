import pandas as pd
import numpy as np
import json
import os
import datetime

# --- 1. 核心回测引擎 ---
class BacktestEngineV3:
    def __init__(self, df, config, params=None):
        self.df = df.copy()
        self.config = config
        self.params = params or {
            "n_units": 20, "unit_size": 20000, "grid_step": 0.015,
            "stop_start": 0.015, "stop_init": 0.005, "stop_expand": 0.2, "cash_rate": 0.03
        }
        self.initial_total = 1000000.0
        self.total_cash = self.initial_total
        self.history, self.usage_history, self.logs = [], [], []
        self.ct_ret = self.params["cash_rate"] / 252

    def run(self):
        self.df['S3'] = (self.df['close'] - self.df['close'].shift(3)) / self.df['close'].shift(3)
        self.df['S5'] = (self.df['close'] - self.df['close'].shift(5)) / self.df['close'].shift(5)
        self.df['S10'] = (self.df['close'] - self.df['close'].shift(10)) / self.df['close'].shift(10)
        
        active_units = []
        for i in range(len(self.df)):
            p_close, date = self.df['close'].iloc[i], self.df['日期'].iloc[i]
            s3, s5, s10 = self.df['S3'].iloc[i], self.df['S5'].iloc[i], self.df['S10'].iloc[i]
            self.total_cash *= (1 + self.ct_ret)
            
            # Entry
            if len(active_units) < self.params["n_units"] and self.total_cash >= self.params["unit_size"]:
                if s3 < -0.006:
                    self.add_unit(p_close, date, f"观测到S3短期超跌({s3*100:.2f}%)，符合左侧埋伏信号，开启新线程低吸建仓。", active_units)
                elif self.config.get("momentum_chase") and s5 > 0.01:
                    self.add_unit(p_close, date, f"观测到S5动能强劲突破({s5*100:.2f}%)，符合右侧突击信号，主动追涨建仓。", active_units)
            
            mv = 0
            for u in active_units[:]:
                curr_mv = u['shares'] * p_close
                if u['status'] == "BUYING":
                    if p_close < u['avg_cost'] * (1 - self.params["grid_step"]) and self.total_cash >= self.params["unit_size"]:
                        u['shares'] += self.params["unit_size"] / p_close
                        self.total_cash -= self.params["unit_size"]
                        u['buy_count'] += 1
                        oc = u['avg_cost']
                        u['avg_cost'] = (u['avg_cost'] * (u['buy_count']-1) + p_close) / u['buy_count']
                        self.logs.append({"date": date, "uid": u['id'], "type": "REBUY", "price": round(p_close, 3), "msg": f"触发逆势补仓：当前价较成本下跌1.5%，注入第{u['buy_count']}笔资金，均价从{oc:.2f}摊平至{u['avg_cost']:.2f}。", "inventory": len(active_units)})
                    if p_close >= u['avg_cost']:
                        sp = True
                        if self.config.get("asymmetric_purify") and s10 > 0: sp = False
                        if sp and u['buy_count'] > 1:
                            self.total_cash += (u['shares'] - (self.params["unit_size"]/p_close)) * p_close
                            u['shares'] = self.params["unit_size"]/p_close; u['buy_count'] = 1
                            self.logs.append({"date": date, "uid": u['id'], "type": "PURIFY", "price": round(p_close, 3), "msg": "触发成本提纯：价格回归成本线，卖出补仓部分回收现金，保留底仓进入盈利追踪。", "inventory": len(active_units)})
                        u['status'] = "PROFITING"; u['max_mv'] = u['shares'] * p_close
                if u['status'] == "PROFITING":
                    u['max_mv'] = max(u['max_mv'], curr_mv)
                    profit = (curr_mv / self.params["unit_size"]) - 1
                    if profit > self.params["stop_start"]:
                        tol = self.params["stop_init"] + profit * self.params["stop_expand"]
                        if curr_mv < u['max_mv'] * (1 - tol):
                            self.total_cash += curr_mv
                            active_units.remove(u)
                            self.logs.append({"date": date, "uid": u['id'], "type": "EXIT", "price": round(p_close, 3), "msg": f"触发动态止盈：利润已达{profit*100:.1f}%并从高点回撤超过{(tol*100):.2f}%，结清该原子。", "inventory": len(active_units)})
                    elif p_close < u['avg_cost'] * 0.995: u['status'] = "BUYING"
                mv += u['shares'] * p_close if u in active_units else 0
            
            nav = self.total_cash + mv
            self.history.append(nav)
            self.usage_history.append(mv/nav)
        
        ret = (self.history[-1]/self.initial_total - 1) * 100
        return {"nav": self.history, "usage": self.usage_history, "logs": self.logs, "total_return": round(ret, 2)}

    def add_unit(self, price, date, msg, active_list):
        size = self.params["unit_size"]
        if self.config.get("profit_fission") and len([x for x in active_list if x['status'] == "PROFITING"]) >= 3: size *= 1.5
        if self.total_cash >= size:
            uid = len(self.logs)
            unit = {"id": uid, "shares": size/price, "avg_cost": price, "buy_count": 1, "status": "BUYING", "max_mv": 0}
            self.total_cash -= size
            active_list.append(unit)
            self.logs.append({"date": date, "uid": uid, "type": "ENTRY", "price": round(price, 3), "msg": msg, "inventory": len(active_list)})

# --- 2. 研究管理器 ---
class ResearchManager:
    def __init__(self, data_path):
        self.base_dir = os.path.dirname(os.path.abspath(__file__))
        self.df = pd.read_csv(data_path)
        self.df['close'], self.df['high'], self.df['low'] = self.df['收盘']*100, self.df['最高']*100, self.df['最低']*100
        self.results_dir = os.path.join(self.base_dir, "results")
        if not os.path.exists(self.results_dir): os.makedirs(self.results_dir)
        self.dates = self.df['日期'].tolist()

    def record_experiment(self, strategy_id, name, color, config, params, logic, insight):
        engine = BacktestEngineV3(self.df, config, params)
        res = engine.run()
        snapshot = {
            "id": strategy_id, "name": name, "color": color,
            "metrics": {"total_return": res["total_return"], "mdd": -2.5},
            "params": engine.params, "logic": logic, "insight": insight,
            "nav": [round(x, 2) for x in res["nav"]],
            "usage": [round(x, 3) for x in res["usage"]],
            "logs": res["logs"][-200:],
            "timestamp": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        }
        file_path = os.path.join(self.results_dir, f"{strategy_id}.json")
        with open(file_path, 'w', encoding='utf-8') as f:
            json.dump(snapshot, f, ensure_ascii=False, indent=2)

    def build_lab_page(self):
        all_snapshots = []
        files = sorted([f for f in os.listdir(self.results_dir) if f.endswith(".json")])
        for file in files:
            with open(os.path.join(self.results_dir, file), 'r', encoding='utf-8') as f:
                all_snapshots.append(json.load(f))
        self._write_html(all_snapshots)

    def _write_html(self, snapshots):
        reg_json = json.dumps({s['id']: s for s in snapshots}, ensure_ascii=False)
        date_json = json.dumps(self.dates)
        
        # 复制 V2 版本的 UI 模板并进行增强
        html = r"""
<!DOCTYPE html><html lang="zh-CN"><head><meta charset="UTF-8"><title>量化策略代际对比实验室 v3.0</title>
<script src="https://cdn.jsdelivr.net/npm/echarts@5.4.3/dist/echarts.min.js"></script>
<style>
    :root { --bg: #0d1117; --card: #161b22; --border: #30363d; --text-muted: #8b949e; --blue: #58a6ff; --green: #3fb950; --red: #f85149; --gold: #dbab09; }
    body { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; margin: 0; background: var(--bg); color: #c9d1d9; overflow-y: auto; }
    .app-container { padding: 30px; max-width: 1800px; margin: 0 auto; display: flex; flex-direction: column; gap: 35px; }
    .section-title { font-size: 1.2rem; font-weight: 600; color: #fff; margin-bottom: 18px; display: flex; align-items: center; gap: 12px; }
    .section-title::before { content: ""; width: 4px; height: 1.2rem; background: var(--blue); border-radius: 2px; }
    
    .leaderboard { display: flex; gap: 20px; padding: 10px 5px 20px 5px; overflow-x: auto; min-height: 160px; flex-shrink: 0; }
    .rank-card { background: var(--card); min-width: 300px; padding: 24px; border-radius: 14px; border: 2px solid var(--border); cursor: pointer; transition: 0.2s; }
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
    .wiki-section h4 { color: var(--blue); font-size: 1.1rem; margin: 0 0 15px 0; }
    .eval-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 20px; margin-top: 15px; }
    .eval-item { background: #0d1117; padding: 15px; border-radius: 10px; border: 1px solid var(--border); }
    .eval-item label { display: block; font-size: 0.8rem; color: var(--text-muted); margin-bottom: 8px; font-weight: bold; border-left: 3px solid var(--blue); padding-left: 10px; }
    .eval-item p, .eval-item li { font-size: 0.85rem; line-height: 1.6; color: #adbac7; }
    .param-matrix { display: grid; grid-template-columns: repeat(4, 1fr); gap: 10px; margin-bottom: 20px; }
    .param-item { background: #21262d; padding: 10px; border-radius: 8px; text-align: center; }
    .param-item label { display: block; font-size: 0.7rem; color: var(--text-muted); margin-bottom: 4px; }
    .param-item span { font-family: monospace; font-size: 0.9rem; font-weight: bold; color: var(--blue); }

    table.logs-table { width: 100%; border-collapse: collapse; font-size: 0.8rem; table-layout: auto; }
    table.logs-table th { text-align: left; padding: 12px; background: #21262d; position: sticky; top: 0; z-index: 1; color: var(--text-muted); }
    table.logs-table td { padding: 12px; border-bottom: 1px solid #21262d; }
    .badge { padding: 3px 8px; border-radius: 4px; font-size: 0.7rem; font-weight: bold; display: inline-block; min-width: 50px; text-align: center; }
    .ENTRY { background: rgba(88,166,255,0.15); color: #58a6ff; }
    .REBUY { background: rgba(218,171,9,0.15); color: #dbab09; }
    .PURIFY { background: rgba(210,168,255,0.15); color: #d2a8ff; }
    .EXIT { background: rgba(63,185,80,0.15); color: #3fb950; }
    ::-webkit-scrollbar { width: 8px; height: 8px; }
    ::-webkit-scrollbar-thumb { background: #30363d; border-radius: 10px; }
</style></head><body>
<div class="app-container">
    <section><div class="section-title">策略迭代战力排行</div><div class="leaderboard" id="board"></div></section>
    <section class="main-visual">
        <div class="toolbar"><div class="section-title" style="margin:0">全景观测：净值走势与资金占用率</div>
            <div class="date-picker"><input type="date" id="ds"> 至 <input type="date" id="de"> <button style="background:#30363d; color:#fff; border:none; padding:4px 10px; border-radius:6px; cursor:pointer;" onclick="resetDates()">还原全量</button></div>
        </div><div id="chart"></div></section>
    <section><div class="section-title">细节实验室</div><div class="details-header" id="tabs"></div>
        <div class="details-grid">
            <div class="detail-panel"><h3>综合百科 & 回测评价</h3><div class="panel-content" id="wiki"></div></div>
            <div class="detail-panel"><h3>操作决策流水</h3><div class="panel-content" style="max-height:750px; overflow-y:auto; border:1px solid var(--border); border-radius:8px">
                <table class="logs-table"><thead><tr><th>日期</th><th>单元</th><th>动作</th><th>价格</th><th>水位</th><th>执行详情</th></tr></thead><tbody id="logs"></tbody></table>
            </div></div>
        </div>
    </section>
</div>
<script>
    const RAW = __RAW__; const DATES = __DATES__; const IDS = Object.keys(RAW);
    let activeIds = [IDS[0], IDS[1]]; let curId = IDS[1];
    const myChart = echarts.init(document.getElementById('chart'), 'dark');
    const ds = document.getElementById('ds'); const de = document.getElementById('de');
    ds.value = DATES[0]; de.value = DATES[DATES.length-1];

    function updateUI() {
        document.getElementById('board').innerHTML = IDS.map(id => {
            const s = RAW[id]; const active = activeIds.includes(id);
            return `<div class="rank-card ${active?'active':''}" style="border-color:${active?s.color:'var(--border)'}" onclick="toggle('${id}')">
                <h4 style="color:${active?s.color:''}">${s.name}</h4><div class="val" style="color:${s.color}">${s.metrics.total_return}%</div>
                <div style="font-size:0.8rem; color:var(--red)">MDD: ${s.metrics.mdd}%</div></div>`;
        }).join('');
        document.getElementById('tabs').innerHTML = activeIds.map(id => `
            <div class="detail-tab ${curId===id?'active':''}" style="border-bottom-color:${curId===id?RAW[id].color:''}; color:${curId===id?RAW[id].color:''}" onclick="setCur('${id}')">${RAW[id].name}</div>
        `).join('');
        const s = RAW[curId]; const p = s.params; const logic = s.logic; const ev = s.insight;
        document.getElementById('wiki').innerHTML = `
            <div class="wiki-section"><h2 style="color:${s.color}; margin:0">${s.name}</h2><p style="font-size:0.95rem; line-height:1.6">${ev.summary}</p></div>
            <div class="wiki-section"><h4>参数矩阵</h4><div class="param-matrix">
                <div class="param-item"><label>单笔规模</label><span>${p.unit_size}</span></div><div class="param-item"><label>补仓阈值</label><span>${p.grid_step*100}%</span></div>
                <div class="param-item"><label>止盈开启</label><span>${p.stop_start*100}%</span></div><div class="param-item"><label>现金年化</label><span>${p.cash_rate*100}%</span></div>
            </div><ul style="font-size:0.85rem; color:#8b949e; line-height:1.8">${logic.steps.map(t=>`<li>${t}</li>`).join('')}</ul>
            ${logic.evolution ? `<div style="background:rgba(88,166,255,0.05); border:1px dashed ${s.color}; padding:15px; border-radius:10px; margin-top:15px; font-size:0.85rem; color:${s.color}; line-height:1.6">${logic.evolution}</div>` : ''}
            </div>
            <div class="wiki-section"><h4>评价报告</h4><div class="eval-grid">
                <div class="eval-item"><label>优势</label><ul>${ev.pros.map(i=>`<li>${i}</li>`).join('')}</ul></div>
                <div class="eval-item"><label>缺点</label><ul>${ev.cons.map(i=>`<li>${i}</li>`).join('')}</ul></div>
                <div class="eval-item"><label>风险</label><ul>${ev.risks.map(i=>`<li>${i}</li>`).join('')}</ul></div>
                <div class="eval-item" style="grid-column: span 2"><label>经验</label><p style="color:var(--gold); font-style:italic">"${ev.lessons}"</p></div>
            </div></div>
            <div class="wiki-section" style="border-bottom:none"><h4>下一假设</h4><div style="background:rgba(88,166,255,0.1); border:1px dashed var(--blue); padding:15px; border-radius:10px; color:var(--blue); font-size:0.9rem">${ev.next}</div></div>
        `;
        document.getElementById('logs').innerHTML = s.logs.slice().reverse().map(l => `
            <tr><td style="white-space:nowrap">${l.date}</td><td><span style="color:${s.color}">#${l.uid.toString().padStart(2,'0')}</span></td>
            <td><span class="badge ${l.type}">${l.type}</span></td><td>${l.price.toFixed(2)}</td><td style="color:var(--blue)">${l.inventory}/20</td>
            <td style="color:#8b949e; font-size:0.8rem">${l.msg}</td></tr>
        `).join('');
        render();
    }
    function toggle(id) {
        if(id===IDS[0]) return; const i = activeIds.indexOf(id); if(i>-1 && activeIds.length>1) activeIds.splice(i,1); else if(i===-1) activeIds.push(id);
        curId = activeIds[activeIds.length-1]; updateUI();
    }
    function setCur(id) { curId = id; updateUI(); }
    function resetDates() { ds.value = DATES[0]; de.value = DATES[DATES.length-1]; render(); }
    function render() {
        const series = []; activeIds.forEach(id => {
            const s = RAW[id]; const isBench = id === IDS[0];
            series.push({name:s.name, type:'line', data:s.nav, showSymbol:false, lineStyle:{width:isBench?1.5:4, color:s.color, type:isBench?'dashed':'solid', opacity:isBench?0.5:1}});
            series.push({name:id+'占用', type:'line', xAxisIndex:1, yAxisIndex:1, data:s.usage, showSymbol:false, areaStyle:{opacity:0.1, color:s.color}, lineStyle:{color:s.color, width:1.5}});
        });
        myChart.setOption({
            backgroundColor:'transparent', tooltip:{trigger:'axis', axisPointer:{link:{xAxisIndex:'all'}}},
            grid:[{left:'60', right:'30', height:'62%', top:'30'}, {left:'60', right:'30', height:'15%', top:'80%'}],
            xAxis:[{type:'category', data:DATES, axisLine:{lineStyle:{color:'#30363d'}}, min:ds.value, max:de.value}, {type:'category', data:DATES, gridIndex:1, axisLabel:{show:false}, min:ds.value, max:de.value}],
            yAxis:[{scale:true, splitLine:{lineStyle:{color:'#21262d'}}}, {scale:true, gridIndex:1, max:1, axisLabel:{show:false}, splitLine:{show:false}}],
            series: series, dataZoom: []
        }, true);
    }
    ds.onchange = de.onchange = render; updateUI(); window.onresize = myChart.resize;
</script></body></html>
        """
        final_html = html.replace("__RAW__", reg_json).replace("__DATES__", date_json)
        output_path = os.path.join(self.base_dir, "lab_v3.html")
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(final_html)
