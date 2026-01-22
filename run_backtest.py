import pandas as pd
import numpy as np
import glob
import os
import json

class Backtester:
    def __init__(self, df, initial_cash=1000000):
        self.df = df.copy()
        self.cash = initial_cash
        self.shares = 0
        self.initial_cash = initial_cash
        self.history = []
        self.logs = []

    def run_ma_strategy(self, fast_window=5, slow_window=20):
        """双均线策略"""
        df = self.df
        df['ma_fast'] = df['收盘'].rolling(fast_window).mean()
        df['ma_slow'] = df['收盘'].rolling(slow_window).mean()
        
        for i in range(len(df)):
            row = df.iloc[i]
            date = row['日期']
            price = row['收盘']
            
            if pd.isna(row['ma_slow']):
                self.history.append(self.cash)
                continue
                
            # 金叉买入
            if row['ma_fast'] > row['ma_slow'] and self.shares == 0:
                self.shares = self.cash // (price * 100) * 100
                self.cash -= self.shares * price
                self.logs.append({
                    "date": date, "action": "买入", "price": price, 
                    "reason": f"MA{fast_window}({row['ma_fast']:.2f}) 金叉 MA{slow_window}({row['ma_slow']:.2f})",
                    "balance": self.cash + self.shares * price
                })
            # 死叉卖出
            elif row['ma_fast'] < row['ma_slow'] and self.shares > 0:
                self.cash += self.shares * price
                self.logs.append({
                    "date": date, "action": "卖出", "price": price, 
                    "reason": f"MA{fast_window}({row['ma_fast']:.2f}) 死叉 MA{slow_window}({row['ma_slow']:.2f})",
                    "balance": self.cash
                })
                self.shares = 0
            
            self.history.append(self.cash + self.shares * price)
        return self.finalize("双均线趋势策略")

    def run_bollinger_strategy(self, window=20, num_std=2):
        """布林带回归策略"""
        df = self.df
        df['ma'] = df['收盘'].rolling(window).mean()
        df['std'] = df['收盘'].rolling(window).std()
        df['upper'] = df['ma'] + (num_std * df['std'])
        df['lower'] = df['ma'] - (num_std * df['std'])
        
        for i in range(len(df)):
            row = df.iloc[i]
            date = row['日期']
            price = row['收盘']
            
            if pd.isna(row['upper']):
                self.history.append(self.cash)
                continue
            
            if price < row['lower'] and self.shares == 0:
                self.shares = self.cash // (price * 100) * 100
                self.cash -= self.shares * price
                self.logs.append({
                    "date": date, "action": "买入", "price": price,
                    "reason": f"价格({price:.2f}) 触碰布林下轨({row['lower']:.2f})，预期反弹",
                    "balance": self.cash + self.shares * price
                })
            elif price > row['ma'] and self.shares > 0:
                self.cash += self.shares * price
                self.logs.append({
                    "date": date, "action": "卖出", "price": price,
                    "reason": f"价格({price:.2f}) 回归中轨({row['ma']:.2f})，获利了结",
                    "balance": self.cash
                })
                self.shares = 0
            
            self.history.append(self.cash + self.shares * price)
        return self.finalize("布林带回归策略")

    def finalize(self, strategy_name):
        final_value = self.history[-1]
        total_return = (final_value - self.initial_cash) / self.initial_cash
        # 计算最大回撤
        peak = pd.Series(self.history).expanding().max()
        drawdown = (pd.Series(self.history) - peak) / peak
        max_dd = drawdown.min()
        
        return {
            "strategy_name": strategy_name,
            "total_return": f"{total_return*100:.2f}%",
            "max_drawdown": f"{max_dd*100:.2f}%",
            "equity_curve": self.history,
            "logs": self.logs
        }

