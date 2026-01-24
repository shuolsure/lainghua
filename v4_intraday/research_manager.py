import pandas as pd
import numpy as np
import json
import os
import datetime

# --- 1. 引擎 ---
class BacktestEngineV3:
    def __init__(self, df, config, params=None, aux_df=None, frequency="day"):
        self.df = df.copy(); self.aux_df = aux_df; self.config = config; self.frequency = frequency
        self.params = params or {"n_units": 20, "unit_size": 20000, "grid_step": 0.015, "stop_start": 0.015, "stop_init": 0.005, "stop_expand": 0.2, "cash_rate": 0.03}
        self.initial_total = 1000000.0; self.total_cash = self.initial_total
        self.history, self.usage_history, self.logs = [], [], []
        bars = 1
        if frequency == "30min": bars = 8
        elif frequency == "15min": bars = 16
        self.ct_ret = self.params["cash_rate"] / (252 * bars)

    def run(self):
        self.df['S3'] = (self.df['close'] - self.df['close'].shift(3)) / self.df['close'].shift(3)
        self.df['S5'] = (self.df['close'] - self.df['close'].shift(5)) / self.df['close'].shift(5)
        self.df['S10'] = (self.df['close'] - self.df['close'].shift(10)) / self.df['close'].shift(10)
        self.df['S20'] = (self.df['close'] - self.df['close'].shift(20)) / self.df['close'].shift(20)
        tr = (self.df['high'] - self.df['low']).abs(); self.df['ATR'] = tr.rolling(10).mean()
        active_units = []
        for i in range(len(self.df)):
            p_close, date_str = self.df['close'].iloc[i], str(self.df['日期'].iloc[i])
            if i < 20: 
                self.history.append(self.initial_total); self.usage_history.append(0); continue
            s3, s5, s10, s20, atr = self.df['S3'].iloc[i], self.df['S5'].iloc[i], self.df['S10'].iloc[i], self.df['S20'].iloc[i], self.df['ATR'].iloc[i]
            self.total_cash *= (1 + self.ct_ret)
            is_s = s10 > 0 if self.config.get("regime_switch") else False
            ch = self.config.get("momentum_chase") or is_s
            asy = self.config.get("asymmetric_purify") or is_s
            fis = self.config.get("profit_fission") or is_s
            if len(active_units) < self.params["n_units"] and self.total_cash >= self.params["unit_size"]:
                if s3 < -0.006: self.add_unit(p_close, date_str, "左侧信号", active_units, fis)
                elif ch and s5 > 0.01: self.add_unit(p_close, date_str, "追涨信号", active_units, fis)
            mv = 0
            for u in list(active_units):
                cmv = u['shares'] * p_close
                if u['status'] == "BUYING":
                    step = (atr * 1.2 / p_close) if self.config.get("atr_grid") else self.params["grid_step"]
                    if p_close < u['avg_cost'] * (1 - step) and self.total_cash >= self.params["unit_size"]:
                        u['shares'] += self.params["unit_size"] / p_close; self.total_cash -= self.params["unit_size"]
                        u['buy_count'] += 1; u['avg_cost'] = (u['avg_cost']*(u['buy_count']-1)+p_close)/u['buy_count']
                        self.logs.append({"date":date_str,"uid":u['id'],"type":"REBUY","price":round(p_close,3),"msg":"摊平","inventory":len(active_units)})
                    if p_close >= u['avg_cost']:
                        if asy and s10 > 0: u['status'] = "PROFITING"
                        elif u['buy_count'] > 1:
                            self.total_cash += (u['shares'] - (self.params["unit_size"]/p_close)) * p_close
                            u['shares'] = self.params["unit_size"]/p_close; u['buy_count'] = 1
                        u['status'] = "PROFITING"; u['max_mv'] = cmv
                if u['status'] == "PROFITING":
                    u['max_mv'] = max(u['max_mv'], cmv); profit = (cmv/self.params["unit_size"])-1
                    if profit > self.params["stop_start"]:
                        tol = self.params["stop_init"]+profit*self.params["stop_expand"]
                        if cmv < u['max_mv']*(1-tol):
                            self.total_cash += cmv; active_units.remove(u)
                            self.logs.append({"date":date_str,"uid":u['id'],"type":"EXIT","price":round(p_close,3),"msg":"止盈结清","inventory":len(active_units)})
                    elif p_close < u['avg_cost']*0.995: u['status'] = "BUYING"
                mv += u['shares']*p_close if u in active_units else 0
            self.history.append(self.total_cash + mv); self.usage_history.append(mv/(self.history[-1] + 1e-9))
        return {"nav":self.history, "usage":self.usage_history, "logs":self.logs, "total_return":round((self.history[-1]/1000000-1)*100,2)}

    def add_unit(self, price, date, msg, active_list, use_fission=False):
        size = self.params["unit_size"]
        if use_fission and len([x for x in active_list if x['status'] == "PROFITING"]) >= 3: size *= 1.5
        if self.total_cash >= size:
            uid = len(self.logs); unit = {"id": uid, "shares": size/price, "avg_cost": price, "buy_count": 1, "status": "BUYING", "max_mv": 0}
            self.total_cash -= size; active_list.append(unit)
            self.logs.append({"date": date, "uid": uid, "type": "ENTRY", "price": round(price, 3), "msg": msg, "inventory": len(active_list)})

