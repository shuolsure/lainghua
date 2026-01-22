import pandas as pd
import numpy as np
import json
import os

def run_v14_with_visual_logs():
    # 1. 数据加载
    file_path = '/Users/edward/Documents/Gemini/lianghua/day/511090_30年国债ETF_hfq.csv'
    df = pd.read_csv(file_path)
    df['日期'] = pd.to_datetime(df['日期'])
    df = df.sort_values('日期')
    df['close'] = df['收盘'] * 100.0
    df['low'] = df['最低'] * 100.0
    df['prev_close'] = df['close'].shift(1)
    ct_ret = 0.03 / 252

    # 2. 指标计算
    df['Slope5'] = (df['close'] - df['close'].shift(5)) / df['close'].shift(5)
    df['Slope3'] = (df['close'] - df['close'].shift(3)) / df['close'].shift(3)
    tr = (df['close'] - df['low']).abs()
    df['ATR10'] = tr.rolling(10).mean()

    # 3. 回测循环
    init_cash = 1000000.0
    cash_dyn, shares_dyn = init_cash * 0.7, (init_cash * 0.3) / df['close'].iloc[0]
    cash_sta, shares_sta = init_cash * 0.7, (init_cash * 0.3) / df['close'].iloc[0]
    
    portfolio_dyn, portfolio_sta = [], []
    weights_log, trade_marks = [], []
    last_w = 0.3

    for i in range(len(df)):
        date_str = df['日期'].iloc[i].strftime('%Y-%m-%d')
        p_close = df['close'].iloc[i]
        p_low = df['low'].iloc[i]
        p_prev = df['prev_close'].iloc[i]
        s5 = df['Slope5'].iloc[i]
        s3 = df['Slope3'].iloc[i]
        atr = df['ATR10'].iloc[i]
        
        nav_sta = cash_sta + shares_sta * p_close
        cash_sta *= (1 + ct_ret)
        portfolio_sta.append(nav_sta)
        
        if pd.isna(s5) or pd.isna(atr):
            portfolio_dyn.append(nav_sta)
            weights_log.append(0.3)
            continue
            
        nav_dyn = cash_dyn + shares_dyn * p_close
        
        # 核心逻辑
        recent_avg_w = np.mean(weights_log[-20:]) if len(weights_log) > 20 else 0.3
        adj_factor = 0.50 - (recent_avg_w - 0.30)
        attack_w = np.clip(adj_factor, 0.40, 0.55)
        
        if s5 > 0 and s3 > 0: target_w = attack_w
        elif s3 < 0: target_w = 0.10
        else: target_w = 0.30
        
        if (p_low - p_prev) / p_prev < -1.0 * (atr / p_close): target_w = 0.10

        # 记录打点位置
        if abs(target_w - last_w) > 0.01:
            trade_marks.append({
                "xAxis": date_str,
                "yAxis": round(nav_dyn, 2),
                "value": f"{target_w*100:.0f}%",
                "itemStyle": {"color": "#f85149" if target_w > last_w else "#3fb950"},
                "symbol": "pin" if target_w > last_w else "pin", # 统一使用pin但颜色区分
                "symbolRotate": 0 if target_w > last_w else 180
            })
            last_w = target_w

        shares_dyn = (nav_dyn * target_w) / p_close
        cash_dyn = nav_dyn * (1 - target_w)
        weights_log.append(target_w)
        cash_dyn *= (1 + ct_ret)
        portfolio_dyn.append(nav_dyn)

    # 4. 生成 HTML
    generate_visual_html(portfolio_dyn, portfolio_sta, trade_marks, df['日期'].dt.strftime('%Y-%m-%d').tolist())

def generate_visual_html(p_dyn, p_sta, marks, dates):
    html_content = f"""
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <title>v14.0 终极择时 - 可视化打点</title>
    <script src="https://cdn.jsdelivr.net/npm/echarts@5.4.3/dist/echarts.min.js"></script>
    <style>
        body {{ font-family: 'PingFang SC', sans-serif; margin: 0; padding: 20px; background: #0d1117; color: #c9d1d9; }}
        .container {{ max-width: 1400px; margin: 0 auto; }}
        .card {{ background: #161b22; padding: 25px; border-radius: 12px; margin-bottom: 25px; border: 1px solid #30363d; }}
        #nav-chart {{ width: 100%; height: 600px; }}
        .legend-hint {{ display: flex; gap: 20px; font-size: 0.9rem; margin-bottom: 10px; color: #8b949e; }}
        .dot {{ width: 10px; height: 10px; border-radius: 50%; display: inline-block; margin-right: 5px; }}
    </style>
</head>
<body>
    <div class="container">
        <h1>🏆 v14.0 择时决策地图</h1>
        <div class="legend-hint">
            <span><i class="dot" style="background: #f85149"></i> 红色：增仓(进攻)</span>
            <span><i class="dot" style="background: #3fb950"></i> 绿色：减仓(防守)</span>
            <span style="margin-left: auto">💡 提示：将鼠标悬停在标记点上可查看目标仓位</span>
        </div>
        <div class="card">
            <div id="nav-chart"></div>
        </div>
    </div>
    <script>
        const navChart = echarts.init(document.getElementById('nav-chart'), 'dark');
        navChart.setOption({{
            backgroundColor: 'transparent',
            tooltip: {{ trigger: 'axis', axisPointer: {{ type: 'cross' }} }},
            legend: {{ data: ['v14.0 动态净值', '静态对照'] }},
            xAxis: {{ type: 'category', data: {json.dumps(dates)}, axisLine: {{ lineStyle: {{ color: '#30363d' }} }} }},
            yAxis: {{ type: 'value', scale: true, splitLine: {{ lineStyle: {{ color: '#21262d' }} }} }},
            series: [
                {{
                    name: 'v14.0 动态净值',
                    type: 'line',
                    data: {json.dumps([round(x, 2) for x in p_dyn])},
                    showSymbol: false,
                    lineStyle: {{ width: 3, color: '#58a6ff' }},
                    markPoint: {{
                        symbolSize: 30,
                        data: {json.dumps(marks)},
                        label: {{ show: false }}
                    }}
                }},
                {{
                    name: '静态对照',
                    type: 'line',
                    data: {json.dumps([round(x, 2) for x in p_sta])},
                    showSymbol: false,
                    lineStyle: {{ opacity: 0.3, type: 'dashed' }}
                }}
            ],
            dataZoom: [{{ type: 'inside', start: 80 }}, {{ type: 'slider', start: 80 }}]
        }});
    </script>
</body>
</html>
    """
    with open('/Users/edward/Documents/Gemini/lianghua/v14_ultimate.html', 'w', encoding='utf-8') as f:
        f.write(html_content)

if __name__ == "__main__":
    run_v14_with_visual_logs()
    print("V14 report updated with visual trade marks")