def generate_html():
    csv_files = glob.glob('/Users/edward/Documents/Gemini/lianghua/day/*.csv')
    all_data = {}
    date_set = set()
    strategies_results = []

    for file_path in csv_files:
        name = os.path.basename(file_path).replace('_hfq.csv', '')
        df = pd.read_csv(file_path)
        multiplier = 100.0 if '511090' in name else 1.0
        df['收盘'] = df['收盘'] * multiplier
        df['开盘'] = df['开盘'] * multiplier
        df['最高'] = df['最高'] * multiplier
        df['最低'] = df['最低'] * multiplier
        
        chart_data = []
        for _, row in df.iterrows():
            d = row['日期']
            date_set.add(d)
            chart_data.append([d, row['开盘'], row['收盘'], row['最低'], row['最高'], row['成交量']])
        all_data[name] = chart_data

        # 针对每个标的运行不同策略实验
        if '511090' in name: # 30年国债用趋势策略
            bt = Backtester(df)
            res = bt.run_ma_strategy(5, 20)
            res['target'] = name
            strategies_results.append(res)
        
        if '511220' in name: # 城投债用回归策略
            bt = Backtester(df)
            res = bt.run_bollinger_strategy(20, 2)
            res['target'] = name
            strategies_results.append(res)

    all_dates = sorted(list(date_set))

    html_template = """
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <title>ETF 量化分析系统</title>
    <script src="https://cdn.jsdelivr.net/npm/echarts@5.4.3/dist/echarts.min.js"></script>
    <style>
        body {{ font-family: 'PingFang SC', sans-serif; margin: 0; padding: 20px; background: #121212; color: #e0e0e0; }}
        .container {{ max-width: 1400px; margin: 0 auto; }}
        .header {{ display: flex; justify-content: space-between; align-items: center; margin-bottom: 20px; border-bottom: 1px solid #333; padding-bottom: 10px; }}
        .card {{ background: #1e1e1e; padding: 20px; border-radius: 12px; margin-bottom: 25px; box-shadow: 0 8px 32px rgba(0,0,0,0.5); }}
        .metrics {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 15px; margin-bottom: 20px; }}
        .metric-box {{ background: #2a2a2a; padding: 15px; border-radius: 8px; text-align: center; border-left: 4px solid #e4393c; }}
        .metric-box h4 {{ margin: 0; font-size: 0.9rem; color: #888; }}
        .metric-box p {{ margin: 10px 0 0; font-size: 1.4rem; font-weight: bold; color: #fff; }}
        table {{ width: 100%; border-collapse: collapse; margin-top: 10px; font-size: 0.9rem; }}
        th {{ text-align: left; background: #252525; padding: 12px; color: #888; border-bottom: 2px solid #333; }}
        td {{ padding: 12px; border-bottom: 1px solid #2a2a2a; }}
        .action-buy {{ color: #ef232a; font-weight: bold; }}
        .action-sell {{ color: #14b143; font-weight: bold; }}
        .tabs {{ display: flex; gap: 10px; margin-bottom: 15px; }}
        .tab-btn {{ padding: 10px 20px; cursor: pointer; background: #2a2a2a; border: none; color: #aaa; border-radius: 6px; }}
        .tab-btn.active {{ background: #e4393c; color: white; }}
        #equity-chart {{ width: 100%; height: 400px; }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>量化回测实验室 v1.0</h1>
            <div id="strategy-info">正在展示：均线趋势策略 (511090)</div>
        </div>

        <div class="tabs" id="strategy-tabs"></div>

        <div class="card">
            <div class="metrics" id="metrics-container"></div>
            <div id="equity-chart"></div>
        </div>

        <div class="card">
            <h3>交易详细日志 (Trading Log)</h3>
            <div style="max-height: 400px; overflow-y: auto;">
                <table id="log-table">
                    <thead>
                        <tr><th>日期</th><th>动作</th><th>价格</th><th>触发原因</th><th>账户净值</th></tr>
                    </thead>
                    <tbody id="log-body"></tbody>
                </table>
            </div>
        </div>
    </div>

    <script>
        const results = {results_json};
        const allDates = {all_dates};
        const chartDom = document.getElementById('equity-chart');
        const myChart = echarts.init(chartDom, 'dark');

        function showStrategy(index) {{
            const data = results[index];
            document.getElementById('strategy-info').innerText = `正在展示：${{data.strategy_name}} (${{data.target}})`;
            
            // 更新指标
            const metricsHtml = `
                <div class="metric-box"><h4>总收益率</h4><p>${{data.total_return}}</p></div>
                <div class="metric-box" style="border-left-color: #14b143"><h4>最大回撤</h4><p>${{data.max_drawdown}}</p></div>
                <div class="metric-box" style="border-left-color: #fac858"><h4>交易次数</h4><p>${{data.logs.length}}</p></div>
                <div class="metric-box" style="border-left-color: #73c0de"><h4>回测时长</h4><p>${{allDates.length}} 天</p></div>
            `;
            document.getElementById('metrics-container').innerHTML = metricsHtml;

            // 更新日志
            const logBody = document.getElementById('log-body');
            logBody.innerHTML = data.logs.reverse().map(log => `
                <tr>
                    <td>${{log.date}}</td>
                    <td class="${{log.action === '买入' ? 'action-buy' : 'action-sell'}}">${{log.action}}</td>
                    <td>${{log.price.toFixed(3)}}</td>
                    <td style="color: #bbb">${{log.reason}}</td>
                    <td style="font-family: monospace">${{log.balance.toLocaleString('zh-CN', {{style:'currency', currency:'CNY'}})}}</td>
                </tr>
            `).join('');

            // 更新图表
            const option = {{
                backgroundColor: 'transparent',
                tooltip: {{ trigger: 'axis' }},
                grid: {{ left: '3%', right: '4%', bottom: '10%', containLabel: true }},
                xAxis: {{ type: 'category', data: allDates.slice(-data.equity_curve.length), axisLine: {{ lineStyle: {{ color: '#444' }} }} }},
                yAxis: {{ type: 'value', scale: true, splitLine: {{ lineStyle: {{ color: '#222' }} }} }},
                series: [{{
                    name: '净值 (Equity)',
                    type: 'line',
                    data: data.equity_curve,
                    showSymbol: false,
                    lineStyle: {{ width: 3, color: '#e4393c' }},
                    areaStyle: {{
                        color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
                            {{ offset: 0, color: 'rgba(228, 57, 60, 0.3)' }},
                            {{ offset: 1, color: 'rgba(228, 57, 60, 0)' }}
                        ])
                    }}
                }}]
            }};
            myChart.setOption(option);
        }}

        const tabs = document.getElementById('strategy-tabs');
        results.forEach((res, i) => {{
            const btn = document.createElement('button');
            btn.className = 'tab-btn' + (i === 0 ? ' active' : '');
            btn.innerText = `${{res.strategy_name}} (${{res.target}})`;
            btn.onclick = (e) => {{
                document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
                e.target.classList.add('active');
                showStrategy(i);
            }};
            tabs.appendChild(btn);
        }});

        showStrategy(0);
        window.onresize = myChart.resize;
    </script>
</body>
</html>
    """.format(
        results_json=json.dumps(strategies_results),
        all_dates=json.dumps(all_dates)
    )

    with open('/Users/edward/Documents/Gemini/lianghua/backtest.html', 'w', encoding='utf-8') as f:
        f.write(html_template)

if __name__ == "__main__":
    generate_html()
    print("Successfully generated backtest.html")
