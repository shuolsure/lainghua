import pandas as pd
import numpy as np
import glob
import os
import json

class AdvancedBacktester:
    def __init__(self, df, initial_cash=1000000):
        self.df = df.copy()
        self.initial_cash = initial_cash
        self.df['close'] = self.df['收盘']
        self.df['high'] = self.df['最高']
        self.df['low'] = self.df['最低']
        self.reset()

    def reset(self):
        self.cash = self.initial_cash
        self.shares = 0
        self.history = []
        self.logs = []

    def buy(self, date, price, reason):
        if self.shares == 0:
            self.shares = self.cash // (price * 100) * 100
            self.cash -= self.shares * price
            self.logs.append({"date": date, "action": "买入", "price": price, "reason": reason, "balance": self.cash + self.shares * price})

    def sell(self, date, price, reason):
        if self.shares > 0:
            self.cash += self.shares * price
            self.logs.append({"date": date, "action": "卖出", "price": price, "reason": reason, "balance": self.cash})
            self.shares = 0

    def finalize(self, strategy_name):
        # 补全 history 至所有交易日长度
        while len(self.history) < len(self.df):
            self.history.insert(0, self.initial_cash)
            
        final_value = self.history[-1]
        total_return = (final_value - self.initial_cash) / self.initial_cash
        peak = pd.Series(self.history).expanding().max()
        drawdown = (pd.Series(self.history) - peak) / peak
        max_dd = drawdown.min()
        
        return {
            "strategy_name": strategy_name,
            "total_return": f"{total_return*100:.2f}%",
            "max_drawdown": f"{max_dd*100:.2f}%",
            "equity_curve": [float(x) for x in self.history],
            "logs": self.logs
        }

    def record_step(self):
        self.history.append(self.cash + self.shares * self.current_price)

    # --- 策略实现集 ---

    def run_macd(self):
        df = self.df
        exp1 = df['close'].ewm(span=12, adjust=False).mean()
        exp2 = df['close'].ewm(span=26, adjust=False).mean()
        macd = exp1 - exp2
        signal = macd.ewm(span=9, adjust=False).mean()
        
        for i in range(len(df)):
            self.current_price = df['close'].iloc[i]
            if i > 0:
                if macd.iloc[i] > signal.iloc[i] and macd.iloc[i-1] <= signal.iloc[i-1]:
                    self.buy(df['日期'].iloc[i], self.current_price, "MACD 金叉")
                elif macd.iloc[i] < signal.iloc[i] and macd.iloc[i-1] >= signal.iloc[i-1]:
                    self.sell(df['日期'].iloc[i], self.current_price, "MACD 死叉")
            self.record_step()
        return self.finalize("MACD 趋势追踪")

    def run_rsi(self):
        df = self.df
        delta = df['close'].diff()
        gain = (delta.where(delta > 0, 0)).rolling(window=14).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
        rs = gain / loss
        rsi = 100 - (100 / (1 + rs))
        
        for i in range(len(df)):
            self.current_price = df['close'].iloc[i]
            if not pd.isna(rsi.iloc[i]):
                if rsi.iloc[i] < 30: self.buy(df['日期'].iloc[i], self.current_price, f"RSI({rsi.iloc[i]:.1f}) 超卖")
                elif rsi.iloc[i] > 70: self.sell(df['日期'].iloc[i], self.current_price, f"RSI({rsi.iloc[i]:.1f}) 超买")
            self.record_step()
        return self.finalize("RSI 波段策略")

    def run_donchian(self):
        df = self.df
        upper = df['high'].rolling(20).max().shift(1)
        lower = df['low'].rolling(20).min().shift(1)
        
        for i in range(len(df)):
            self.current_price = df['close'].iloc[i]
            if not pd.isna(upper.iloc[i]):
                if self.current_price > upper.iloc[i]: self.buy(df['日期'].iloc[i], self.current_price, "突破20日高点")
                elif self.current_price < lower.iloc[i]: self.sell(df['日期'].iloc[i], self.current_price, "跌破20日低点")
            self.record_step()
        return self.finalize("唐奇安通道突破")

    def run_kdj(self):
        df = self.df
        low_min = df['low'].rolling(9).min()
        high_max = df['high'].rolling(9).max()
        rsv = (df['close'] - low_min) / (high_max - low_min) * 100
        k = rsv.ewm(com=2, adjust=False).mean()
        d = k.ewm(com=2, adjust=False).mean()
        
        for i in range(len(df)):
            self.current_price = df['close'].iloc[i]
            if i > 0:
                if k.iloc[i] > d.iloc[i] and k.iloc[i-1] <= d.iloc[i-1]: self.buy(df['日期'].iloc[i], self.current_price, "KDJ 金叉")
                elif k.iloc[i] < d.iloc[i] and k.iloc[i-1] >= d.iloc[i-1]: self.sell(df['日期'].iloc[i], self.current_price, "KDJ 死叉")
            self.record_step()
        return self.finalize("KDJ 动能交叉")

    def run_roc(self):
        df = self.df
        roc = ((df['close'] - df['close'].shift(10)) / df['close'].shift(10)) * 100
        for i in range(len(df)):
            self.current_price = df['close'].iloc[i]
            if not pd.isna(roc.iloc[i]):
                if roc.iloc[i] > 0.5: self.buy(df['日期'].iloc[i], self.current_price, f"ROC({roc.iloc[i]:.2f}) 动能走强")
                elif roc.iloc[i] < -0.5: self.sell(df['日期'].iloc[i], self.current_price, f"ROC({roc.iloc[i]:.2f}) 动能走弱")
            self.record_step()
        return self.finalize("ROC 动能速度")

    def run_trix(self):
        df = self.df
        tr = df['close'].ewm(span=12, adjust=False).mean()
        tr = tr.ewm(span=12, adjust=False).mean()
        tr = tr.ewm(span=12, adjust=False).mean()
        trix = (tr - tr.shift(1)) / tr.shift(1) * 100
        matrix = trix.rolling(9).mean()
        for i in range(len(df)):
            self.current_price = df['close'].iloc[i]
            if i > 0:
                if trix.iloc[i] > matrix.iloc[i] and trix.iloc[i-1] <= matrix.iloc[i-1]: self.buy(df['日期'].iloc[i], self.current_price, "TRIX 金叉")
                elif trix.iloc[i] < matrix.iloc[i] and trix.iloc[i-1] >= matrix.iloc[i-1]: self.sell(df['日期'].iloc[i], self.current_price, "TRIX 死叉")
            self.record_step()
        return self.finalize("TRIX 三重平滑趋势")

    def run_william(self):
        df = self.df
        high_max = df['high'].rolling(14).max()
        low_min = df['low'].rolling(14).min()
        wr = (high_max - df['close']) / (high_max - low_min) * -100
        for i in range(len(df)):
            self.current_price = df['close'].iloc[i]
            if not pd.isna(wr.iloc[i]):
                if wr.iloc[i] < -80: self.buy(df['日期'].iloc[i], self.current_price, f"W%R({wr.iloc[i]:.1f}) 极端超卖")
                elif wr.iloc[i] > -20: self.sell(df['日期'].iloc[i], self.current_price, f"W%R({wr.iloc[i]:.1f}) 极端超买")
            self.record_step()
        return self.finalize("威廉超买超卖")

    def run_atr_breakout(self):
        df = self.df
        high_low = df['high'] - df['low']
        high_close = (df['high'] - df['close'].shift()).abs()
        low_close = (df['low'] - df['close'].shift()).abs()
        tr = pd.concat([high_low, high_close, low_close], axis=1).max(axis=1)
        atr = tr.rolling(20).mean()
        ma20 = df['close'].rolling(20).mean()
        
        for i in range(len(df)):
            self.current_price = df['close'].iloc[i]
            if not pd.isna(atr.iloc[i]):
                if self.current_price > (ma20.iloc[i] + atr.iloc[i]): self.buy(df['日期'].iloc[i], self.current_price, "ATR 波动向上突破")
                elif self.current_price < (ma20.iloc[i] - atr.iloc[i]): self.sell(df['日期'].iloc[i], self.current_price, "ATR 波动向下突破")
            self.record_step()
        return self.finalize("ATR 波动率突破")

    def run_rsi_ma_filter(self):
        df = self.df
        ma20 = df['close'].rolling(20).mean()
        delta = df['close'].diff()
        gain = (delta.where(delta > 0, 0)).rolling(window=14).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
        rsi = 100 - (100 / (1 + gain/loss))
        
        for i in range(len(df)):
            self.current_price = df['close'].iloc[i]
            if not pd.isna(rsi.iloc[i]) and not pd.isna(ma20.iloc[i]):
                # 仅在多头趋势下做超卖反弹
                if self.current_price > ma20.iloc[i] and rsi.iloc[i] < 40: self.buy(df['日期'].iloc[i], self.current_price, "多头趋势+RSI低位")
                elif rsi.iloc[i] > 60: self.sell(df['日期'].iloc[i], self.current_price, "RSI 获利了结")
            self.record_step()
        return self.finalize("均线过滤+RSI")

    def run_psy(self):
        df = self.df
        is_up = (df['close'] > df['close'].shift(1)).astype(int)
        psy = is_up.rolling(12).mean() * 100
        for i in range(len(df)):
            self.current_price = df['close'].iloc[i]
            if not pd.isna(psy.iloc[i]):
                if psy.iloc[i] < 25: self.buy(df['日期'].iloc[i], self.current_price, f"PSY({psy.iloc[i]:.1f}) 情绪极低点")
                elif psy.iloc[i] > 75: self.sell(df['日期'].iloc[i], self.current_price, f"PSY({psy.iloc[i]:.1f}) 情绪极高点")
            self.record_step()
        return self.finalize("PSY 心理线策略")

    def run_ma5_20(self):
        df = self.df
        ma5 = df['close'].rolling(5).mean()
        ma20 = df['close'].rolling(20).mean()
        for i in range(len(df)):
            self.current_price = df['close'].iloc[i]
            if i > 0 and not pd.isna(ma20.iloc[i]):
                if ma5.iloc[i] > ma20.iloc[i] and ma5.iloc[i-1] <= ma20.iloc[i-1]: self.buy(df['日期'].iloc[i], self.current_price, "MA5/20 金叉")
                elif ma5.iloc[i] < ma20.iloc[i] and ma5.iloc[i-1] >= ma20.iloc[i-1]: self.sell(df['日期'].iloc[i], self.current_price, "MA5/20 死叉")
            self.record_step()
        return self.finalize("经典双均线趋势")

