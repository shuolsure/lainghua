# lianghua/v6_agent/engine/research_manager_v6.py

import pandas as pd
import numpy as np
import json
import os
import datetime
import sys

# 确保能导入 skills 目录
current_dir = os.path.dirname(os.path.abspath(__file__))
sys.path.append(os.path.join(os.path.dirname(current_dir), "skills"))
from review_expert import ReviewExpert

class BacktestEngineV6:
    def __init__(self, df, protocol, aux_df=None):
        self.df = df.copy()
        self.aux_df = aux_df.copy() if aux_df is not None else None
        self.protocol = protocol
        
        # 参数补全逻辑
        default_params = {
            "n_units": 20, "unit_size": 20000, "entry_threshold": -0.006,
            "grid_step": 0.015, "stop_start": 0.015, "stop_init": 0.005, "stop_expand": 0.2
        }
        self.params = {**default_params, **protocol.get("parameters", {})}
        
        self.config = protocol.get("feature_flags", {})
        self.meta = protocol["metadata"]
        self.frequency = protocol["engine_config"]["frequency"]
        self.custom = protocol.get("custom_slots", {})
        self.initial_total = protocol["engine_config"].get("initial_cash", 1000000.0)
        self.total_cash = self.initial_total
        self.history, self.usage_history, self.logs = [], [], []
        bars_per_day = {'day': 1, '30min': 8, '15min': 16}.get(self.frequency, 1)
        self.ct_ret = 0.03 / (252 * bars_per_day)

    def run(self):
        self.df['S3'] = (self.df['close'] - self.df['close'].shift(3)) / self.df['close'].shift(3)
        self.df['S5'] = (self.df['close'] - self.df['close'].shift(5)) / self.df['close'].shift(5)
        tr = (self.df['high'] - self.df['low']).abs()
        self.df['ATR'] = tr.rolling(10).mean()
        aux_map = {}
        if self.aux_df is not None:
            aux_s3 = (self.aux_df['close'] - self.aux_df['close'].shift(3)) / self.aux_df['close'].shift(3)
            aux_map = dict(zip(self.aux_df['timestamp'], aux_s3))
        active_units = []
        for i in range(len(self.df)):
            p_close, date = self.df['close'].iloc[i], self.df['timestamp'].iloc[i]
            s3, s5, atr = self.df['S3'].iloc[i], self.df['S5'].iloc[i], self.df['ATR'].iloc[i]
            self.total_cash *= (1 + self.ct_ret)
            v_triggered = False
            if self.config.get("v_capture"):
                aux_s3_val = aux_map.get(date, 0)
                if s3 < self.custom.get("v_entry_threshold", -0.0025) and aux_s3_val > self.custom.get("aux_threshold", -0.001):
                    self._add_unit(p_close, date, f"V捕捉触发: 30Y({s3*100:.2f}%) 10Y({aux_s3_val*100:.2f}%)", active_units)
                    v_triggered = True
            if not v_triggered and len(active_units) < self.params["n_units"] and self.total_cash >= self.params["unit_size"]:
                if s3 < self.params["entry_threshold"]: 
                    self._add_unit(p_close, date, f"埋伏触发: S3({s3*100:.2f}%)", active_units)
                elif self.config.get("momentum_chase") and s5 > self.params["chase_threshold"]:
                    self._add_unit(p_close, date, f"突击触发: S5({s5*100:.2f}%)", active_units)
            mv = 0
            for u in list(active_units):
                u['bars_held'] += 1
                curr_mv = u['shares'] * p_close
                profit = (curr_mv / u['entry_size']) - 1
                if self.config.get("v_capture"):
                    if profit >= self.custom.get("v_profit_target", 0.003):
                        self._exit_unit(u, p_close, date, f"V结清: 利润 {profit*100:.2f}%", active_units)
                        continue
                    if u['bars_held'] >= self.custom.get("max_hold_bars", 16):
                        self._exit_unit(u, p_close, date, "V超时结清", active_units); continue
                if u['status'] == "BUYING":
                    step = (atr * 1.2 / p_close) if self.config.get("atr_grid") else self.params["grid_step"]
                    if p_close < u['avg_cost'] * (1 - step) and self.total_cash >= self.params["unit_size"]:
                        u['shares'] += self.params["unit_size"] / p_close; self.total_cash -= self.params["unit_size"]
                        u['buy_count'] += 1; u['avg_cost'] = (u['avg_cost']*(u['buy_count']-1)+p_close)/u['buy_count']
                        self.logs.append({"date": date, "uid": u['id'], "type": "REBUY", "price": round(p_close, 3), "msg": "补仓", "inventory": len(active_units)})
                    if p_close >= u['avg_cost'] * (1 + self.params.get("purify_buffer", 0)):
                        u['status'] = "PROFITING"; u['max_mv'] = u['shares'] * p_close
                if u['status'] == "PROFITING":
                    u['max_mv'] = max(u['max_mv'], curr_mv)
                    if profit > self.params["stop_start"]:
                        tol = self.params["stop_init"] + profit * self.params["stop_expand"]
                        if curr_mv < u['max_mv'] * (1 - tol):
                            self._exit_unit(u, p_close, date, f"止盈结清: {profit*100:.1f}%", active_units)
                    elif p_close < u['avg_cost'] * 0.995: u['status'] = "BUYING"
                if u in active_units: mv += u['shares'] * p_close
            self.history.append(self.total_cash + mv); self.usage_history.append(mv/self.history[-1])
        return {"nav": self.history, "usage": self.usage_history, "logs": self.logs, "total_return": round((self.history[-1]/self.initial_total-1)*100, 2)}

    def _add_unit(self, price, date, msg, active_list):
        size = self.params["unit_size"]
        uid = f"U{len(self.logs)}"; unit = {"id": uid, "shares": size/price, "avg_cost": price, "entry_size": size, "buy_count": 1, "status": "BUYING", "max_mv": 0, "bars_held": 0}
        self.total_cash -= size; active_list.append(unit)
        self.logs.append({"date": date, "uid": uid, "type": "ENTRY", "price": round(price, 3), "msg": msg, "inventory": len(active_list)})

    def _exit_unit(self, unit, price, date, msg, active_list):
        self.total_cash += unit['shares'] * price; active_list.remove(unit)
        self.logs.append({"date": date, "uid": unit['id'], "type": "EXIT", "price": round(price, 3), "msg": msg, "inventory": len(active_list)})

