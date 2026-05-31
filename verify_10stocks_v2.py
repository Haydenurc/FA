# -*- coding: utf-8 -*-
"""
验证：不同样本量的市场指标稳健性
对比 10只 / 100只 / 500只 / 全部5121只 的结果差异
"""
import os
import random
import pandas as pd
import numpy as np
from glob import glob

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
    
    if len(df) < 100:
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
    
    if len(df) < 100:
        return None
    
    P, P2 = 15, 50
    df['faq'] = 1.0 / df[amount_col]
    df['mv'] = mema(df['faq'], P)
    
    prev_hhv = hhv(ref(df['faq'], 1), P2)
    prev_llv = llv(ref(df['faq'], 1), P2)
    
    df['peak_signal'] = df['faq'] > prev_hhv
    df['valley_signal'] = df['faq'] < prev_llv
    df['trend_up'] = df['mv'] > ref(df['mv'], 1)
    
    return df[[date_col, close_col, 'peak_signal', 'valley_signal', 'trend_up']]


def build_market(stock_data_list):
    all_rows = []
    for stock_code, df in stock_data_list:
        df = df.copy()
        df['stock'] = stock_code
        all_rows.append(df)
    
    combined = pd.concat(all_rows, ignore_index=True)
    date_col = combined.columns[0]
    combined[date_col] = pd.to_datetime(combined[date_col], errors='coerce')
    combined = combined.dropna(subset=[date_col])
    
    daily = combined.groupby(date_col).agg({
        'peak_signal': 'sum',
        'valley_signal': 'sum',
        'trend_up': 'sum',
        'stock': 'count',
        combined.columns[1]: 'mean'
    }).reset_index()
    
    daily.columns = ['date', 'peak_count', 'valley_count', 'trend_up_count', 'stock_count', 'avg_close']
    daily = daily.sort_values('date').reset_index(drop=True)
    
    daily['冰点指数'] = daily['peak_count'] / daily['stock_count'] * 100
    daily['沸点指数'] = daily['valley_count'] / daily['stock_count'] * 100
    daily['冰点聚集度'] = daily['冰点指数'].rolling(20, min_periods=5).mean()
    daily['沸点聚集度'] = daily['沸点指数'].rolling(20, min_periods=5).mean()
    daily['冰点聚集'] = daily['冰点聚集度'] >= 10
    daily['沸点聚集'] = daily['沸点聚集度'] >= 5
    
    for d in [20, 60]:
        daily[f'future_ret_{d}d'] = daily['avg_close'].shift(-d) / daily['avg_close'] - 1
    
    return daily


def evaluate_market(daily, label):
    results = {'label': label, 'n_stocks': daily['stock_count'].max()}
    
    for state, mask in [('cold', daily['冰点聚集']), ('hot', daily['沸点聚集'])]:
        for d in [20, 60]:
            col = f'future_ret_{d}d'
            vals = daily.loc[mask, col].dropna() * 100
            if len(vals) > 0:
                results[f'{state}_{d}d_mean'] = vals.mean()
                results[f'{state}_{d}d_win'] = (vals > 0).mean() * 100
                results[f'{state}_{d}d_n'] = len(vals)
            else:
                results[f'{state}_{d}d_mean'] = np.nan
                results[f'{state}_{d}d_win'] = np.nan
                results[f'{state}_{d}d_n'] = 0
    
    # 分级分析
    for thresh in [5, 10, 15]:
        mask = daily['冰点聚集度'] >= thresh
        vals = daily.loc[mask, 'future_ret_60d'].dropna() * 100
        if len(vals) > 0:
            results[f'cold_t{thresh}_mean'] = vals.mean()
            results[f'cold_t{thresh}_win'] = (vals > 0).mean() * 100
        else:
            results[f'cold_t{thresh}_mean'] = np.nan
            results[f'cold_t{thresh}_win'] = np.nan
    
    for thresh in [5, 10]:
        mask = daily['沸点聚集度'] >= thresh
        vals = daily.loc[mask, 'future_ret_60d'].dropna() * 100
        if len(vals) > 0:
            results[f'hot_t{thresh}_mean'] = vals.mean()
            results[f'hot_t{thresh}_win'] = (vals > 0).mean() * 100
        else:
            results[f'hot_t{thresh}_mean'] = np.nan
            results[f'hot_t{thresh}_win'] = np.nan
    
    return results


