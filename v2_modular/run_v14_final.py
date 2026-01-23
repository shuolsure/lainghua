import pandas as pd
import numpy as np
import json
import os

def run_v14_final_perfected():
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
    weights_log, trade_logs = [], []
    last_w = 0.3

    for i in range(len(df)):
        date_str = df['日期'].iloc[i].strftime('%Y-%m-%d')
        p_close = df['close'].iloc[i]
        p_low = df['low'].iloc[i]
        p_prev = df['prev_close'].iloc[i]
        s5 = df['Slope5'].iloc[i]
        s3 = df['Slope3'].iloc[i]
        atr = df['ATR10'].iloc[i]
        
        # 静态组
        nav_sta = cash_sta + shares_sta * p_close
        cash_sta *= (1 + ct_ret)
        portfolio_sta.append(nav_sta)
        
        if pd.isna(s5) or pd.isna(atr):
            portfolio_dyn.append({"value": round(nav_sta, 2), "symbolSize": 0})
            weights_log.append(0.3)
            continue
            
        nav_dyn = cash_dyn + shares_dyn * p_close
        
        # --- 策略核心逻辑 ---
        recent_avg_w = np.mean(weights_log[-20:]) if len(weights_log) > 20 else 0.3
        adj_factor = 0.50 - (recent_avg_w - 0.30)
        attack_w = np.clip(adj_factor, 0.40, 0.55)
        
        reason = ""
        if s5 > 0 and s3 > 0:
            target_w = attack_w
            reason = f"双动能确认(S5:{s5*100:.2f}%, S3:{s3*100:.2f}%)，发动进攻"
        elif s3 < 0:
            target_w = 0.10
            reason = f"短线动能转负(S3:{s3*100:.2f}%)，快速撤退避险"
        else:
            target_w = 0.30
            reason = "动能中性，维持基准仓位"
            
        if (p_low - p_prev) / p_prev < -1.0 * (atr / p_close):
            target_w = 0.10
            reason = "⚠️ 日内剧烈波动，触发断路器强制减仓"
            
        # 严格匹配交易日志的打点逻辑
        trade_type = None
        if abs(target_w - last_w) > 0.001: # 只要有变化就记录
            trade_type = "买入" if target_w > last_w else "卖出"
            trade_logs.append({
                "date": date_str, "price": round(p_close, 3), "weight": f"{target_w*100:.1f}%",
                "action": trade_type, "reason": reason
            })
            last_w = target_w

        # 执行
        shares_dyn = (nav_dyn * target_w) / p_close
        cash_dyn = nav_dyn * (1 - target_w)
        weights_log.append(target_w)
        cash_dyn *= (1 + ct_ret)
        
        # 构建 ECharts 数据点
        point = {
            "value": round(nav_dyn, 2),
            "symbolSize": 10 if trade_type else 0, # 交易日显示大圆点
            "itemStyle": {
                "color": "#ff4d4f" if trade_type == "买入" else "#52c41a", # 红色买入，绿色卖出
                "borderColor": "#fff",
                "borderWidth": 1
            } if trade_type else {}
        }
        portfolio_dyn.append(point)

    # 4. 生成 HTML
    generate_html(portfolio_dyn, portfolio_sta, weights_log, trade_logs, df['日期'].dt.strftime('%Y-%m-%d').tolist())

