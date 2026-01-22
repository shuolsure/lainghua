import pandas as pd
import numpy as np
import json
import os

def run_v15_strategy():
    # 1. 数据加载
    file_path = '/Users/edward/Documents/Gemini/lianghua/day/511090_30年国债ETF_hfq.csv'
    df = pd.read_csv(file_path)
    df['日期'] = pd.to_datetime(df['日期'])
    df = df.sort_values('日期')
    
    # 单位转换
    df['close'] = df['收盘'] * 100.0
    df['low'] = df['最低'] * 100.0
    df['high'] = df['最高'] * 100.0
    df['prev_close'] = df['close'].shift(1)
    
    ct_ret = 0.03 / 252 # 3% 现金年化

    # 2. v15.0 指标计算：平滑动能
    df['Slope10'] = (df['close'] - df['close'].shift(10)) / df['close'].shift(10)
    df['SmoothSlope'] = df['Slope10'].ewm(span=5).mean() 
    
    tr = (df['high'] - df['low']).abs()
    df['ATR10'] = tr.rolling(10).mean()

    # 3. 回测循环
    init_cash = 1000000.0
    cash_dyn, shares_dyn = init_cash * 0.7, (init_cash * 0.3) / df['close'].iloc[0]
    cash_sta, shares_sta = init_cash * 0.7, (init_cash * 0.3) / df['close'].iloc[0]
    
    portfolio_dyn, portfolio_sta = [], []
    weights_log, trade_logs = [], []
    
    current_w = 0.30
    trade_count = 0

    for i in range(len(df)):
        date_str = df['日期'].iloc[i].strftime('%Y-%m-%d')
        p_close = df['close'].iloc[i]
        p_low = df['low'].iloc[i]
        p_prev = df['prev_close'].iloc[i]
        slope = df['SmoothSlope'].iloc[i]
        atr = df['ATR10'].iloc[i]
        
        # 静态对照
        nav_sta = cash_sta + shares_sta * p_close
        cash_sta *= (1 + ct_ret)
        portfolio_sta.append(nav_sta)
        
        if pd.isna(slope) or pd.isna(atr):
            portfolio_dyn.append({"value": round(nav_sta, 2), "symbolSize": 0})
            weights_log.append(0.3)
            continue
            
        nav_dyn = cash_dyn + shares_dyn * p_close
        
        # --- v15.0 核心逻辑：平滑映射 + 惯性过滤 ---
        
        # 1. 目标仓位映射 (0.3 + Slope*20)
        raw_target_w = 0.30 + (slope * 20)
        target_w = np.clip(raw_target_w, 0.10, 0.50)
        
        # 2. 断路器
        is_circuit_break = False
        if (p_low - p_prev) / p_prev < -1.2 * (atr / p_close):
            target_w = 0.10
            is_circuit_break = True

        # 3. 惯性过滤：差异 > 5% 才调仓
        trade_type = None
        reason = ""
        if abs(target_w - current_w) > 0.05 or (is_circuit_break and current_w > 0.11):
            trade_type = "买入" if target_w > current_w else "卖出"
            if is_circuit_break:
                reason = f"⚠️ 波动率断路器触发 (ATR:{atr:.2f})，紧急减仓"
            else:
                reason = f"动能平滑转向 (Slope:{slope*100:.2f}%)，突破 5% 惯性阈值"
            
            trade_count += 1
            current_w = target_w
            
            # 记录日志
            trade_logs.append({
                "date": date_str, "price": round(p_close, 3), "weight": f"{current_w*100:.1f}%",
                "action": trade_type, "reason": reason
            })

        # 执行调仓与现金增益
        shares_dyn = (nav_dyn * current_w) / p_close
        cash_dyn = nav_dyn * (1 - current_w)
        weights_log.append(current_w)
        cash_dyn *= (1 + ct_ret)
        
        # ECharts 数据点
        point = {
            "value": round(nav_dyn, 2),
            "symbolSize": 10 if trade_type else 0,
            "itemStyle": {
                "color": "#ff4d4f" if trade_type == "买入" else "#52c41a",
                "borderColor": "#fff", "borderWidth": 1
            } if trade_type else {}
        }
        portfolio_dyn.append(point)

    # 4. 生成可视化页面
    generate_v15_html(portfolio_dyn, portfolio_sta, weights_log, trade_logs, trade_count, df['日期'].dt.strftime('%Y-%m-%d').tolist())

