import pandas as pd
import numpy as np
import json
import os

class AtomicUnit:
    def __init__(self, unit_id):
        self.unit_id = unit_id
        self.shares = 0
        self.avg_cost = 0
        self.buy_count = 0
        self.status = "IDLE" 
        self.max_nav_seen = 0

class AMNSBacktesterCorrected:
    def __init__(self, df, n_slots=20, initial_cash=1000000):
        self.df = df.copy()
        self.total_cash = initial_cash
        self.n_slots = n_slots
        # 单笔买入规模设定
        self.base_investment = initial_cash / n_slots / 2.5 
        self.units = [AtomicUnit(i) for i in range(n_slots)]
        self.history = []
        self.trade_logs = []
        self.ct_ret = 0.03 / 252

        self.grid_step = 0.015  
        self.stop_start = 0.015 
        self.stop_init = 0.005  
        self.stop_expand = 0.2  

    def run(self):
        for i in range(len(self.df)):
            p_close = self.df['close'].iloc[i]
            date = self.df['日期'].iloc[i]
            self.total_cash *= (1 + self.ct_ret)
            
            s3 = (self.df['close'].iloc[i] - self.df['close'].shift(3).iloc[i]) / self.df['close'].shift(3).iloc[i] if i > 3 else 0
            if s3 < -0.006:
                idle_units = [u for u in self.units if u.status == "IDLE"]
                if idle_units and self.total_cash >= self.base_investment:
                    u = idle_units[0]
                    u.status = "BUYING"
                    u.shares = self.base_investment / p_close
                    self.total_cash -= self.base_investment
                    u.avg_cost = p_close
                    u.buy_count = 1
                    self.trade_logs.append({"date": date, "unit": u.unit_id, "action": "初始建仓", "price": p_close, "msg": "回撤入场"})

            active_value = 0
            for u in self.units:
                if u.status != "IDLE":
                    current_nav = u.shares * p_close
                    if u.status == "BUYING":
                        if p_close < u.avg_cost * (1 - self.grid_step) and self.total_cash >= self.base_investment:
                            u.shares += self.base_investment / p_close
                            self.total_cash -= self.base_investment
                            u.buy_count += 1
                            u.avg_cost = ((u.buy_count-1)*u.avg_cost + p_close) / u.buy_count
                            self.trade_logs.append({"date": date, "unit": u.unit_id, "action": "补仓摊平", "price": p_close, "msg": f"累计第{u.buy_count}份"})

                        if p_close >= u.avg_cost:
                            if u.buy_count > 1:
                                target_shares = self.base_investment / p_close
                                sell_cash = (u.shares - target_shares) * p_close
                                self.total_cash += sell_cash
                                u.shares = target_shares
                                u.buy_count = 1
                                self.trade_logs.append({"date": date, "unit": u.unit_id, "action": "成本提纯", "price": p_close, "msg": "回收补仓资金"})
                            u.status = "PROFITING"
                            u.max_nav_seen = u.shares * p_close

                    if u.status == "PROFITING":
                        u.max_nav_seen = max(u.max_nav_seen, current_nav)
                        profit_pct = (current_nav / self.base_investment) - 1
                        if profit_pct > self.stop_start:
                            tolerance = self.stop_init + (profit_pct * self.stop_expand)
                            if current_nav < u.max_nav_seen * (1 - tolerance):
                                self.total_cash += current_nav
                                u.shares, u.status = 0, "IDLE"
                                self.trade_logs.append({"date": date, "unit": u.unit_id, "action": "动态止盈", "price": p_close, "msg": f"利{profit_pct*100:.1f}%出场"})
                        elif p_close < u.avg_cost * 0.995:
                            u.status = "BUYING"
                    active_value += u.shares * p_close
            self.history.append(self.total_cash + active_value)
        return self.history, self.trade_logs

