# -*- coding: utf-8 -*-
"""
散户专用 - 快速生成HTML可视化仪表盘
直接从已有数据读取，不再重新计算
"""
import os
import pandas as pd
import numpy as np
from datetime import datetime

def generate_html():
    output_dir = r"D:\项目\通达信指标\FA\output"
    
    # 直接读取已有的市场指标数据
    index_file = os.path.join(output_dir, "market_style_index.csv")
    if not os.path.exists(index_file):
        print("错误：找不到市场指标数据，请先运行 market_style_monitor.py")
        return
    
    hist = pd.read_csv(index_file)
    hist['date'] = pd.to_datetime(hist['date'])
    hist = hist.sort_values('date').reset_index(drop=True)
    
    # 计算聚集度
    hist['冰点聚集度'] = hist['冰点指数'].rolling(20, min_periods=5).mean()
    hist['沸点聚集度'] = hist['沸点指数'].rolling(20, min_periods=5).mean()
    
    latest = hist.iloc[-1]
    latest_date = latest['date']
    cold_cluster = latest['冰点聚集度'] if pd.notna(latest['冰点聚集度']) else 0
    hot_cluster = latest['沸点聚集度'] if pd.notna(latest['沸点聚集度']) else 0
    ratio_median = latest['ratio_median']
    trend_up_ratio = latest['量能上升占比']
    valley_ratio = latest['沸点指数']
    
    # 决策引擎
    signal_color = "#FFC107"  # 黄色
    signal_text = "观望"
    signal_sub = "市场处于常态震荡"
    position_pct = 50
    action_detail = "持有现有仓位，暂不操作"
    
    if hot_cluster >= 10:
        if valley_ratio >= 70:
            signal_color = "#DC3545"
            signal_text = "清仓"
            signal_sub = "市场全面狂热，历史级顶部区域"
            position_pct = 0
            action_detail = "全部卖出ETF，持有现金或货币基金"
        else:
            signal_color = "#FF6B6B"
            signal_text = "减仓"
            signal_sub = "沸点聚集，市场过热，回调风险大"
            position_pct = 30
            action_detail = "卖出大部分ETF，只留底仓"
    elif cold_cluster >= 15:
        signal_color = "#FF9800"
        signal_text = "等确认"
        signal_sub = "市场极度恐慌，但可能还有最后一跌"
        position_pct = 30
        action_detail = "先不买，等一根大阳线确认后再加仓"
    elif cold_cluster >= 5 and cold_cluster < 15:
        signal_color = "#28A745"
        signal_text = "加仓"
        signal_sub = "市场情绪冷清，处于布局窗口期"
        position_pct = 70
        action_detail = "买入沪深300ETF(510300) + 中证500ETF(510500)"
        if ratio_median <= 30:
            signal_color = "#20C997"
            signal_text = "重仓"
            signal_sub = "极度缩量+情绪冰点，反弹概率高"
            position_pct = 85
            action_detail = "重仓买入沪深300ETF，可配创业板ETF(159915)"
    elif trend_up_ratio >= 70 and hot_cluster < 10:
        signal_color = "#28A745"
        signal_text = "持仓"
        signal_sub = "量能趋势全面向上，强势行情"
        position_pct = 80
        action_detail = "持仓不动，已有仓位享受上涨"
    
    stock_value = int(100000 * position_pct / 100)
    cash = 100000 - stock_value
    
    # 生成HTML
    html = f"""<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <title>每日市场仪表盘</title>
    <style>
        body {{
            font-family: "Microsoft YaHei", "PingFang SC", sans-serif;
            background: #f5f5f5;
            margin: 0;
            padding: 20px;
        }}
        .container {{
            max-width: 600px;
            margin: 0 auto;
            background: white;
            border-radius: 16px;
            box-shadow: 0 4px 20px rgba(0,0,0,0.1);
            overflow: hidden;
        }}
        .header {{
            background: #2c3e50;
            color: white;
            padding: 20px;
            text-align: center;
        }}
        .header h1 {{
            margin: 0;
            font-size: 22px;
        }}
        .header .date {{
            margin-top: 8px;
            font-size: 14px;
            opacity: 0.8;
        }}
        .signal-box {{
            padding: 40px 20px;
            text-align: center;
            background: {signal_color};
            color: white;
        }}
        .signal-box .action {{
            font-size: 48px;
            font-weight: bold;
            margin-bottom: 10px;
        }}
        .signal-box .desc {{
            font-size: 16px;
            opacity: 0.95;
        }}
        .section {{
            padding: 20px;
            border-bottom: 1px solid #eee;
        }}
        .section-title {{
            font-size: 16px;
            font-weight: bold;
            color: #333;
            margin-bottom: 12px;
        }}
        .account-row {{
            display: flex;
            justify-content: space-between;
            padding: 10px 0;
            border-bottom: 1px dashed #eee;
        }}
        .account-row .label {{
            color: #666;
        }}
        .account-row .value {{
            font-weight: bold;
            color: #333;
        }}
        .account-row .highlight {{
            color: {signal_color};
            font-size: 18px;
        }}
        .advice {{
            background: #f8f9fa;
            padding: 15px;
            border-radius: 8px;
            font-size: 15px;
            line-height: 1.6;
            color: #444;
        }}
        .temp-grid {{
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 12px;
        }}
        .temp-item {{
            background: #f8f9fa;
            padding: 15px;
            border-radius: 8px;
            text-align: center;
        }}
        .temp-item .num {{
            font-size: 24px;
            font-weight: bold;
            color: #333;
        }}
        .temp-item .label {{
            font-size: 12px;
            color: #666;
            margin-top: 4px;
        }}
        .footer {{
            padding: 15px;
            text-align: center;
            font-size: 12px;
            color: #999;
        }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>每日市场仪表盘</h1>
            <div class="date">{latest_date.strftime('%Y年%m月%d日')}</div>
        </div>
        
        <div class="signal-box">
            <div class="action">{signal_text}</div>
            <div class="desc">{signal_sub}</div>
        </div>
        
        <div class="section">
            <div class="section-title">你的账户建议（10万本金）</div>
            <div class="account-row">
                <span class="label">建议仓位</span>
                <span class="value highlight">{position_pct}%</span>
            </div>
            <div class="account-row">
                <span class="label">ETF/股票市值</span>
                <span class="value">{stock_value:,} 元</span>
            </div>
            <div class="account-row">
                <span class="label">保留现金</span>
                <span class="value">{cash:,} 元</span>
            </div>
            <div style="margin-top: 12px;">
                <div class="advice">
                    <strong>操作建议：</strong>{action_detail}
                </div>
            </div>
        </div>
        
        <div class="section">
            <div class="section-title">市场温度参考</div>
            <div class="temp-grid">
                <div class="temp-item">
                    <div class="num">{cold_cluster:.1f}%</div>
                    <div class="label">冰点聚集度</div>
                </div>
                <div class="temp-item">
                    <div class="num">{hot_cluster:.1f}%</div>
                    <div class="label">沸点聚集度</div>
                </div>
                <div class="temp-item">
                    <div class="num">{ratio_median:.1f}</div>
                    <div class="label">量能比值</div>
                </div>
                <div class="temp-item">
                    <div class="num">{trend_up_ratio:.1f}%</div>
                    <div class="label">量能上升占比</div>
                </div>
            </div>
        </div>
        
        <div class="footer">
            免责声明：本指标仅供参考，不构成投资建议。市场有风险，投资需谨慎。
        </div>
    </div>
</body>
</html>"""
    
    output_path = os.path.join(output_dir, "散户仪表盘.html")
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(html)
    
    print(f"HTML仪表盘已生成: {output_path}")
    print(f"请用浏览器打开该文件查看")

if __name__ == "__main__":
    generate_html()