def generate_v15_html(p_dyn, p_sta, weights, logs, t_count, dates):
    d_ret = (p_dyn[-1]['value'] / 1000000.0 - 1) * 100
    s_ret = (p_sta[-1] / 1000000.0 - 1) * 100
    avg_w = np.mean(weights) * 100
    
    log_rows = ""
    for l in reversed(logs):
        cls = "action-buy" if l['action'] == "买入" else "action-sell"
        log_rows += f"<tr><td>{l['date']}</td><td><span class='{cls}'>{l['action']}</span></td><td>{l['price']}</td><td><b>{l['weight']}</b></td><td>{l['reason']}</td></tr>"

    html_content = f"""
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <title>v15.0 平滑呼吸实验报告</title>
    <script src="https://cdn.jsdelivr.net/npm/echarts@5.4.3/dist/echarts.min.js"></script>
    <style>
        body {{ font-family: 'PingFang SC', sans-serif; margin: 0; padding: 20px; background: #0b0e11; color: #adbac7; }}
        .container {{ max-width: 1400px; margin: 0 auto; }}
        .card {{ background: #1c2128; padding: 25px; border-radius: 12px; margin-bottom: 25px; border: 1px solid #2d333b; }}
        .grid-4 {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 20px; margin-bottom: 20px; }}
        .metric {{ background: #22272e; padding: 20px; border-radius: 8px; text-align: center; border-bottom: 4px solid #316dca; }}
        .metric p {{ margin: 10px 0 0; font-size: 1.8rem; font-weight: bold; color: #58a6ff; }}
        #nav-chart {{ width: 100%; height: 500px; }}
        #weight-chart {{ width: 100%; height: 200px; }}
        table {{ width: 100%; border-collapse: collapse; }}
        th {{ text-align: left; background: #22272e; padding: 12px; color: #768390; }}
        td {{ padding: 12px; border-bottom: 1px solid #2d333b; font-size: 0.85rem; }}
        .action-buy {{ color: #ff4d4f; font-weight: bold; }}
        .action-sell {{ color: #52c41a; font-weight: bold; }}
        .badge {{ background: #316dca; color: white; padding: 2px 8px; border-radius: 4px; font-size: 0.8rem; }}
    </style>
</head>
<body>
    <div class="container">
        <h1>🌊 v15.0 平滑呼吸策略实验报告 <span class="badge">30Y国债专用</span></h1>
        
        <div class="grid-4">
            <div class="metric"><h4>累计收益</h4><p>{d_ret:.2f}%</p></div>
            <div class="metric" style="border-bottom-color: #3fb950"><h4>择时 Alpha</h4><p>{d_ret - s_ret:.2f}%</p></div>
            <div class="metric" style="border-bottom-color: #dbab09"><h4>平均仓位</h4><p>{avg_w:.2f}%</p></div>
            <div class="metric" style="border-bottom-color: #e4393c"><h4>换仓次数</h4><p>{t_count}</p></div>
        </div>

        <div class="card">
            <p style="color: #768390; line-height: 1.6;">
                <strong>核心逻辑：</strong> v15.0 采用 <strong>10日动能 EMA 平滑</strong> 系统，配合 <strong>5% 惯性过滤 (Inertia Filtering)</strong>。
                只有当动能变化导致目标仓位偏离当前仓位超过 5% 时才执行操作，有效过滤了债市盘中的随机波动。
                曲线上<span style="color:#ff4d4f">●红点</span>为买入/增仓，<span style="color:#52c41a">●绿点</span>为卖出/减仓。
            </p>
            <h3>净值曲线与买卖打点</h3>
            <div id="nav-chart"></div>
        </div>

        <div class="card">
            <h3>呼吸式仓位变动 (Inertia Weight)</h3>
            <div id="weight-chart"></div>
        </div>

        <div class="card">
            <h3>决策追溯日志</h3>
            <div style="max-height: 400px; overflow-y: auto;">
                <table>
                    <thead><tr><th>日期</th><th>动作</th><th>成交价</th><th>目标仓位</th><th>决策原因</th></tr></thead>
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
            legend: {{ data: ['v15.0 动态', '静态对照'] }},
            xAxis: {{ type: 'category', data: dates }},
            yAxis: {{ type: 'value', scale: true }},
            series: [
                {{ name: 'v14.0 动态', type: 'line', data: {json.dumps(p_dyn)}, showSymbol: true, lineStyle: {{ width: 3, color: '#58a6ff' }} }},
                {{ name: '静态对照', type: 'line', data: {json.dumps([round(x, 2) for x in p_sta])}, showSymbol: false, lineStyle: {{ opacity: 0.2, type: 'dashed' }} }}
            ],
            dataZoom: [{{ type: 'inside', start: 80 }}, {{ type: 'slider', start: 80 }}]
        }});

        const wChart = echarts.init(document.getElementById('weight-chart'), 'dark');
        wChart.setOption({{
            backgroundColor: 'transparent',
            tooltip: {{ trigger: 'axis' }},
            xAxis: {{ type: 'category', data: dates }},
            yAxis: {{ type: 'value', max: 0.6 }},
            series: [{{
                name: '仓位', type: 'line', step: 'end', data: {json.dumps([round(x, 3) for x in weights])},
                itemStyle: {{ color: '#dbab09' }}, areaStyle: {{ opacity: 0.1 }}
            }}]
        }});
    </script>
</body>
</html>
    """
    with open('/Users/edward/Documents/Gemini/lianghua/v15_ultimate.html', 'w', encoding='utf-8') as f:
        f.write(html_content)

if __name__ == "__main__":
    run_v15_strategy()
    print("V15 smooth breathing report generated")
