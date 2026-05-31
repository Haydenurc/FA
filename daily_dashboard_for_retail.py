# -*- coding: utf-8 -*-
"""
散户专用 - 每日市场仪表盘
输出形式极度简化：一句话 + 红绿灯 + 具体操作建议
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


def main():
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
    
    # 计算聚集度（需要历史数据）
    # 优先使用完整的 market_style_index.csv
    index_file = os.path.join(output_dir, "market_style_index.csv")
    if os.path.exists(index_file):
        hist = pd.read_csv(index_file)
        hist['date'] = pd.to_datetime(hist['date'])
        # 检查是否已有今日数据，没有则追加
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
    
    # ========== 散户决策引擎 ==========
    
    # 确定信号灯
    signal = "[黄灯]"
    action = "观望"
    position_pct = 50
    reason = "市场处于常态震荡"
    etf_advice = "持有现有仓位，暂不操作"
    cash = 100000 * (1 - position_pct / 100)
    stock_value = 100000 * (position_pct / 100)
    
    # 决策树（极度简化）
    if hot_cluster >= 10:
        if valley_ratio >= 70:
            signal = "[红灯][红灯][红灯]"
            action = "清仓/极度避险"
            position_pct = 0
            reason = "市场全面狂热，历史级顶部区域"
            etf_advice = "全部卖出ETF，持有现金或货币基金"
        else:
            signal = "[红灯]"
            action = "减仓"
            position_pct = 30
            reason = "沸点聚集，市场过热，回调风险大"
            etf_advice = "卖出大部分ETF，只留底仓"
    elif cold_cluster >= 15:
        signal = "[橙灯]"
        action = "等确认"
        position_pct = 30
        reason = "市场极度恐慌，但可能还有最后一跌"
        etf_advice = "先不买，等一根大阳线确认后再加仓"
    elif cold_cluster >= 5 and cold_cluster < 15:
        signal = "[绿灯]"
        action = "布局/加仓"
        position_pct = 70
        reason = "市场情绪冷清，处于布局窗口期"
        etf_advice = "买入沪深300ETF(510300) + 中证500ETF(510500)"
        if ratio_median <= 30:
            signal = "[绿灯][绿灯]"
            action = "重仓"
            position_pct = 85
            reason = "极度缩量+情绪冰点，反弹概率高"
            etf_advice = "重仓买入沪深300ETF，可配创业板ETF(159915)"
    elif trend_up_ratio >= 70 and hot_cluster < 10:
        signal = "[绿灯]"
        action = "持仓/追涨"
        position_pct = 80
        reason = "量能趋势全面向上，强势行情"
        etf_advice = "持仓不动，已有仓位享受上涨"
    
    # 小资金（10万）具体分配
    stock_value = int(100000 * position_pct / 100)
    cash = 100000 - stock_value
    
    # 生成极简报告
    lines = []
    lines.append("=" * 50)
    lines.append(f"[仪表盘] 今日市场状况  {latest_date.strftime('%Y-%m-%d')}")
    lines.append("=" * 50)
    lines.append("")
    lines.append(f"【信号灯】{signal}")
    lines.append(f"【建议】{action}")
    lines.append("")
    lines.append(f"[判断] {reason}")
    lines.append("")
    lines.append("【你的账户建议（10万本金）】")
    lines.append(f"  股票/ETF市值：{stock_value:,} 元 ({position_pct}%)")
    lines.append(f"  现金保留：    {cash:,} 元 ({100-position_pct}%)")
    lines.append(f"  操作：{etf_advice}")
    lines.append("")
    lines.append("【市场温度参考】")
    lines.append(f"  冰点聚集度：{cold_cluster:.1f}% {'(高)' if cold_cluster>=10 else ''}")
    lines.append(f"  沸点聚集度：{hot_cluster:.1f}% {'(高)' if hot_cluster>=10 else ''}")
    lines.append(f"  整体量能：  {'极度缩量' if ratio_median<=30 else '正常' if ratio_median<=50 else '活跃'}")
    lines.append("")
    lines.append("=" * 50)
    lines.append("免责声明：本指标仅供参考，不构成投资建议")
    lines.append("=" * 50)
    
    report = "\n".join(lines)
    
    report_file = os.path.join(output_dir, f"散户日报_{latest_date.strftime('%Y%m%d')}.txt")
    with open(report_file, "w", encoding="utf-8") as f:
        f.write(report)
    
    print(report)
    print(f"\n报告已保存: {report_file}")

if __name__ == "__main__":
    main()
