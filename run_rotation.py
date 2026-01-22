import pandas as pd
import numpy as np
import glob
import os
import json

def run_rotation_backtest():
    # 1. 加载并预处理数据
    csv_files = glob.glob('/Users/edward/Documents/Gemini/lianghua/day/*.csv')
    assets_data = {}
    all_dates = set()

    for file_path in csv_files:
        name = os.path.basename(file_path).replace('_hfq.csv', '')
        df = pd.read_csv(file_path)
        multiplier = 100.0 if '511090' in name else 1.0
        df['close'] = df['收盘'] * multiplier
        df['date'] = df['日期']
        assets_data[name] = df[['date', 'close']].set_index('date')
        all_dates.update(df['日期'].tolist())

    all_dates = sorted(list(all_dates))
    
    # 构建对齐的数据框
    price_df = pd.DataFrame(index=all_dates)
    for name, data in assets_data.items():
        price_df[name] = data['close']
    
    # 填充缺失值（向前填充）
    price_df = price_df.ffill()
    
    # 2. 策略参数
    lookback = 20  # 动能窗口
    rebalance_freq = 5 # 每周调仓
    initial_cash = 1000000
    cash = initial_cash
    current_asset = None
    shares = 0
    
    history = []
    allocation_log = []
    trade_logs = []
    
    # 计算指标用于决策
    returns_df = price_df.pct_change(lookback)
    ma_df = price_df.rolling(lookback).mean()
    
    # 3. 回测循环
    for i in range(len(all_dates)):
        date = all_dates[i]
        prices = price_df.loc[date]
        
        # 调仓日决策
        if i % rebalance_freq == 0 and i > lookback:
            # 备选池：排除货币ETF 511700
            candidates = [c for c in price_df.columns if '511700' not in c]
            moments = returns_df.loc[date, candidates]
            best_asset = moments.idxmax()
            
            # 安全检查：动能需为正 且 价格在均线上方
            if moments[best_asset] > 0 and prices[best_asset] > ma_df.loc[date, best_asset]:
                target_asset = best_asset
            else:
                target_asset = [c for c in price_df.columns if '511700' in c][0] # 撤回货币基金
            
            # 执行换仓
            if target_asset != current_asset:
                # 先卖出当前
                if current_asset:
                    cash += shares * prices[current_asset]
                    trade_logs.append({"date": date, "action": "卖出", "asset": current_asset, "price": float(prices[current_asset])})
                
                # 再买入目标
                current_asset = target_asset
                shares = cash // (prices[current_asset] * 100) * 100
                cash -= shares * prices[current_asset]
                trade_logs.append({"date": date, "action": "买入", "asset": current_asset, "price": float(prices[current_asset])})

        # 每日记录净值
        current_val = cash
        if current_asset:
            current_val += shares * prices[current_asset]
        history.append(float(current_val))
        allocation_log.append(current_asset if current_asset else "None")

    # 4. 计算基准 (30年国债买入持有)
    benchmark_name = [c for c in price_df.columns if '511090' in c][0]
    benchmark_prices = price_df[benchmark_name].fillna(method='bfill')
    bench_initial_price = benchmark_prices.iloc[lookback]
    benchmark_curve = (benchmark_prices / bench_initial_price * initial_cash).tolist()

    # 5. 生成 HTML 可视化
    generate_rotation_html(all_dates, history, benchmark_curve, allocation_log, trade_logs, benchmark_name)