def main():
    data_dir = r"D:\data\data\全A股"
    output_dir = r"D:\项目\通达信指标\FA\output"
    
    all_files = glob(os.path.join(data_dir, "*.csv"))
    print(f"总股票数: {len(all_files)}")
    
    # 预加载所有数据
    all_data = []
    for filepath in all_files:
        stock_code = os.path.basename(filepath).replace('.csv', '')
        df = analyze_stock(filepath)
        if df is not None:
            all_data.append((stock_code, df))
    
    print(f"有效股票: {len(all_data)}")
    
    # 随机种子
    random.seed(42)
    
    # 测试不同样本量
    sample_sizes = [10, 50, 100, 500, len(all_data)]
    all_results = []
    
    for n in sample_sizes:
        if n == len(all_data):
            selected = all_data
            label = f"全部{n}只"
        else:
            selected = random.sample(all_data, n)
            label = f"随机{n}只"
        
        daily = build_market(selected)
        result = evaluate_market(daily, label)
        all_results.append(result)
        print(f"{label}: 交易日{len(daily)}, 最多{result['n_stocks']}只同时交易")
    
    # 输出对比表
    report = []
    report.append("=" * 90)
    report.append("不同样本量的市场指标稳健性验证")
    report.append("=" * 90)
    report.append("")
    
    report.append("【结论1：冰点聚集后20日收益】")
    report.append(f"{'样本':<12} {'冰点20日':>10} {'胜率':>8} {'n':>6} | {'冰点60日':>10} {'胜率':>8} {'n':>6}")
    report.append("-" * 80)
    for r in all_results:
        report.append(f"{r['label']:<12} {r['cold_20d_mean']:>+10.2f}% {r['cold_20d_win']:>7.1f}% {r['cold_20d_n']:>6} | {r['cold_60d_mean']:>+10.2f}% {r['cold_60d_win']:>7.1f}% {r['cold_60d_n']:>6}")
    report.append("")
    
    report.append("【结论2：沸点聚集后20日收益】")
    report.append(f"{'样本':<12} {'沸点20日':>10} {'胜率':>8} {'n':>6} | {'沸点60日':>10} {'胜率':>8} {'n':>6}")
    report.append("-" * 80)
    for r in all_results:
        report.append(f"{r['label']:<12} {r['hot_20d_mean']:>+10.2f}% {r['hot_20d_win']:>7.1f}% {r['hot_20d_n']:>6} | {r['hot_60d_mean']:>+10.2f}% {r['hot_60d_win']:>7.1f}% {r['hot_60d_n']:>6}")
    report.append("")
    
    report.append("【结论3：冰点聚集度分级 - 未来60日收益】")
    report.append(f"{'样本':<12} {'≥5%':>12} {'≥10%':>12} {'≥15%':>12}")
    report.append("-" * 60)
    for r in all_results:
        report.append(f"{r['label']:<12} {r['cold_t5_mean']:>+10.2f}% {r['cold_t10_mean']:>+10.2f}% {r['cold_t15_mean']:>+10.2f}%")
    report.append("")
    
    report.append("【结论4：沸点聚集度分级 - 未来60日收益】")
    report.append(f"{'样本':<12} {'≥5%':>12} {'≥10%':>12}")
    report.append("-" * 45)
    for r in all_results:
        report.append(f"{r['label']:<12} {r['hot_t5_mean']:>+10.2f}% {r['hot_t10_mean']:>+10.2f}%")
    report.append("")
    
    report.append("=" * 90)
    
    report_text = "\n".join(report)
    with open(os.path.join(output_dir, "sample_size_robustness.txt"), "w", encoding="utf-8") as f:
        f.write(report_text)
    
    print(report_text)

if __name__ == "__main__":
    main()
