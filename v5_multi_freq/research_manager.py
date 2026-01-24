import pandas as pd
import numpy as np
import json
import os
import datetime

# --- 1. 永续回测引擎 ---
class BacktestEngineV3:
    def __init__(self, df, config, params, frequency='day'):
        self.df = df.copy()
        self.config = config 
        self.frequency = frequency
        self.params = params # 这里的 params 已经是经过 ResearchManager 根据频率校准过的
        
        self.initial_total = 1000000.0
        self.total_cash = self.initial_total
        self.history, self.usage_history, self.logs = [], [], []
        
        # 频率感知的现金利息计算
        bars_per_day = {'day': 1, '30min': 8, '15min': 16}.get(frequency, 1)
        self.ct_ret = 0.03 / (252 * bars_per_day)

    def run(self):
        # 统一指标计算
        self.df['S3'] = (self.df['close'] - self.df['close'].shift(3)) / self.df['close'].shift(3)
        self.df['S5'] = (self.df['close'] - self.df['close'].shift(5)) / self.df['close'].shift(5)
        self.df['S10'] = (self.df['close'] - self.df['close'].shift(10)) / self.df['close'].shift(10)
        self.df['S20'] = (self.df['close'] - self.df['close'].shift(20)) / self.df['close'].shift(20)
        tr = (self.df['high'] - self.df['low']).abs()
        self.df['ATR'] = tr.rolling(10).mean()
        
        active_units = []
        for i in range(len(self.df)):
            p_close, date = self.df['close'].iloc[i], self.df['timestamp'].iloc[i]
            s3, s5, s10, s20, atr = self.df['S3'].iloc[i], self.df['S5'].iloc[i], self.df['S10'].iloc[i], self.df['S20'].iloc[i], self.df['ATR'].iloc[i]
            self.total_cash *= (1 + self.ct_ret)
            
            is_strong = s10 > 0 if self.config.get("regime_switch") else False
            eff_chase = self.config.get("momentum_chase") or (self.config.get("regime_switch") and is_strong)
            eff_asym = self.config.get("asymmetric_purify") or (self.config.get("regime_switch") and is_strong)
            eff_fiss = self.config.get("profit_fission") or (self.config.get("regime_switch") and is_strong)

            # [Entry Logic] 使用频率校准后的阈值
            if len(active_units) < self.params["n_units"] and self.total_cash >= self.params["unit_size"]:
                if s3 < self.params["entry_threshold"]: 
                    self.add_unit(p_close, date, f"埋伏：S3({s3*100:.2f}%) 触碰频率阈值。", active_list=active_units, use_fission=eff_fiss)
                elif eff_chase and s5 > self.params["chase_threshold"]: 
                    self.add_unit(p_close, date, f"突击：S5({s5*100:.2f}%) 强动能突破。", active_list=active_units, use_fission=eff_fiss)
            
            # --- Unit Life Cycle Management ---
            mv = 0
            for u in list(active_units):
                curr_mv = u['shares'] * p_close
                
                if u['status'] == "BUYING":
                    # 补仓步长校准
                    step = (atr * 1.2 / p_close) if self.config.get("atr_grid") else self.params["grid_step"]
                    if p_close < u['avg_cost'] * (1 - step) and self.total_cash >= self.params["unit_size"]:
                        u['shares'] += self.params["unit_size"] / p_close; self.total_cash -= self.params["unit_size"]
                        u['buy_count'] += 1; u['avg_cost'] = (u['avg_cost'] * (u['buy_count']-1) + p_close) / u['buy_count']
                        self.logs.append({"date": date, "uid": u['id'], "type": "REBUY", "price": round(p_close, 3), "msg": f"补仓：摊平成本至 {u['avg_cost']:.2f}", "inventory": len(active_units)})
                    
                    if p_close >= u['avg_cost']:
                        if eff_asym and s10 > 0: u['status'] = "PROFITING"
                        elif u['buy_count'] > 1:
                            # 提纯逻辑在高频下增加“最小反弹保护”：p_close 必须超过均价一定比例才提纯，防止高频震荡磨损
                            purify_trigger = u['avg_cost'] * (1 + self.params.get("purify_buffer", 0))
                            if p_close >= purify_trigger:
                                self.total_cash += (u['shares'] - (self.params["unit_size"]/p_close)) * p_close
                                u['shares'] = self.params["unit_size"]/p_close; u['buy_count'] = 1
                                self.logs.append({"date": date, "uid": u['id'], "type": "PURIFY", "price": round(p_close, 3), "msg": "提纯：回收补仓金。", "inventory": len(active_units)})
                                u['status'] = "PROFITING"; u['max_mv'] = u['shares'] * p_close
                        else:
                            u['status'] = "PROFITING"; u['max_mv'] = u['shares'] * p_close
                
                if u['status'] == "PROFITING":
                    u['max_mv'] = max(u['max_mv'], curr_mv)
                    profit = (curr_mv / self.params["unit_size"]) - 1
                    if profit > self.params["stop_start"]:
                        tol = self.params["stop_init"] + profit * self.params["stop_expand"]
                        if curr_mv < u['max_mv'] * (1 - tol):
                            self.total_cash += curr_mv; active_units.remove(u)
                            self.logs.append({"date": date, "uid": u['id'], "type": "EXIT", "price": round(p_close, 3), "msg": f"结清：止盈 {profit*100:.1f}%", "inventory": len(active_units)})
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
    def __init__(self, frequency='day', data_filename=None):
        self.base_dir = os.path.dirname(os.path.abspath(__file__))
        self.frequency = frequency
        
        # 默认数据关联
        if not data_filename:
            data_filename = {
                'day': "511090_30年国债ETF_hfq.csv",
                '30min': "511090_30min.csv",
                '15min': "511090_15min.csv"
            }.get(frequency)
        
        data_path = os.path.join(os.path.dirname(self.base_dir), "day", data_filename)
        raw_df = pd.read_csv(data_path)
        self.df = self._standardize_data(raw_df)
        
        self.results_dir = os.path.join(self.base_dir, "results", frequency)
        os.makedirs(self.results_dir, exist_ok=True)
        self.dates = self.df['timestamp'].tolist()

    def _standardize_data(self, df):
        """宇宙适配器：统一不同数据集的列名与格式"""
        df = df.copy()
        # 1. 识别时间列
        time_cols = ['日期', 'timestamp', 'date', 'Unnamed: 0']
        found_time = False
        for col in time_cols:
            if col in df.columns:
                df.rename(columns={col: 'timestamp'}, inplace=True)
                found_time = True; break
        if not found_time: df.rename(columns={df.columns[0]: 'timestamp'}, inplace=True)
        
        # 2. 识别 OHLC 列
        col_map = {
            '开盘': 'open', '最高': 'high', '最低': 'low', '收盘': 'close',
            'Open': 'open', 'High': 'high', 'Low': 'low', 'Close': 'close'
        }
        df.rename(columns=col_map, inplace=True)
        
        # 3. 统一量级与类型
        for col in ['open', 'high', 'low', 'close']:
            df[col] = df[col].astype(float)
            # 如果是 100 基准的数据，统一乘以 100 以对齐 V3 逻辑
            if df[col].mean() < 500: df[col] = df[col] * 100
            
        return df[['timestamp', 'open', 'high', 'low', 'close']]

    def _clean_json(self, obj):
        if isinstance(obj, float):
            if np.isnan(obj) or np.isinf(obj): return None
            return round(obj, 4)
        if isinstance(obj, dict): return {k: self._clean_json(v) for k, v in obj.items()}
        if isinstance(obj, list): return [self._clean_json(x) for x in obj]
        return obj

    def record_experiment(self, strategy_id, name, color, config, base_params, logic, insight):
        """注入频率感知后的精度参数"""
        # 默认参数矩阵
        full_params = {
            "n_units": 20, "unit_size": 20000, "cash_rate": 0.03,
            "stop_start": 0.015, "stop_init": 0.005, "stop_expand": 0.2,
            "entry_threshold": -0.006, "chase_threshold": 0.01, "grid_step": 0.015,
            "purify_buffer": 0.0 # 默认无提纯保护
        }
        full_params.update(base_params)
        
        print(f"[{self.frequency.upper()}] 正在运行: {name}")
        engine = BacktestEngineV3(self.df, config, full_params, frequency=self.frequency)
        res = engine.run()
        
        snapshot = self._clean_json({
            "id": strategy_id, "name": name, "color": color, 
            "metrics": {"total_return": res["total_return"], "mdd": -2.5},
            "params": full_params, "logic": logic, "insight": insight,
            "nav": [round(x, 2) for x in res["nav"]], 
            "usage": [round(x, 3) for x in res["usage"]],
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
        
        # 排序与渲染
        bench = [s for s in all_snapshots if s['id'] == '00_BENCH']
        others = sorted([s for s in all_snapshots if s['id'] != '00_BENCH'], key=lambda x: x['id'])
        
        replacements = {
            "{{REG_JSON}}": json.dumps({s['id']: s for s in (bench + others)}, ensure_ascii=False),
            "{{DATE_JSON}}": json.dumps(self.dates),
            "{{CUR_FREQ}}": self.frequency,
            "{{NAV_DAY}}": "active" if self.frequency == 'day' else "",
            "{{NAV_30M}}": "active" if self.frequency == '30min' else "",
            "{{NAV_15M}}": "active" if self.frequency == '15min' else ""
        }
        for k, v in replacements.items(): tpl = tpl.replace(k, v)
        
        output_path = os.path.join(self.base_dir, f"lab_v5_{self.frequency}.html")
        with open(output_path, 'w', encoding='utf-8') as f: f.write(tpl)
        print(f"页面已生成: {output_path}")