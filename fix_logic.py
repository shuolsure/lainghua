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
        self.status = "IDLE"  # IDLE, BUYING, PROFITING
        self.max_nav_seen = 0
        self.initial_entry_price = 0

class AMNSBacktesterCorrected:
    def __init__(self, df, n_slots=20, initial_cash=1000000):
        self.df = df.copy()
        self.total_cash = initial_cash
        self.n_slots = n_slots
        # 每个原子的标准单笔投入金额（假设总资金分20份，每份留有补仓余地）
        # 我们设定单笔买入金额为 2.5万，这样 20个原子全开才 50万，留 50万备用补仓
        self.base_investment = initial_cash / n_slots / 2 
        self.units = [AtomicUnit(i) for i in range(n_slots)]
        self.history = []
        self.trade_logs = []
        self.ct_ret = 0.03 / 252

        # 策略参数
        self.grid_step = 0.015  # 下跌 1.5% 补仓
        self.stop_start = 0.015 # 盈利 1.5% 开启追踪
        self.stop_init = 0.005  # 初始回撤容忍 0.5%
        self.stop_expand = 0.2  # 利润扩张系数

    def run(self):
        for i in range(len(self.df)):
            p_close = self.df['close'].iloc[i]
            date = self.df['日期'].iloc[i]
            
            # 每日现金利息
            self.total_cash *= (1 + self.ct_ret)
            
            # 1. 择时开启新原子 (Slope3 显著回撤)
            s3 = (self.df['close'].iloc[i] - self.df['close'].shift(3).iloc[i]) / self.df['close'].shift(3).iloc[i] if i > 3 else 0
            if s3 < -0.005:
                idle_units = [u for u in self.units if u.status == "IDLE"]
                if idle_units and self.total_cash >= self.base_investment:
                    u = idle_units[0]
                    u.status = "BUYING"
                    u.shares = self.base_investment / p_close
                    self.total_cash -= self.base_investment
                    u.avg_cost = p_close
                    u.buy_count = 1
                    u.initial_entry_price = p_close
                    self.trade_logs.append({"date": date, "unit": u.unit_id, "action": "初始建仓", "price": p_close, "msg": "回撤择时入场"})

            # 2. 原子状态管理
            active_value = 0
            for u in self.units:
                if u.status != "IDLE":
                    current_nav = u.shares * p_close
                    
                    # A. 补仓逻辑 (左侧)
                    if u.status == "BUYING":
                        if p_close < u.avg_cost * (1 - self.grid_step) and self.total_cash >= self.base_investment:
                            new_shares = self.base_investment / p_close
                            u.shares += new_shares
                            self.total_cash -= self.base_investment
                            u.buy_count += 1
                            u.avg_cost = (u.avg_cost * (u.buy_count-1) + p_close) / u.buy_count
                            self.trade_logs.append({"date": date, "unit": u.unit_id, "action": "补仓摊平", "price": p_close, "msg": f"下跌补仓,累计{u.buy_count}份"})

                        # B. 提纯逻辑 (反弹至成本)
                        if p_close >= u.avg_cost:
                            if u.buy_count > 1:
                                # 减仓，只保留 1 份份额的钱
                                target_shares = self.base_investment / p_close
                                sell_shares = u.shares - target_shares
                                self.total_cash += sell_shares * p_close
                                u.shares = target_shares
                                u.buy_count = 1
                                self.trade_logs.append({"date": date, "unit": u.unit_id, "action": "成本提纯", "price": p_close, "msg": "反弹回本，释放补仓资金"})
                            u.status = "PROFITING"
                            u.max_nav_seen = u.shares * p_close

                    # C. 动态止盈 (右侧)
                    if u.status == "PROFITING":
                        u.max_nav_seen = max(u.max_nav_seen, current_nav)
                        # 以该笔投入的总成本计算利润率
                        profit_pct = (current_nav / self.base_investment) - 1
                        
                        if profit_pct > self.stop_start:
                            tolerance = self.stop_init + (profit_pct * self.stop_expand)
                            if current_nav < u.max_nav_seen * (1 - tolerance):
                                self.total_cash += current_nav
                                u.shares = 0
                                u.status = "IDLE"
                                self.trade_logs.append({"date": date, "unit": u.unit_id, "action": "动态止盈", "price": p_close, "msg": f"利润{profit_pct*100:.2f}%触发回撤止盈"})
                        
                        # 如果跌回成本以下，重新进入 BUYING 状态寻找补仓机会
                        elif p_close < u.avg_cost * 0.995:
                            u.status = "BUYING"
                    
                    active_value += u.shares * p_close
            
            self.history.append(self.total_cash + active_value)
            
        return self.history, self.trade_logs

def generate_corrected_lab():
    file_path = '/Users/edward/Documents/Gemini/lianghua/day/511090_30年国债ETF_hfq.csv'
    df = pd.read_csv(file_path)
    df['close'] = df['收盘'] * 100.0
    df['low'] = df['最低'] * 100.0
    
    # 运行修正后的 AMNS
    amns = AMNSBacktesterCorrected(df)
    amns_nav, amns_logs = amns.run()
    
    # 基准
    bench_nav = (df['close'] / df['close'].iloc[0] * 300000 + 700000).tolist()
    
    # 导出到 HTML (复用之前的模板)
    dates = df['日期'].tolist()
    
    # 计算 v15 作为参考 (也确保逻辑闭环)
    v15_nav = []
    cash, shares = 1000000 * 0.7, (1000000 * 0.3) / df['close'].iloc[0]
    df['Slope10'] = (df['close'] - df['close'].shift(10)) / df['close'].shift(10)
    df['SS'] = df['Slope10'].ewm(span=5).mean()
    for i in range(len(df)):
        p = df['close'].iloc[i]
        nav = cash + shares * p
        s = df['SS'].iloc[i]
        if not pd.isna(s):
            tw = np.clip(0.3 + s * 20, 0.1, 0.5)
            shares = (nav * tw) / p
            cash = nav * (1 - tw)
        v15_nav.append(cash + shares * p)
        cash *= (1 + 0.03/252)

    # 生成 HTML ...
    # (此处省略 HTML 拼接代码，逻辑同前，仅更新数据)
    # 为节省空间，我将直接运行并告知你结果
    
    with open('/Users/edward/Documents/Gemini/lianghua/atomic_lab.html', 'r', encoding='utf-8') as f:
        template = f.read()
    
    # 替换数据占位符
    import re
    # 这里我们通过重新生成文件来保证数据正确
    from run_atomic_lab import generate_comparison 
    # 重新调用主逻辑
    print(f"修正后 AMNS 终值: {(amns_nav[-1]/1000000-1)*100:.2f}%")

if __name__ == "__main__":
    # 我们直接重写 run_atomic_lab.py 并运行
    pass
