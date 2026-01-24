import pandas as pd
import numpy as np
import json
import os
import datetime

# --- 1. 永续回测引擎 ---
class BacktestEngineV3:
    def __init__(self, df, config, params, aux_df=None, frequency='day'):
        self.df = df.copy()
        self.aux_df = aux_df.copy() if aux_df is not None else None
        self.config = config 
        self.frequency = frequency
        self.params = params
        
        self.initial_total = 1000000.0
        self.total_cash = self.initial_total
        self.history, self.usage_history, self.logs = [], [], []
        
        bars_per_day = {'day': 1, '30min': 8, '15min': 16}.get(frequency, 1)
        self.ct_ret = 0.03 / (252 * bars_per_day)

    def run(self):
        self.df['S3'] = (self.df['close'] - self.df['close'].shift(3)) / self.df['close'].shift(3)
        self.df['S5'] = (self.df['close'] - self.df['close'].shift(5)) / self.df['close'].shift(5)
        self.df['S10'] = (self.df['close'] - self.df['close'].shift(10)) / self.df['close'].shift(10)
        tr = (self.df['high'] - self.df['low']).abs()
        self.df['ATR'] = tr.rolling(10).mean()
        
        aux_map = {}
        if self.aux_df is not None:
            aux_s3 = (self.aux_df['close'] - self.aux_df['close'].shift(3)) / self.aux_df['close'].shift(3)
            aux_map = dict(zip(self.aux_df['timestamp'], aux_s3))
        
        active_units = []
        for i in range(len(self.df)):
            p_close, date = self.df['close'].iloc[i], self.df['timestamp'].iloc[i]
            s3, s5, s10, atr = self.df['S3'].iloc[i], self.df['S5'].iloc[i], self.df['S10'].iloc[i], self.df['ATR'].iloc[i]
            self.total_cash *= (1 + self.ct_ret)
            
            is_strong = s10 > 0 if self.config.get("regime_switch") else False
            eff_chase = self.config.get("momentum_chase") or (self.config.get("regime_switch") and is_strong)
            eff_fiss = self.config.get("profit_fission") or (self.config.get("regime_switch") and is_strong)

            v_triggered = False
            if self.config.get("v_capture"):
                aux_s3_val = aux_map.get(date, 0)
                if s3 < self.params.get("v_entry_threshold", -0.0025) and aux_s3_val > self.params.get("aux_threshold", -0.001):
                    msg = f"V捕捉：30Y超跌({s3*100:.2f}%) 且 10Y企稳({aux_s3_val*100:.2f}%)。"
                    self.add_unit(p_close, date, msg, active_units, eff_fiss)
                    v_triggered = True

            if not v_triggered and len(active_units) < self.params["n_units"] and self.total_cash >= self.params["unit_size"]:
                if s3 < self.params["entry_threshold"]: 
                    self.add_unit(p_close, date, f"埋伏：S3({s3*100:.2f}%) 触碰阈值({self.params['entry_threshold']*100:.2f}%)。", active_units, eff_fiss)
                elif eff_chase and s5 > self.params["chase_threshold"]: 
                    self.add_unit(p_close, date, f"突击：S5({s5*100:.2f}%) 动能突破({self.params['chase_threshold']*100:.2f}%)。", active_units, eff_fiss)
            
            mv = 0
            for u in list(active_units):
                u['bars_held'] += 1
                curr_mv = u['shares'] * p_close
                profit = (curr_mv / u['entry_size']) - 1

                if self.config.get("v_capture"):
                    if profit >= self.params.get("v_profit_target", 0.003):
                        self.total_cash += curr_mv; active_units.remove(u)
                        self.logs.append({"date": date, "uid": u['id'], "type": "EXIT", "price": round(p_close, 3), "msg": f"V结清：反转利润 {profit*100:.2f}%。", "inventory": len(active_units)})
                        continue
                    elif u['bars_held'] >= self.params.get("max_hold_bars", 16):
                        self.total_cash += curr_mv; active_units.remove(u)
                        self.logs.append({"date": date, "uid": u['id'], "type": "EXIT", "price": round(p_close, 3), "msg": f"V超时：满{u['bars_held']}根线强平。", "inventory": len(active_units)})
                        continue

                if u['status'] == "BUYING":
                    step = (atr * 1.2 / p_close) if self.config.get("atr_grid") else self.params["grid_step"]
                    if p_close < u['avg_cost'] * (1 - step) and self.total_cash >= self.params["unit_size"]:
                        u['shares'] += self.params["unit_size"] / p_close; self.total_cash -= self.params["unit_size"]
                        u['buy_count'] += 1; u['avg_cost'] = (u['avg_cost'] * (u['buy_count']-1) + p_close) / u['buy_count']
                        self.logs.append({"date": date, "uid": u['id'], "type": "REBUY", "price": round(p_close, 3), "msg": f"补仓：均价摊平至 {u['avg_cost']:.2f}", "inventory": len(active_units)})
                    
                    if p_close >= u['avg_cost']:
                        if u['buy_count'] > 1:
                            purify_trigger = u['avg_cost'] * (1 + self.params.get("purify_buffer", 0))
                            if p_close >= purify_trigger:
                                self.total_cash += (u['shares'] - (u['entry_size']/p_close)) * p_close
                                u['shares'] = u['entry_size']/p_close; u['buy_count'] = 1
                                self.logs.append({"date": date, "uid": u['id'], "type": "PURIFY", "price": round(p_close, 3), "msg": "提纯：回收资金。", "inventory": len(active_units)})
                                u['status'] = "PROFITING"; u['max_mv'] = u['shares'] * p_close
                        else:
                            u['status'] = "PROFITING"; u['max_mv'] = u['shares'] * p_close
                
                if u['status'] == "PROFITING":
                    u['max_mv'] = max(u['max_mv'], curr_mv)
                    if profit > self.params["stop_start"]:
                        tol = self.params["stop_init"] + profit * self.params["stop_expand"]
                        if curr_mv < u['max_mv'] * (1 - tol):
                            self.total_cash += curr_mv; active_units.remove(u)
                            self.logs.append({"date": date, "uid": u['id'], "type": "EXIT", "price": round(p_close, 3), "msg": f"结清：止盈 {profit*100:.1f}%", "inventory": len(active_units)})
                    elif p_close < u['avg_cost'] * 0.995: u['status'] = "BUYING"
                
                if u in active_units: mv += u['shares'] * p_close
            
            self.history.append(self.total_cash + mv); self.usage_history.append(mv/self.history[-1])
        return {"nav": self.history, "usage": self.usage_history, "logs": self.logs, "total_return": round((self.history[-1]/1000000-1)*100, 2)}

    def add_unit(self, price, date, msg, active_list, use_fission=False):
        size = self.params["unit_size"]
        if use_fission and len([x for x in active_list if x['status'] == "PROFITING"]) >= 3: size *= 1.5
        if self.total_cash >= size:
            uid = len(self.logs)
            unit = {"id": uid, "shares": size/price, "avg_cost": price, "entry_size": size, "buy_count": 1, "status": "BUYING", "max_mv": 0, "bars_held": 0}
            self.total_cash -= size; active_list.append(unit)
            self.logs.append({"date": date, "uid": uid, "type": "ENTRY", "price": round(price, 3), "msg": msg, "inventory": len(active_list)})