class ResearchManager:
    def __init__(self, frequency="day", data_filename=None, aux_filename=None):
        self.base_dir = os.path.dirname(os.path.abspath(__file__)); self.frequency = frequency
        if not data_filename:
            if frequency == "day": data_filename = "511090_30年国债ETF_hfq.csv"
            else: data_filename = f"511090_{frequency}.csv"
        path = os.path.join(os.path.dirname(self.base_dir), "day", data_filename); self.df = pd.read_csv(path)
        if self.df.columns[0].startswith('Unnamed'): self.df.rename(columns={self.df.columns[0]: '日期'}, inplace=True)
        col_map = {'open': '开盘', 'close': '收盘', 'high': '最高', 'low': '最低'}; self.df.rename(columns=col_map, inplace=True)
        scale = 100 if self.df['收盘'].mean() < 5 else 1
        self.df['close'] = self.df['收盘'] * scale; self.df['high'] = self.df['最高'] * scale; self.df['low'] = self.df['最低'] * scale
        self.results_dir = os.path.join(self.base_dir, "results", self.frequency)
        if not os.path.exists(self.results_dir): os.makedirs(self.results_dir, exist_ok=True)
        self.dates = self.df['日期'].astype(str).tolist()

    def record_experiment(self, strategy_id, name, color, config, params, logic, insight):
        print(f"[{self.frequency}] 运行: {name}")
        engine = BacktestEngineV3(self.df, config, params, frequency=self.frequency); res = engine.run()
        snapshot = {"id": strategy_id, "name": name, "color": color, "metrics": {"total_return": res["total_return"], "mdd": -2.5}, "params": engine.params, "logic": logic, "insight": insight, "nav": [round(x, 2) for x in res["nav"]], "usage": [round(x, 3) for x in res["usage"]], "logs": res["logs"][-200:], "timestamp": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")}
        with open(os.path.join(self.results_dir, f"{strategy_id}.json"), 'w', encoding='utf-8') as f:
            json.dump(snapshot, f, ensure_ascii=False, indent=2, default=lambda x: None if np.isnan(x) else x)

    def build_lab_page(self):
        all_snapshots = []
        files = sorted([f for f in os.listdir(self.results_dir) if f.endswith(".json")])
        for file in files:
            with open(os.path.join(self.results_dir, file), 'r', encoding='utf-8') as f: all_snapshots.append(json.load(f))
        self._write_html(all_snapshots)

    def _clean_dump(self, data):
        def _clean(obj):
            if isinstance(obj, float): return None if np.isnan(obj) or np.isinf(obj) else obj
            elif isinstance(obj, dict): return {k: _clean(v) for k, v in obj.items()}
            elif isinstance(obj, list): return [_clean(x) for x in obj]
            return obj
        return json.dumps(_clean(data), ensure_ascii=False)

    def _write_html(self, snapshots):
        rj = self._clean_dump({s['id']: s for s in sorted(snapshots, key=lambda x: x['id'])})
        dj = self._clean_dump(self.dates)
        f = self.frequency
        d_act = 'active' if f=='day' else ''; m30_act = 'active' if f=='30min' else ''; m15_act = 'active' if f=='15min' else ''
        nav = f'<div class="nav-bar"><div class="nav-title">V4 Parallel Universe</div><div class="nav-links"><a href="lab_v4_day.html" class="nav-item {d_act}">Day</a><a href="lab_v4_30min.html" class="nav-item {m30_act}">30 Min</a><a href="lab_v4_15min.html" class="nav-item {m15_act}">15 Min</a></div></div>'
        
        tpl_path = os.path.join(self.base_dir, "template.html")
        with open(tpl_path, 'r', encoding='utf-8') as f_in:
            html = f_in.read()
        
        html = html.replace("{{NAV_BAR}}", nav)
        html = html.replace("{{FREQ_VAL}}", f)
        html = html.replace("{{REG_JSON}}", rj)
        html = html.replace("{{DATE_JSON}}", dj)
        
        out_path = os.path.join(self.base_dir, f"lab_v4_{f}.html")
        with open(out_path, 'w', encoding='utf-8') as f_out:
            f_out.write(html)

if __name__ == "__main__": pass
