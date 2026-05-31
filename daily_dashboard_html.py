# -*- coding: utf-8 -*-
"""
散户专用 - 生成HTML可视化仪表盘
打开即用浏览器查看，带颜色和大字体
"""
import os
import pandas as pd
import numpy as np
from glob import glob
from datetime import datetime

def mema(series, n):
    return series.ewm(alpha=1.0/n, adjust=False).mean()

def hhv(series, n):
    return series.rolling(window=n, min_periods=1).max()

def llv(series, n):
    return series.rolling(window=n, min_periods=1).min()

def ref(series, n):
    return series.shift(n)

def analyze_stock(filepath):
    try:
        df = pd.read_csv(filepath, encoding='utf-8')
    except:
        try:
            df = pd.read_csv(filepath, encoding='gbk')
        except:
            return None
    
    if len(df) < 60:
        return None
    
    df = df.sort_values(by=df.columns[0]).reset_index(drop=True)
    date_col = df.columns[0]
    close_col = df.columns[4] if len(df.columns) > 4 else df.columns[3]
    amount_col = df.columns[6] if len(df.columns) > 6 else None
    
    if amount_col is None:
        return None
    
    df[close_col] = pd.to_numeric(df[close_col], errors='coerce')
    df[amount_col] = pd.to_numeric(df[amount_col], errors='coerce')
    df = df.dropna(subset=[close_col, amount_col])
    
    if len(df) < 60:
        return None
    
    P, P2 = 15, 50
    df['faq'] = 1.0 / df[amount_col]
    df['mv'] = mema(df['faq'], P)
    df['peak_signal'] = df['faq'] > hhv(ref(df['faq'], 1), P2)
    df['valley_signal'] = df['faq'] < llv(ref(df['faq'], 1), P2)
    df['trend_up'] = df['mv'] > ref(df['mv'], 1)
    df['ratio'] = df['faq'] / hhv(df['faq'], 200) * 100
    
    return df[[date_col, close_col, 'peak_signal', 'valley_signal', 'trend_up', 'ratio']]


def generate_html():
    data_dir = r"D:\data\data\全A股"
    output_dir = r"D:\项目\通达信指标\FA\output"
    
    all_files = glob(os.path.join(data_dir, "*.csv"))
    
    all_latest = []
    for filepath in all_files:
        result = analyze_stock(filepath)
        if result is not None:
            all_latest.append(result)
    
    combined = pd.concat(all_latest, ignore_index=True)
    date_col = combined.columns[0]
    combined[date_col] = pd.to_datetime(combined[date_col], errors='coerce')
    combined = combined.dropna(subset=[date_col])
    
    latest_date = combined[date_col].max()
    today_data = combined[combined[date_col] == latest_date]
    close_col = today_data.columns[1]
    
    stock_count = len(today_data)
    avg_close = today_data[close_col].mean()
    
    peak_ratio = today_data['peak_signal'].sum() / stock_count * 100
    valley_ratio = today_data['valley_signal'].sum() / stock_count * 100
    trend_up_ratio = today_data['trend_up'].sum() / stock_count * 100
    ratio_median = today_data['ratio'].median()
    
    # 计算聚集度
    index_file = os.path.join(output_dir, "market_style_index.csv")
    if os.path.exists(index_file):
        hist = pd.read_csv(index_file)
        hist['date'] = pd.to_datetime(hist['date'])
        if latest_date.strftime('%Y-%m-%d') not in hist['date'].astype(str).values:
            today_row = pd.DataFrame([{
                'date': latest_date,
                '冰点指数': peak_ratio,
                '沸点指数': valley_ratio,
                'ratio_median': ratio_median,
                '量能上升占比': trend_up_ratio,
                'stock_count': stock_count,
                'avg_close': avg_close
            }])
            hist = pd.concat([hist, today_row], ignore_index=True)
    else:
        hist = pd.DataFrame([{
            'date': latest_date,
            '冰点指数': peak_ratio,
            '沸点指数': valley_ratio,
            'ratio_median': ratio_median,
            '量能上升占比': trend_up_ratio,
            'stock_count': stock_count,
            'avg_close': avg_close
        }])
    
    hist = hist.sort_values('date').reset_index(drop=True)
    hist['冰点聚集度'] = hist['冰点指数'].rolling(20, min_periods=5).mean()
    hist['沸点聚集度'] = hist['沸点指数'].rolling(20, min_periods=5).mean()
    
    latest = hist.iloc[-1]
    cold_cluster = latest['冰点聚集度'] if pd.notna(latest['冰点聚集度']) else 0
    hot_cluster = latest['沸点聚集度'] if pd.notna(latest['沸点聚集度']) else 0
    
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
        .signal-box .light {{
            font-size: 72px;
            margin-bottom: 10px;
        }}
        .signal-box .action {{
            font-size: 36px;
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
            <div class="light">{'&#128308;' if '清仓' in signal_text or '减仓' in signal_text else '&#128992;' if '等' in signal_text else '&#128994;'}</div>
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