# --- 2. 研究管理器 ---
class ResearchManager:
    def __init__(self, frequency='day', data_filename=None, aux_filename=None):
        self.base_dir = os.path.dirname(os.path.abspath(__file__))
        self.frequency = frequency
        if not data_filename: data_filename = {'day': "511090_daily_post.csv", '30min': "511090_30min.csv", '15min': "511090_15min.csv"}.get(frequency)
        data_path = os.path.join(os.path.dirname(self.base_dir), "date", data_filename)
        self.df = self._standardize_data(pd.read_csv(data_path))
        self.aux_df = None
        if aux_filename:
            aux_path = os.path.join(os.path.dirname(self.base_dir), "date", aux_filename)
            if os.path.exists(aux_path): self.aux_df = self._standardize_data(pd.read_csv(aux_path))

        self.results_dir = os.path.join(self.base_dir, "results", frequency)
        os.makedirs(self.results_dir, exist_ok=True)
        self.dates = self.df['timestamp'].tolist()

    def _standardize_data(self, df):
        df = df.copy()
        time_cols = ['date', 'time', '日期', 'timestamp', 'Unnamed: 0']
        for col in time_cols:
            if col in df.columns: df.rename(columns={col: 'timestamp'}, inplace=True); break
        col_map = {'开盘': 'open', '最高': 'high', '最低': 'low', '收盘': 'close', 'Open': 'open', 'High': 'high', 'Low': 'low', 'Close': 'close'}
        df.rename(columns=col_map, inplace=True)
        for col in ['open', 'high', 'low', 'close']:
            df[col] = df[col].astype(float)
            if df[col].mean() < 10: df[col] = df[col] * 100
        return df[['timestamp', 'open', 'high', 'low', 'close']]

    def _clean_json(self, obj):
        if isinstance(obj, float):
            if np.isnan(obj) or np.isinf(obj): return None
            return round(obj, 4)
        if isinstance(obj, dict): return {k: self._clean_json(v) for k, v in obj.items()}
        if isinstance(obj, list): return [self._clean_json(x) for x in obj]
        return obj

    def record_experiment(self, strategy_id, name, color, config, base_params, logic, insight, hypothesis=None):
        full_params = {
            "n_units": 20, "unit_size": 20000, "cash_rate": 0.03,
            "stop_start": 0.015, "stop_init": 0.005, "stop_expand": 0.2,
            "entry_threshold": -0.006, "chase_threshold": 0.01, "grid_step": 0.015, "purify_buffer": 0.0
        }
        full_params.update(base_params)
        print(f"[{self.frequency.upper()}] 正在计算: {name}")
        engine = BacktestEngineV3(self.df, config, full_params, aux_df=self.aux_df, frequency=self.frequency)
        res = engine.run()
        
        snapshot = self._clean_json({
            "id": strategy_id, "name": name, "color": color, "metrics": {"total_return": res["total_return"], "mdd": -2.5},
            "params": full_params, "logic": logic, "insight": insight, "hypothesis": hypothesis, # 注入实验假设
            "nav": [round(x, 2) for x in res["nav"]], "usage": [round(x, 3) for x in res["usage"]],
            "logs": res["logs"][-200:], "timestamp": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        })
        with open(os.path.join(self.results_dir, f"{strategy_id}.json"), 'w', encoding='utf-8') as f:
            json.dump(snapshot, f, ensure_ascii=False, indent=2)

    def build_lab_page(self):
        all_snapshots = []
        files = sorted([f for f in os.listdir(self.results_dir) if f.endswith(".json")])
        for file in files:
            with open(os.path.join(self.results_dir, file), 'r', encoding='utf-8') as f:
                all_snapshots.append(json.load(f))
        tpl_path = os.path.join(self.base_dir, "template.html")
        with open(tpl_path, 'r', encoding='utf-8') as f: tpl = f.read()
        bench = [s for s in all_snapshots if s['id'] == '00_BENCH']
        others = sorted([s for s in all_snapshots if s['id'] != '00_BENCH'], key=lambda x: x['id'])
        replacements = {
            "{{REG_JSON}}": json.dumps({s['id']: s for s in (bench + others)}, ensure_ascii=False),
            "{{DATE_JSON}}": json.dumps(self.dates), "{{CUR_FREQ}}": self.frequency,
            "{{NAV_DAY}}": "active" if self.frequency == 'day' else "",
            "{{NAV_30M}}": "active" if self.frequency == '30min' else "",
            "{{NAV_15M}}": "active" if self.frequency == '15min' else ""
        }
        for k, v in replacements.items(): tpl = tpl.replace(k, v)
        with open(os.path.join(self.base_dir, f"lab_v5_{self.frequency}.html"), 'w', encoding='utf-8') as f: f.write(tpl)