def generate_html():
    file_path = '/Users/edward/Documents/Gemini/lianghua/day/511090_30年国债ETF_hfq.csv'
    df = pd.read_csv(file_path)
    df['收盘'] = df['收盘'] * 100.0
    df['开盘'] = df['开盘'] * 100.0
    df['最高'] = df['最高'] * 100.0
    df['最低'] = df['最低'] * 100.0
    all_dates = df['日期'].tolist()

    strategies_results = []
    
    # 实例化并运行 11 种策略
    bt = AdvancedBacktester(df)
    
    strategies_results.append(bt.run_ma5_20())
    bt.reset(); strategies_results.append(bt.run_macd())
    bt.reset(); strategies_results.append(bt.run_rsi())
    bt.reset(); strategies_results.append(bt.run_donchian())
    bt.reset(); strategies_results.append(bt.run_kdj())
    bt.reset(); strategies_results.append(bt.run_roc())
    bt.reset(); strategies_results.append(bt.run_trix())
    bt.reset(); strategies_results.append(bt.run_william())
    bt.reset(); strategies_results.append(bt.run_atr_breakout())
    bt.reset(); strategies_results.append(bt.run_rsi_ma_filter())
    bt.reset(); strategies_results.append(bt.run_psy())

    # HTML 模板逻辑 (保持与之前一致，但增加策略切换)
    # ... (此处省略部分重复的 CSS/JS，直接生成完整 HTML)
    html_template = """
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <title>30年国债ETF量化实验室 - 11组策略验证</title>
    <script src="https://cdn.jsdelivr.net/npm/echarts@5.4.3/dist/echarts.min.js"></script>
    <style>
        body {{ font-family: 'PingFang SC', sans-serif; margin: 0; padding: 20px; background: #0f1215; color: #e0e6ed; }}
        .container {{ max-width: 1400px; margin: 0 auto; }}
        .header {{ display: flex; justify-content: space-between; align-items: baseline; margin-bottom: 20px; border-bottom: 2px solid #2d333b; padding-bottom: 15px; }}
        .card {{ background: #1c2128; padding: 25px; border-radius: 12px; margin-bottom: 25px; border: 1px solid #2d333b; }}
        .metrics {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 20px; margin-bottom: 25px; }}
        .metric-box {{ background: #22272e; padding: 20px; border-radius: 8px; border-left: 5px solid #3fb950; text-align: center; }}
        .metric-box h4 {{ margin: 0; color: #768390; font-size: 0.9rem; }}
        .metric-box p {{ margin: 10px 0 0; font-size: 1.6rem; font-weight: bold; color: #adbac7; }}
        .tabs {{ display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 20px; }}
        .tab-btn {{ padding: 8px 16px; cursor: pointer; background: #22272e; border: 1px solid #444c56; color: #768390; border-radius: 6px; font-size: 0.85rem; transition: 0.2s; }}
        .tab-btn:hover {{ border-color: #768390; color: #adbac7; }}
        .tab-btn.active {{ background: #316dca; color: white; border-color: #58a6ff; }}
        #equity-chart {{ width: 100%; height: 450px; }}
        table {{ width: 100%; border-collapse: collapse; margin-top: 15px; }}
        th {{ text-align: left; background: #22272e; padding: 12px; color: #768390; font-weight: 500; }}
        td {{ padding: 12px; border-bottom: 1px solid #2d333b; font-size: 0.9rem; }}
        .action-buy {{ color: #f85149; font-weight: bold; }}
        .action-sell {{ color: #3fb950; font-weight: bold; }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>30年国债ETF 量化实验中心</h1>
            <div style="color: #768390">标的：511090.SH | 初始资金：1,000,000</div>
        </div>

        <div class="tabs" id="strategy-tabs"></div>

        <div class="card">
            <h3 id="current-strategy-name">策略净值曲线</h3>
            <div class="metrics" id="metrics-container"></div>
            <div id="equity-chart"></div>
        </div>

        <div class="card">
            <h3>交易历史回顾</h3>
            <div style="max-height: 500px; overflow-y: auto;">
                <table id="log-table">
                    <thead>
                        <tr><th>日期</th><th>动作</th><th>成交价</th><th>决策原因</th><th>账户总资产</th></tr>
                    </thead>
                    <tbody id="log-body"></tbody>
                </table>
            </div>
        </div>
    </div>

    <script>
        const results = {results_json};
        const allDates = {all_dates};
        const chart = echarts.init(document.getElementById('equity-chart'), 'dark');

        function updateUI(idx) {{
            const data = results[idx];
            document.getElementById('current-strategy-name').innerText = `实验组：${{data.strategy_name}} - 净值走势`;
            
            // 指标更新
            document.getElementById('metrics-container').innerHTML = `
                <div class="metric-box"><h4>累计收益率</h4><p>${{data.total_return}}</p></div>
                <div class="metric-box" style="border-left-color: #f85149"><h4>最大回撤</h4><p>${{data.max_drawdown}}</p></div>
                <div class="metric-box" style="border-left-color: #dbab09"><h4>交易总次数</h4><p>${{data.logs.length}}</p></div>
                <div class="metric-box" style="border-left-color: #316dca"><h4>胜率估计</h4><p>计算中...</p></div>
            `;

            // 表格更新 (取最近50条)
            const logBody = document.getElementById('log-body');
            logBody.innerHTML = [...data.logs].reverse().map(l => `
                <tr>
                    <td>${{l.date}}</td>
                    <td class="${{l.action === '买入' ? 'action-buy' : 'action-sell'}}">${{l.action}}</td>
                    <td>${{l.price.toFixed(3)}}</td>
                    <td style="color: #768390">${{l.reason}}</td>
                    <td style="font-family: monospace">${{l.balance.toLocaleString('zh-CN', {{style:'currency', currency:'CNY'}})}}</td>
                </tr>
            `).join('');

            // 曲线更新
            chart.setOption({{
                backgroundColor: 'transparent',
                tooltip: {{ trigger: 'axis' }},
                xAxis: {{ type: 'category', data: allDates, axisLine: {{ lineStyle: {{ color: '#2d333b' }} }} }},
                yAxis: {{ type: 'value', scale: true, splitLine: {{ lineStyle: {{ color: '#2d333b' }} }} }},
                series: [{{
                    name: '净值',
                    type: 'line',
                    data: data.equity_curve,
                    showSymbol: false,
                    lineStyle: {{ width: 3, color: '#58a6ff' }},
                    areaStyle: {{ color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
                        {{ offset: 0, color: 'rgba(88, 166, 255, 0.2)' }},
                        {{ offset: 1, color: 'rgba(88, 166, 255, 0)' }}
                    ]) }}
                }}]
            }});
        }}

        // 初始化 Tabs
        const tabContainer = document.getElementById('strategy-tabs');
        results.forEach((res, i) => {{
            const btn = document.createElement('button');
            btn.className = 'tab-btn' + (i === 0 ? ' active' : '');
            btn.innerText = res.strategy_name;
            btn.onclick = (e) => {{
                document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
                btn.classList.add('active');
                updateUI(i);
            }};
            tabContainer.appendChild(btn);
        }});

        updateUI(0);
        window.onresize = chart.resize;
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
    print("Successfully generated 11-strategy backtest dashboard")