def generate_rotation_html(dates, history, benchmark, allocation, trades, bench_name):
    total_return = (history[-1] - history[0]) / history[0] * 100
    bench_return = (benchmark[-1] - benchmark[0]) / benchmark[0] * 100
    
    # 计算最大回撤
    h = pd.Series(history)
    max_dd = ((h - h.expanding().max()) / h.expanding().max()).min() * 100

    html_template = """
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <title>跨标的自动化轮动实验室</title>
    <script src="https://cdn.jsdelivr.net/npm/echarts@5.4.3/dist/echarts.min.js"></script>
    <style>
        body {{ font-family: 'PingFang SC', sans-serif; margin: 0; padding: 20px; background: #0b0e11; color: #d1d5db; }}
        .container {{ max-width: 1400px; margin: 0 auto; }}
        .card {{ background: #15191e; padding: 25px; border-radius: 12px; margin-bottom: 25px; border: 1px solid #2d333b; }}
        .metrics {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 20px; margin-bottom: 20px; }}
        .metric-box {{ background: #1c2128; padding: 20px; border-radius: 10px; text-align: center; border-bottom: 4px solid #316dca; }}
        .metric-box h4 {{ margin: 0; color: #8b949e; font-size: 0.9rem; }}
        .metric-box p {{ margin: 10px 0 0; font-size: 1.8rem; font-weight: bold; color: #58a6ff; }}
        #main-chart {{ width: 100%; height: 500px; }}
        #alloc-chart {{ width: 100%; height: 200px; }}
        table {{ width: 100%; border-collapse: collapse; margin-top: 20px; }}
        th {{ background: #1c2128; padding: 12px; text-align: left; color: #8b949e; }}
        td {{ padding: 12px; border-bottom: 1px solid #2d333b; font-size: 0.85rem; }}
        .tag {{ padding: 2px 6px; border-radius: 4px; font-size: 0.75rem; }}
        .tag-buy {{ background: rgba(248, 81, 73, 0.2); color: #f85149; }}
        .tag-sell {{ background: rgba(63, 185, 80, 0.2); color: #3fb950; }}
    </style>
</head>
<body>
    <div class="container">
        <h1>多标的动能轮动策略验证</h1>
        
        <div class="metrics">
            <div class="metric-box"><h4>策略累计收益</h4><p>{total_return:.2f}%</p></div>
            <div class="metric-box"><h4>基准收益 ({bench_name})</h4><p>{bench_return:.2f}%</p></div>
            <div class="metric-box" style="border-bottom-color: #f85149"><h4>最大回撤</h4><p>{max_dd:.2f}%</p></div>
            <div class="metric-box" style="border-bottom-color: #dbab09"><h4>调仓次数</h4><p>{trade_count}</p></div>
        </div>

        <div class="card">
            <h3>资产净值曲线 (Equity Curve)</h3>
            <div id="main-chart"></div>
        </div>

        <div class="card">
            <h3>实时仓位分布 (Asset Allocation)</h3>
            <div id="alloc-chart"></div>
        </div>

        <div class="card">
            <h3>最近调仓记录</h3>
            <div style="max-height: 400px; overflow-y: auto;">
                <table>
                    <thead><tr><th>日期</th><th>动作</th><th>标的</th><th>成交价格</th></tr></thead>
                    <tbody>
                        {trade_rows}
                    </tbody>
                </table>
            </div>
        </div>
    </div>

    <script>
        const dates = {dates};
        const mainChart = echarts.init(document.getElementById('main-chart'), 'dark');
        mainChart.setOption({{
            backgroundColor: 'transparent',
            tooltip: {{ trigger: 'axis' }},
            legend: {{ data: ['轮动策略', '基准持有({bench_name})'] }},
            xAxis: {{ type: 'category', data: dates }},
            yAxis: {{ type: 'value', scale: true }},
            dataZoom: [{{ type: 'inside', start: 80 }}, {{ type: 'slider', start: 80 }}],
            series: [
                {{ name: '轮动策略', type: 'line', data: {history}, showSymbol: false, lineStyle: {{ width: 3, color: '#58a6ff' }} }},
                {{ name: '基准持有({bench_name})', type: 'line', data: {benchmark}, showSymbol: false, lineStyle: {{ width: 2, color: '#6e7681', type: 'dashed' }} }}
            ]
        }});

        const allocChart = echarts.init(document.getElementById('alloc-chart'), 'dark');
        const allocData = {allocation};
        // 处理仓位颜色映射
        const assetColors = {{
            '511090_30年国债ETF': '#f85149',
            '511260_10年国债ETF': '#dbab09',
            '511220_城投债ETF': '#3fb950',
            '511700_货币ETF': '#6e7681',
            'None': '#21262d'
        }};
        
        allocChart.setOption({{
            backgroundColor: 'transparent',
            tooltip: {{ trigger: 'axis' }},
            xAxis: {{ type: 'category', data: dates, axisLabel: {{ show: false }} }},
            yAxis: {{ type: 'category', data: ['持仓标的'], axisLabel: {{ show: false }} }},
            series: [{{
                type: 'themeRiver',
                emphasis: {{ itemStyle: {{ shadowBlur: 20, shadowColor: 'rgba(0, 0, 0, 0.8)' }} }},
                data: dates.map((d, i) => [d, 1, allocData[i]])
            }}],
            // 简化处理，用散点图模拟背景色块可能更清晰，这里暂用逻辑色块
            series: [{{
                type: 'heatmap',
                data: dates.map((d, i) => [i, 0, 1]),
                label: {{ show: false }},
                itemStyle: {{
                    color: function(params) {{
                        return assetColors[allocData[params.dataIndex]] || '#21262d';
                    }}
                }}
            }}]
        }});
    </script>
</body>
</html>
    """
    
    trade_rows = ""
    for t in reversed(trades[-20:]): # 只展示最近20条
        tag_cls = "tag-buy" if t['action'] == "买入" else "tag-sell"
        trade_rows += f"<tr><td>{t['date']}</td><td><span class='tag {tag_cls}'>{t['action']}</span></td><td>{t['asset']}</td><td>{t['price']:.3f}</td></tr>"

    full_html = html_template.format(
        total_return=total_return,
        bench_return=bench_return,
        max_dd=max_dd,
        trade_count=len(trades),
        bench_name=bench_name,
        dates=json.dumps(dates),
        history=json.dumps(history),
        benchmark=json.dumps(benchmark),
        allocation=json.dumps(allocation),
        trade_rows=trade_rows
    )
    
    with open('/Users/edward/Documents/Gemini/lianghua/rotation.html', 'w', encoding='utf-8') as f:
        f.write(full_html)

if __name__ == "__main__":
    run_rotation_backtest()
    print("Successfully generated rotation.html")
