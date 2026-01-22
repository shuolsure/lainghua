import pandas as pd
import glob
import os
import json

def generate_html():
    csv_files = glob.glob('/Users/edward/Documents/Gemini/lianghua/day/*.csv')
    all_data = {}
    
    # 获取所有日期并排序，用于对比图的 X 轴
    date_set = set()

    for file_path in csv_files:
        name = os.path.basename(file_path).replace('_hfq.csv', '')
        df = pd.read_csv(file_path)
        
        # 511090 缩放处理
        multiplier = 100.0 if '511090' in name else 1.0
        
        chart_data = []
        for _, row in df.iterrows():
            d = row['日期']
            date_set.add(d)
            chart_data.append([
                d,
                float(row['开盘']) * multiplier,
                float(row['收盘']) * multiplier,
                float(row['最低']) * multiplier,
                float(row['最高']) * multiplier,
                float(row['成交量'])
            ])
        
        all_data[name] = chart_data

    all_dates = sorted(list(date_set))
    
    # 准备对比图数据：每个标的在所有日期上的收盘价
    comparison_series = []
    for name, data in all_data.items():
        price_map = {item[0]: item[1] for item in data} # 使用收盘价(index 2, but in my storage it's open,close... so index 2)
        # 修正：在 storage 中是 [date, open, close, low, high, vol]
        prices = []
        for d in all_dates:
            val = price_map.get(d, None)
            prices.append(val if val is not None else '-')
        
        comparison_series.append({
            "name": name,
            "data": prices
        })

    html_template = """
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <title>ETF 趋势全景观测站</title>
    <script src="https://cdn.jsdelivr.net/npm/echarts@5.4.3/dist/echarts.min.js"></script>
    <style>
        body {{ font-family: 'PingFang SC', 'Microsoft YaHei', sans-serif; margin: 0; padding: 20px; background: #1a1a1a; color: #eee; }}
        .container {{ max-width: 1400px; margin: 0 auto; }}
        .card {{ background: #242424; padding: 20px; border-radius: 8px; margin-bottom: 20px; box-shadow: 0 4px 15px rgba(0,0,0,0.3); }}
        .tabs {{ margin-bottom: 15px; display: flex; gap: 10px; flex-wrap: wrap; }}
        .tab-btn {{ padding: 8px 16px; cursor: pointer; border: 1px solid #444; background: #333; color: #ccc; border-radius: 4px; transition: all 0.3s; }}
        .tab-btn:hover {{ background: #444; }}
        .tab-btn.active {{ background: #e4393c; color: #fff; border-color: #e4393c; }}
        #comp-chart {{ width: 100%; height: 500px; }}
        #k-chart {{ width: 100%; height: 600px; }}
        h2 {{ margin-top: 0; color: #fff; font-weight: 400; font-size: 1.5rem; }}
        .hint {{ color: #888; font-size: 0.9rem; margin-bottom: 10px; }}
    </style>
</head>
<body>
    <div class="container">
        <div class="card">
            <h2>全景趋势对比 (价格走势)</h2>
            <div class="hint">提示：点击上方图例可以开启/关闭特定标的的曲线；使用鼠标滚轮进行缩放。</div>
            <div id="comp-chart"></div>
        </div>

        <div class="card">
            <h2 id="k-title">单标的 K 线详情</h2>
            <div class="tabs" id="tabs"></div>
            <div id="k-chart"></div>
        </div>
    </div>

    <script>
        const allData = {json_data};
        const allDates = {all_dates};
        const compSeriesData = {comp_series};
        const names = Object.keys(allData);
        let currentKName = names[0];

        // 颜色设置
        const colors = ['#5470c6', '#91cc75', '#fac858', '#ee6666', '#73c0de', '#3ba272', '#fc8452', '#9a60b4'];
        const upColor = '#ef232a';
        const downColor = '#14b143';

        // 1. 初始化对比图
        const compChart = echarts.init(document.getElementById('comp-chart'), 'dark');
        const compOption = {{
            backgroundColor: 'transparent',
            tooltip: {{ trigger: 'axis', axisPointer: {{ type: 'cross' }} }},
            legend: {{ data: names, top: 0, textStyle: {{ color: '#ccc' }} }},
            grid: {{ left: '3%', right: '4%', bottom: '10%', containLabel: true }},
            xAxis: {{ type: 'category', data: allDates, axisLine: {{ lineStyle: {{ color: '#555' }} }} }},
            yAxis: {{ type: 'value', scale: true, splitLine: {{ lineStyle: {{ color: '#333' }} }}, axisLine: {{ lineStyle: {{ color: '#555' }} }} }},
            dataZoom: [{{ type: 'inside', start: 80, end: 100 }}, {{ type: 'slider', bottom: 10, start: 80, end: 100 }}],
            series: compSeriesData.map((s, i) => ({{
                name: s.name,
                type: 'line',
                data: s.data,
                showSymbol: false,
                smooth: true,
                lineStyle: {{ width: 2 }},
                color: colors[i % colors.length]
            }}))
        }};
        compChart.setOption(compOption);

        // 2. 初始化 K 线图逻辑
        const kChart = echarts.init(document.getElementById('k-chart'), 'dark');

        function calculateMA(dayCount, data) {{
            var result = [];
            for (var i = 0, len = data.length; i < len; i++) {{
                if (i < dayCount) {{
                    result.push('-');
                    continue;
                }}
                var sum = 0;
                for (var j = 0; j < dayCount; j++) {{
                    sum += data[i - j][2]; // Close price
                }}
                result.push((sum / dayCount).toFixed(3));
            }}
            return result;
        }}

        function renderKChart(name) {{
            const rawData = allData[name];
            const dates = rawData.map(item => item[0]);
            const values = rawData.map(item => [item[1], item[2], item[3], item[4]]);
            const volumes = rawData.map((item, index) => [index, item[5], item[1] <= item[2] ? 1 : -1]);

            const option = {{
                backgroundColor: 'transparent',
                title: {{ text: name + ' 详情', left: 0, textStyle: {{ color: '#fff' }} }},
                tooltip: {{ trigger: 'axis', axisPointer: {{ type: 'cross' }} }},
                legend: {{ data: ['K线', 'MA5', 'MA10', 'MA20', 'MA30'], top: 0, textStyle: {{ color: '#ccc' }} }},
                grid: [
                    {{ left: '3%', right: '3%', height: '60%' }},
                    {{ left: '3%', right: '3%', top: '75%', height: '15%' }}
                ],
                xAxis: [
                    {{ type: 'category', data: dates, boundaryGap: false, axisLine: {{ onZero: false, lineStyle: {{ color: '#555' }} }} }},
                    {{ type: 'category', gridIndex: 1, data: dates, boundaryGap: false, axisTick: {{ show: false }}, splitLine: {{ show: false }}, axisLabel: {{ show: false }} }}
                ],
                yAxis: [
                    {{ scale: true, splitLine: {{ lineStyle: {{ color: '#333' }} }} }},
                    {{ scale: true, gridIndex: 1, splitNumber: 2, axisLabel: {{ show: false }}, axisLine: {{ show: false }}, axisTick: {{ show: false }}, splitLine: {{ show: false }} }}
                ],
                dataZoom: [
                    {{ type: 'inside', xAxisIndex: [0, 1], start: 90, end: 100 }},
                    {{ show: true, xAxisIndex: [0, 1], type: 'slider', top: '92%', start: 90, end: 100 }}
                ],
                series: [
                    {{
                        name: 'K线',
                        type: 'candlestick',
                        data: values,
                        itemStyle: {{ color: upColor, color0: downColor, borderColor: upColor, borderColor0: downColor }}
                    }},
                    {{ name: 'MA5', type: 'line', data: calculateMA(5, rawData), smooth: true, lineStyle: {{ opacity: 0.5 }} }},
                    {{ name: 'MA10', type: 'line', data: calculateMA(10, rawData), smooth: true, lineStyle: {{ opacity: 0.5 }} }},
                    {{ name: 'MA20', type: 'line', data: calculateMA(20, rawData), smooth: true, lineStyle: {{ opacity: 0.5 }} }},
                    {{ name: 'MA30', type: 'line', data: calculateMA(30, rawData), smooth: true, lineStyle: {{ opacity: 0.5 }} }},
                    {{
                        name: 'Volume',
                        type: 'bar',
                        xAxisIndex: 1,
                        yAxisIndex: 1,
                        data: volumes.map(v => v[1]),
                        itemStyle: {{
                            color: function(params) {{
                                return volumes[params.dataIndex][2] === 1 ? upColor : downColor;
                            }}
                        }}
                    }}
                ]
            }};
            kChart.setOption(option, true);
        }}

        // 3. 标签切换
        const tabsContainer = document.getElementById('tabs');
        names.forEach(name => {{
            const btn = document.createElement('button');
            btn.className = 'tab-btn' + (name === currentKName ? ' active' : '');
            btn.innerText = name;
            btn.onclick = () => {{
                document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
                btn.classList.add('active');
                currentKName = name;
                renderKChart(name);
            }};
            tabsContainer.appendChild(btn);
        }});

        renderKChart(currentKName);

        // 4. 自适应
        window.onresize = function() {{
            compChart.resize();
            kChart.resize();
        }};
    </script>
</body>
</html>
    """.format(
        json_data=json.dumps(all_data),
        all_dates=json.dumps(all_dates),
        comp_series=json.dumps(comparison_series)
    )

    with open('/Users/edward/Documents/Gemini/lianghua/index.html', 'w', encoding='utf-8') as f:
        f.write(html_template)

if __name__ == "__main__":
    generate_html()
    print("Successfully generated professional dashboard index.html")