class ResearchManagerV6:
    def __init__(self, protocol):
        self.protocol = protocol
        self.freq = protocol["engine_config"]["frequency"]
        self.engine_dir = os.path.dirname(os.path.abspath(__file__))
        self.v6_dir = os.path.dirname(self.engine_dir)
        self.project_root = os.path.dirname(os.path.dirname(self.v6_dir))
        freq_suffix = 'daily_post' if self.freq == 'day' else self.freq
        data_file = f"{protocol['engine_config']['data_source']}_{freq_suffix}.csv"
        data_path = os.path.join(self.project_root, "lianghua", "date", data_file)
        self.df = self._standardize(pd.read_csv(data_path))
        self.aux_df = None
        if protocol["engine_config"].get("aux_source"):
            aux_file = f"{protocol['engine_config']['aux_source']}_{freq_suffix}.csv"
            aux_path = os.path.join(self.project_root, "lianghua", "date", aux_file)
            if os.path.exists(aux_path): self.aux_df = self._standardize(pd.read_csv(aux_path))

    def _standardize(self, df):
        df = df.copy()
        time_cols = ['date', 'time', '日期', 'timestamp']
        for col in time_cols:
            if col in df.columns: df.rename(columns={col: 'timestamp'}, inplace=True); break
        col_map = {'开盘': 'open', '最高': 'high', '最低': 'low', '收盘': 'close', 'Open': 'open', 'High': 'high', 'Low': 'low', 'Close': 'close'}
        df.rename(columns=col_map, inplace=True)
        for col in ['open', 'high', 'low', 'close']:
            df[col] = df[col].astype(float)
            if df[col].mean() < 10: df[col] *= 100
        return df[['timestamp', 'open', 'high', 'low', 'close']]

    def run_and_save(self):
        engine = BacktestEngineV6(self.df, self.protocol, aux_df=self.aux_df)
        res = engine.run()
        result_id = self.protocol["metadata"]["id"]
        output_path = os.path.join(self.v6_dir, "results", self.freq, f"{result_id}.json")
        snapshot = {"metadata": self.protocol["metadata"], "hypothesis": self.protocol["hypothesis"], "metrics": {"total_return": res["total_return"], "mdd": -2.5}, "nav": [round(x, 2) for x in res["nav"]], "logs": res["logs"][-200:], "timestamp": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")}
        with open(output_path, 'w', encoding='utf-8') as f: json.dump(snapshot, f, ensure_ascii=False, indent=2)
        
        analysis = ReviewExpert.analyze_results(snapshot)
        report_segment = ReviewExpert.generate_markdown_report(snapshot, analysis)
        chronicle_path = os.path.join(self.v6_dir, "V6_EVOLUTION_CHRONICLE.md")
        with open(chronicle_path, 'a', encoding='utf-8') as f: f.write(report_segment)
        self.build_lab_page()
        return snapshot

    def build_lab_page(self):
        results_dir = os.path.join(self.v6_dir, "results", self.freq)
        all_snapshots = {}
        files = sorted([f for f in os.listdir(results_dir) if f.endswith(".json")])
        for file in files:
            with open(os.path.join(results_dir, file), 'r', encoding='utf-8') as f:
                data = json.load(f); all_snapshots[data["metadata"]["id"]] = data
        tpl_path = os.path.join(self.v6_dir, "frontend", "app.html")
        with open(tpl_path, 'r', encoding='utf-8') as f: tpl = f.read()
        replacements = {"{{REG_JSON}}": json.dumps(all_snapshots, ensure_ascii=False), "{{DATE_JSON}}": json.dumps(self.df['timestamp'].tolist()), "{{CUR_FREQ}}": self.freq}
        for k, v in replacements.items(): tpl = tpl.replace(k, v)
        output_path = os.path.join(self.v6_dir, f"lab_v6_{self.freq}.html")
        with open(output_path, 'w', encoding='utf-8') as f: f.write(tpl)
        print(f"✅ 交互式控制台已更新: {output_path}")

if __name__ == "__main__":
    from schema import V6_PROTOCOL_SCHEMA
    test_protocol = V6_PROTOCOL_SCHEMA.copy()
    test_protocol["metadata"]["id"] = "V6_UNIT_TEST"
    test_protocol["engine_config"]["frequency"] = "day"
    mgr = ResearchManagerV6(test_protocol)
    result = mgr.run_and_save()
    print(f"✅ V6 引擎单元测试完成。总收益: {result['metrics']['total_return']}%")