def generate_html(p_dyn, p_sta, weights, logs, dates):
    d_ret = (p_dyn[-1]['value'] / 1000000.0 - 1) * 100
    s_ret = (p_sta[-1] / 1000000.0 - 1) * 100
    
    log_rows = ""
    for l in reversed(logs):
        cls = "action-buy" if l['action'] == "买入" else "action-sell"
        log_rows += f"<tr><td>{l['date']}</td><td><span class='{cls}'>{l['action']}</span></td><td>{l['price']}</td><td><b>{l['weight']}</b></td><td>{l['reason']}</td></tr>"

    html_content = f"""
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <title>v14.0 终极择时 - 交易点精准匹配</title>
    <script src="https://cdn.jsdelivr.net/npm/echarts@5.4.3/dist/echarts.min.js"></script>
    <style>
        body {{ font-family: 'PingFang SC', sans-serif; margin: 0; padding: 20px; background: #0d1117; color: #c9d1d9; }}
        .container {{ max-width: 1400px; margin: 0 auto; }}
        .card {{ background: #161b22; padding: 25px; border-radius: 12px; margin-bottom: 25px; border: 1px solid #30363d; }}
        .grid-3 {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 20px; margin-bottom: 20px; }}
        .metric {{ background: #0d1117; padding: 20px; border-radius: 8px; text-align: center; border-bottom: 4px solid #58a6ff; }}
        .metric p {{ margin: 10px 0 0; font-size: 2rem; font-weight: bold; color: #58a6ff; }}
        #nav-chart {{ width: 100%; height: 500px; }}
        #weight-chart {{ width: 100%; height: 200px; }}
        table {{ width: 100%; border-collapse: collapse; margin-top: 10px; }}
        th {{ text-align: left; background: #21262d; padding: 12px; color: #8b949e; }}
        td {{ padding: 12px; border-bottom: 1px solid #30363d; font-size: 0.9rem; }}
        .action-buy {{ color: #ff4d4f; font-weight: bold; }}
        .action-sell {{ color: #52c41a; font-weight: bold; }}
        .summary {{ line-height: 1.6; color: #8b949e; margin-bottom: 20px; }}
    </style>
</head>
<body>
    <div class="container">
        <h1>🏆 v14.0 终极择时：买卖点精准可视化</h1>
        
        <div class="grid-3">
            <div class="metric"><h4>累计收益</h4><p>{d_ret:.2f}%</p></div>
            <div class="metric" style="border-bottom-color: #52c41a"><h4>择时 Alpha</h4><p>{d_ret - s_ret:.2f}%</p></div>
            <div class="metric" style="border-bottom-color: #dbab09"><h4>平均仓位</h4><p>{np.mean(weights)*100:.2f}%</p></div>
        </div>

        <div class="card">
            <div class="summary">
                <strong>图例说明：</strong> 
                曲线上<span style="color:#ff4d4f; font-weight:bold"> ● 红色实点</span> = 策略买入/增仓；
                <span style="color:#52c41a; font-weight:bold"> ● 绿色实点</span> = 策略卖出/减仓。
                所有点位与下方日志严格对应。
            </div>
            <h3>净值走势与买卖信号</h3>
            <div id="nav-chart"></div>
        </div>

        <div class="card">
            <h3>仓位权重流水</h3>
            <div id="weight-chart"></div>
        </div>

        <div class="card">
            <h3>策略交易日志</h3>
            <div style="max-height: 400px; overflow-y: auto;">
                <table>
                    <thead><tr><th>日期</th><th>动作</th><th>成交价</th><th>目标仓位</th><th>操作原因</th></tr></thead>
                    <tbody>{log_rows}</tbody>
                </table>
            </div>
        </div>
    </div>
    <script>
        const dates = {json.dumps(dates)};
        const navChart = echarts.init(document.getElementById('nav-chart'), 'dark');
        navChart.setOption({{
            backgroundColor: 'transparent',
            tooltip: {{ trigger: 'axis', axisPointer: {{ type: 'cross' }} }},
            legend: {{ data: ['v14.0 动态', '静态对照'], top: 10 }},
            xAxis: {{ type: 'category', data: dates, axisLine: {{ lineStyle: {{ color: '#30363d' }} }} }},
            yAxis: {{ type: 'value', scale: true, splitLine: {{ lineStyle: {{ color: '#21262d' }} }} }},
            series: [
                {{ 
                    name: 'v14.0 动态', 
                    type: 'line', 
                    data: {json.dumps(p_dyn)}, 
                    showSymbol: true, 
                    lineStyle: {{ width: 3, color: '#58a6ff' }},
                    emphasis: {{ scale: 1.5 }}
                }},
                {{ 
                    name: '静态对照', 
                    type: 'line', 
                    data: {json.dumps([round(x, 2) for x in p_sta])}, 
                    showSymbol: false, 
                    lineStyle: {{ opacity: 0.2, type: 'dashed' }} 
                }}
            ],
            dataZoom: [{{ type: 'inside', start: 80 }}, {{ type: 'slider', start: 80 }}]
        }});

        const wChart = echarts.init(document.getElementById('weight-chart'), 'dark');
        wChart.setOption({{
            backgroundColor: 'transparent',
            tooltip: {{ trigger: 'axis' }},
            xAxis: {{ type: 'category', data: dates, axisLine: {{ lineStyle: {{ color: '#30363d' }} }} }},
            yAxis: {{ type: 'value', max: 0.6 }},
            series: [{{
                name: '权重', type: 'line', step: 'end', data: {json.dumps([round(x, 3) for x in weights])},
                itemStyle: {{ color: '#dbab09' }}, areaStyle: {{ opacity: 0.1 }}
            }}]
        }});
    </script>
</body>
</html>
    """
    with open('/Users/edward/Documents/Gemini/lianghua/v14_ultimate.html', 'w', encoding='utf-8') as f:
        f.write(html_content)

if __name__ == "__main__":
    run_v14_final_perfected()
    print("V14 final report regenerated with precise buy/sell dots")