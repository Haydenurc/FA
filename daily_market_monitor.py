# -*- coding: utf-8 -*-
"""
通达信 FA.txt 公式改造 - 每日市场监控脚本
用法: python daily_market_monitor.py
输出: 当日市场温度报告 + 历史数据追加
"""
import os
import sys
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
    
    P, P2, LLV_PERIOD = 15, 50, 90
    
    df['faq'] = 1.0 / df[amount_col]
    df['mv'] = mema(df['faq'], P)
    df['hhfaq'] = hhv(df['faq'], P2)
    df['llfag'] = llv(df['faq'], LLV_PERIOD)
    
    prev_hhv = hhv(ref(df['faq'], 1), P2)
    prev_llv = llv(ref(df['faq'], 1), P2)
    
    df['peak_signal'] = df['faq'] > prev_hhv
    df['valley_signal'] = df['faq'] < prev_llv
    df['trend_up'] = df['mv'] > ref(df['mv'], 1)
    df['trend_down'] = df['mv'] < ref(df['mv'], 1)
    df['ratio'] = df['faq'] / hhv(df['faq'], 200) * 100
    
    # 只返回最新一行
    latest = df.iloc[[-1]].copy()
    latest['close_col_name'] = close_col
    return latest[[date_col, close_col, 'peak_signal', 'valley_signal',
                   'trend_up', 'trend_down', 'ratio', 'faq', 'mv']]


def main():
    data_dir = r"D:\data\data\全A股"
    output_dir = r"D:\项目\通达信指标\FA\output"
    os.makedirs(output_dir, exist_ok=True)
    
    history_file = os.path.join(output_dir, "market_style_history.csv")
    
    all_files = glob(os.path.join(data_dir, "*.csv"))
    print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] 扫描 {len(all_files)} 只股票...")
    
    all_latest = []
    for i, filepath in enumerate(all_files):
        if i % 1000 == 0:
            print(f"  处理中... {i}/{len(all_files)}")
        result = analyze_stock(filepath)
        if result is not None:
            all_latest.append(result)
    
    combined = pd.concat(all_latest, ignore_index=True)
    date_col = combined.columns[0]
    combined[date_col] = pd.to_datetime(combined[date_col], errors='coerce')
    combined = combined.dropna(subset=[date_col])
    
    # 取最新日期
    latest_date = combined[date_col].max()
    today_data = combined[combined[date_col] == latest_date]
    
    actual_close_col = today_data.columns[1]
    
    # 计算市场指标
    peak_count = today_data['peak_signal'].sum()
    valley_count = today_data['valley_signal'].sum()
    trend_up_count = today_data['trend_up'].sum()
    trend_down_count = today_data['trend_down'].sum()
    ratio_median = today_data['ratio'].median()
    stock_count = len(today_data)
    avg_close = today_data[actual_close_col].mean()
    
    冰点指数 = peak_count / stock_count * 100
    沸点指数 = valley_count / stock_count * 100
    量能上升占比 = trend_up_count / stock_count * 100
    量能下降占比 = trend_down_count / stock_count * 100
    
    # 判断市场状态
    signals = []
    if 沸点指数 >= 70:
        signals.append("[沸][沸][沸] 极端沸点（历史级狂热）")
    elif 沸点指数 >= 8:
        signals.append("[沸] 沸点显著（强势行情）")
    
    if 冰点指数 >= 30:
        signals.append("[冰][冰][冰] 极端冰点（历史级恐慌）")
    elif 冰点指数 >= 15:
        signals.append("[冰] 冰点显著（情绪冰点）")
    
    if ratio_median <= 30:
        signals.append("[缩] 整体极度缩量")
    elif ratio_median <= 50:
        signals.append("[缩] 整体明显缩量")
    
    if 量能上升占比 >= 70:
        signals.append("[涨][涨][涨] 量能趋势全面向上")
    elif 量能上升占比 >= 50:
        signals.append("[涨] 量能趋势偏多")
    
    if not signals:
        signals.append("➖ 中性震荡")
    
    # 生成报告
    report_lines = []
    report_lines.append("=" * 60)
    report_lines.append(f"通达信 FA 市场监控日报 - {latest_date.strftime('%Y-%m-%d')}")
    report_lines.append("=" * 60)
    report_lines.append("")
    report_lines.append("【市场温度】")
    report_lines.append(f"  监控股票数: {stock_count}")
    report_lines.append(f"  等权平均价: {avg_close:.4f}")
    report_lines.append("")
    report_lines.append("【核心指标】")
    report_lines.append(f"  冰点指数 (地量占比): {冰点指数:.2f}%")
    report_lines.append(f"  沸点指数 (天量占比): {沸点指数:.2f}%")
    report_lines.append(f"  比值中位数: {ratio_median:.2f}")
    report_lines.append(f"  量能上升占比: {量能上升占比:.2f}%")
    report_lines.append(f"  量能下降占比: {量能下降占比:.2f}%")
    report_lines.append("")
    report_lines.append("【信号判断】")
    for s in signals:
        report_lines.append(f"  {s}")
    report_lines.append("")
    
    # 操作建议
    report_lines.append("【参考建议】")
    if 沸点指数 >= 70:
        report_lines.append("  [!] 市场进入全面狂热状态，短期回调风险加大")
    elif 沸点指数 >= 8:
        report_lines.append("  [OK] 市场资金活跃，趋势行情延续概率高")
    
    if 冰点指数 >= 15 and 沸点指数 < 5:
        report_lines.append("  [冰] 市场极度冷清，关注左侧反弹机会")
    elif 冰点指数 >= 30:
        report_lines.append("  [冰][冰] 历史级冰点，大级别底部概率高")
    
    if 量能上升占比 >= 70:
        report_lines.append("  [涨] 量能趋势全面向上，强势确认")
    
    if ratio_median <= 30 and 沸点指数 < 3:
        report_lines.append("  [等] 整体缩量低迷，等待放量信号")
    
    report_lines.append("")
    report_lines.append("=" * 60)
    
    report_text = "\n".join(report_lines)
    
    # 保存日报
    report_file = os.path.join(output_dir, f"daily_report_{latest_date.strftime('%Y%m%d')}.txt")
    with open(report_file, "w", encoding="utf-8") as f:
        f.write(report_text)
    
    # 追加历史数据
    history_row = pd.DataFrame([{
        'date': latest_date.strftime('%Y-%m-%d'),
        'stock_count': stock_count,
        'avg_close': avg_close,
        '冰点指数': 冰点指数,
        '沸点指数': 沸点指数,
        'ratio_median': ratio_median,
        '量能上升占比': 量能上升占比,
        '量能下降占比': 量能下降占比,
    }])
    
    if os.path.exists(history_file):
        history_df = pd.read_csv(history_file)
        # 去重：如果已有该日期，先删除旧记录
        history_df = history_df[history_df['date'] != latest_date.strftime('%Y-%m-%d')]
        history_df = pd.concat([history_df, history_row], ignore_index=True)
    else:
        history_df = history_row
    
    history_df = history_df.sort_values('date').reset_index(drop=True)
    history_df.to_csv(history_file, index=False, encoding='utf-8-sig')
    
    print(report_text)
    print(f"\n日报已保存: {report_file}")
    print(f"历史数据已更新: {history_file}")

if __name__ == "__main__":
    main()