def generate_report():
    file_path = '/Users/edward/Documents/Gemini/lianghua/day/511090_30年国债ETF_hfq.csv'
    df = pd.read_csv(file_path)
    df['close'] = df['收盘'] * 100.0
    df['low'] = df['最低'] * 100.0
    
    amns = AMNSBacktesterCorrected(df)
    amns_nav, amns_logs = amns.run()
    
    # 对比策略 v15.0
    v15_nav = []
    cash, shares = 1000000 * 0.7, (1000000 * 0.3) / df['close'].iloc[0]
    df['S10'] = (df['close'] - df['close'].shift(10)) / df['close'].shift(10)
    df['SS'] = df['S10'].ewm(span=5).mean()
    for i in range(len(df)):
        p = df['close'].iloc[i]
        nav = cash + shares * p
        s = df['SS'].iloc[i]
        if not pd.isna(s):
            tw = np.clip(0.3 + s * 20, 0.1, 0.5)
            shares, cash = (nav * tw) / p, nav * (1 - tw)
        v15_nav.append(cash + shares * p)
        cash *= (1 + 0.03/252)

    bench_nav = (df['close'] / df['close'].iloc[0] * 300000 + 700000).tolist()
    dates = df['日期'].tolist()

    html_content = f"""
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <title>原子策略迭代实验室 - 修正版</title>
    <script src="https://cdn.jsdelivr.net/npm/echarts@5.4.3/dist/echarts.min.js"></script>
    <style>
        body {{ font-family: 'PingFang SC', sans-serif; margin: 0; padding: 20px; background: #0b0e11; color: #adbac7; }}
        .container {{ max-width: 1400px; margin: 0 auto; }}
        .card {{ background: #1c2128; padding: 25px; border-radius: 12px; margin-bottom: 25px; border: 1px solid #2d333b; }}
        .metrics {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 20px; margin-bottom: 20px; }}
        .metric-box {{ background: #22272e; padding: 20px; border-radius: 10px; text-align: center; border-bottom: 4px solid #316dca; }}
        .metric-box p {{ margin: 10px 0 0; font-size: 1.8rem; font-weight: bold; color: #58a6ff; }}
        #main-chart {{ width: 100%; height: 500px; }}
        table {{ width: 100%; border-collapse: collapse; }}
        th {{ background: #2d333b; padding: 12px; text-align: left; }}
        td {{ padding: 12px; border-bottom: 1px solid #2d333b; font-size: 0.85rem; }}
    </style>
</head>
<body>
    <div class="container">
        <h1>🏆 原子策略 AMNS vs v15.0 (修正版)</h1>
        <div class="metrics">
            <div class="metric-box"><h4>AMNS 累计收益</h4><p>{(amns_nav[-1]/1000000-1)*100:.2f}%</p></div>
            <div class="metric-box" style="border-bottom-color: #3fb950"><h4>v15.0 累计收益</h4><p>{(v15_nav[-1]/1000000-1)*100:.2f}%</p></div>
            <div class="metric-box" style="border-bottom-color: #6e7681"><h4>静态基准</h4><p>{(bench_nav[-1]/1000000-1)*100:.2f}%</p></div>
        </div>
        <div class="card">
            <h3>多代策略净值对比曲线</h3>
            <div id="main-chart"></div>
        </div>
        <div class="card">
            <h3>AMNS 决策流水 (修正后实报实销)</h3>
            <div style="max-height: 400px; overflow-y: auto;">
                <table>
                    <thead><tr><th>日期</th><th>单元ID</th><th>动作</th><th>成交价</th><th>备注</th></tr></thead>
                    <tbody>
                        {"".join([f"<tr><td>{l['date']}</td><td>#{l['unit']}</td><td><b>{l['action']}</b></td><td>{l['price']:.3f}</td><td>{l['msg']}</td></tr>" for l in reversed(amns_logs[-100:])])}
                    </tbody>
                </table>
            </div>
        </div>
    </div>
    <script>
        const chart = echarts.init(document.getElementById('main-chart'), 'dark');
        chart.setOption({{
            backgroundColor: 'transparent',
            tooltip: {{ trigger: 'axis' }},
            legend: {{ data: ['AMNS (原子策略)', 'v15.0 (平滑呼吸)', '静态持仓'] }},
            xAxis: {{ type: 'category', data: {json.dumps(dates)} }},
            yAxis: {{ type: 'value', scale: true }},
            series: [
                {{ name: 'AMNS (原子策略)', type: 'line', data: {json.dumps([round(x, 2) for x in amns_nav])}, showSymbol: false, lineStyle: {{ width: 3, color: '#58a6ff' }} }},
                {{ name: 'v15.0 (平滑呼吸)', type: 'line', data: {json.dumps([round(x, 2) for x in v15_nav])}, showSymbol: false, lineStyle: {{ width: 2, color: '#3fb950' }} }},
                {{ name: '静态持仓', type: 'line', data: {json.dumps([round(x, 2) for x in bench_nav])}, showSymbol: false, lineStyle: {{ width: 1, color: '#6e7681', type: 'dashed' }} }}
            ],
            dataZoom: [{{ type: 'inside', start: 80 }}, {{ type: 'slider', start: 80 }}]
        }});
    </script>
</body>
</html>
    """
    with open('/Users/edward/Documents/Gemini/lianghua/atomic_lab.html', 'w', encoding='utf-8') as f:
        f.write(html_content)

if __name__ == "__main__":
    generate_report()
    print("Corrected report generated successfully.")