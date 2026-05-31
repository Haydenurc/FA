# -*- coding: utf-8 -*-
"""
随机选取10只股票，验证FA公式结论的稳健性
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

def analyze_single_stock(filepath):
    """分析单只股票的peak/valley信号与未来收益"""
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
    
    P, P2, LLV_PERIOD = 15, 50, 90
    
    df['faq'] = 1.0 / df[amount_col]
    df['mv'] = mema(df['faq'], P)
    df['hhfaq'] = hhv(df['faq'], P2)
    df['llfag'] = llv(df['faq'], LLV_PERIOD)
    
    prev_hhv = hhv(ref(df['faq'], 1), P2)
    prev_llv = llv(ref(df['faq'], 1), P2)
    
    df['peak_signal'] = df['faq'] > prev_hhv
    df['valley_signal'] = df['faq'] < prev_llv
    
    # 未来收益
    for d in [5, 10, 20]:
        df[f'ret_{d}d'] = df[close_col].shift(-d) / df[close_col] - 1
    
    return df[[date_col, close_col, 'peak_signal', 'valley_signal', 'ret_5d', 'ret_10d', 'ret_20d']]


def build_mini_market(stock_data_list):
    """用多只股票构建一个小市场指数"""
    all_rows = []
    for stock_code, df in stock_data_list:
        df = df.copy()
        df['stock'] = stock_code
        all_rows.append(df)
    
    combined = pd.concat(all_rows, ignore_index=True)
    date_col = combined.columns[0]
    combined[date_col] = pd.to_datetime(combined[date_col], errors='coerce')
    combined = combined.dropna(subset=[date_col])
    
    # 按日期聚合
    daily = combined.groupby(date_col).agg({
        'peak_signal': 'sum',
        'valley_signal': 'sum',
        'stock': 'count',
        combined.columns[1]: 'mean'  # close average
    }).reset_index()
    
    daily.columns = ['date', 'peak_count', 'valley_count', 'stock_count', 'avg_close']
    daily = daily.sort_values('date').reset_index(drop=True)
    
    daily['冰点指数'] = daily['peak_count'] / daily['stock_count'] * 100
    daily['沸点指数'] = daily['valley_count'] / daily['stock_count'] * 100
    
    # 聚集度
    daily['冰点聚集度'] = daily['冰点指数'].rolling(20, min_periods=5).mean()
    daily['沸点聚集度'] = daily['沸点指数'].rolling(20, min_periods=5).mean()
    daily['冰点聚集'] = daily['冰点聚集度'] >= 10
    daily['沸点聚集'] = daily['沸点聚集度'] >= 5
    
    for d in [20, 60]:
        daily[f'future_ret_{d}d'] = daily['avg_close'].shift(-d) / daily['avg_close'] - 1
    
    return daily


def main():
    data_dir = r"D:\data\data\全A股"
    output_dir = r"D:\项目\通达信指标\FA\output"
    
    all_files = glob(os.path.join(data_dir, "*.csv"))
    
    # 随机选10只（固定种子保证可重复）
    random.seed(42)
    selected_files = random.sample(all_files, 10)
    
    report = []
    report.append("=" * 70)
    report.append("10只随机股票验证 FA 公式结论")
    report.append("=" * 70)
    report.append("")
    
    stock_data_list = []
    
    # ===== 第一部分：单只个股验证 =====
    report.append("【第一部分：单只个股信号验证】")
    report.append("")
    
    all_peak_rets = {5: [], 10: [], 20: []}
    all_valley_rets = {5: [], 10: [], 20: []}
    
    for filepath in selected_files:
        stock_code = os.path.basename(filepath).replace('.csv', '')
        df = analyze_single_stock(filepath)
        if df is None:
            continue
        
        stock_data_list.append((stock_code, df))
        
        peaks = df[df['peak_signal'] == True]
        valleys = df[df['valley_signal'] == True]
        
        report.append(f"--- {stock_code} ---")
        report.append(f"  数据天数: {len(df)}, Peak: {len(peaks)}次, Valley: {len(valleys)}次")
        
        for d in [5, 10, 20]:
            col = f'ret_{d}d'
            if len(peaks) > 0:
                p_rets = peaks[col].dropna() * 100
                report.append(f"  Peak后{d:2d}日: 均值={p_rets.mean():+.2f}%, 胜率={(p_rets>0).mean()*100:.0f}% (n={len(p_rets)})")
                all_peak_rets[d].extend(p_rets.tolist())
            if len(valleys) > 0:
                v_rets = valleys[col].dropna() * 100
                report.append(f"  Valley后{d:2d}日: 均值={v_rets.mean():+.2f}%, 胜率={(v_rets>0).mean()*100:.0f}% (n={len(v_rets)})")
                all_valley_rets[d].extend(v_rets.tolist())
        report.append("")
    
    # 汇总10只个股
    report.append("--- 10只个股汇总 ---")
    for d in [5, 10, 20]:
        p_arr = np.array(all_peak_rets[d])
        v_arr = np.array(all_valley_rets[d])
        report.append(f"Peak后{d:2d}日汇总: 均值={p_arr.mean():+.2f}%, 中位数={np.median(p_arr):+.2f}%, 胜率={(p_arr>0).mean()*100:.0f}% (n={len(p_arr)})")
        report.append(f"Valley后{d:2d}日汇总: 均值={v_arr.mean():+.2f}%, 中位数={np.median(v_arr):+.2f}%, 胜率={(v_arr>0).mean()*100:.0f}% (n={len(v_arr)})")
        report.append("")
    
    # ===== 第二部分：小市场指数验证聚集效应 =====
    report.append("【第二部分：10只股构建小市场 - 聚集效应验证】")
    report.append("")
    
    mini = build_mini_market(stock_data_list)
    report.append(f"小市场交易日: {len(mini)} 天")
    report.append(f"日期范围: {mini['date'].min().date()} ~ {mini['date'].max().date()}")
    report.append("")
    
    # 聚集状态统计
    cold_mask = mini['冰点聚集']
    hot_mask = mini['沸点聚集']
    neither = (~cold_mask) & (~hot_mask)
    
    report.append(f"冰点聚集期: {cold_mask.sum()} 天 ({cold_mask.sum()/len(mini)*100:.1f}%)")
    report.append(f"沸点聚集期: {hot_mask.sum()} 天 ({hot_mask.sum()/len(mini)*100:.1f}%)")
    report.append(f"常态期: {neither.sum()} 天")
    report.append("")
    
    # 各状态未来收益
    for state_name, mask in [("冰点聚集", cold_mask), ("沸点聚集", hot_mask), ("常态", neither)]:
        report.append(f"--- {state_name} ---")
        for d in [20, 60]:
            col = f'future_ret_{d}d'
            vals = mini.loc[mask, col].dropna() * 100
            if len(vals) > 0:
                report.append(f"  未来{d:2d}日: 均值={vals.mean():+.2f}%, 中位数={vals.median():+.2f}%, 胜率={(vals>0).mean()*100:.0f}% (n={len(vals)})")
        report.append("")
    
    # 聚集度分级
    report.append("【冰点聚集度分级 vs 未来60日收益】")
    for thresh in [5, 8, 10, 12, 15]:
        mask = mini['冰点聚集度'] >= thresh
        vals = mini.loc[mask, 'future_ret_60d'].dropna() * 100
        if len(vals) > 0:
            report.append(f"  聚集度≥{thresh:2d}%: {len(vals):3d}天, 60日收益={vals.mean():+.2f}%, 胜率={(vals>0).mean()*100:.0f}%")
    report.append("")
    
    report.append("【沸点聚集度分级 vs 未来60日收益】")
    for thresh in [3, 5, 8, 10, 15]:
        mask = mini['沸点聚集度'] >= thresh
        vals = mini.loc[mask, 'future_ret_60d'].dropna() * 100
        if len(vals) > 0:
            report.append(f"  聚集度≥{thresh:2d}%: {len(vals):3d}天, 60日收益={vals.mean():+.2f}%, 胜率={(vals>0).mean()*100:.0f}%")
    report.append("")
    
    # ===== 第三部分：与全市场结论对比 =====
    report.append("【第三部分：与全市场结论对比】")
    report.append("")
    report.append("结论                           | 全市场(5121只)      | 小市场(10只随机)")
    report.append("-" * 70)
    
    # 全市场数据（硬编码之前的结果）
    full_peak_20 = +1.58
    full_valley_20 = +1.30  # 沸点聚集
    full_cold_60 = +1.95
    full_hot_60 = +0.58
    
    # 小市场数据
    if cold_mask.sum() > 0:
        mini_cold_20 = mini.loc[cold_mask, 'future_ret_20d'].dropna().mean() * 100
        mini_cold_60 = mini.loc[cold_mask, 'future_ret_60d'].dropna().mean() * 100
    else:
        mini_cold_20 = np.nan
        mini_cold_60 = np.nan
    
    if hot_mask.sum() > 0:
        mini_hot_20 = mini.loc[hot_mask, 'future_ret_20d'].dropna().mean() * 100
        mini_hot_60 = mini.loc[hot_mask, 'future_ret_60d'].dropna().mean() * 100
    else:
        mini_hot_20 = np.nan
        mini_hot_60 = np.nan
    
    p_arr = np.array(all_peak_rets[20])
    v_arr = np.array(all_valley_rets[20])
    
    report.append(f"Peak信号后20日收益              | +0.52%              | {p_arr.mean():+.2f}%")
    report.append(f"冰点聚集后20日收益              | +1.58%              | {mini_cold_20:+.2f}%")
    report.append(f"冰点聚集后60日收益              | +1.95%              | {mini_cold_60:+.2f}%")
    report.append(f"沸点聚集后20日收益              | +1.30%              | {mini_hot_20:+.2f}%")
    report.append(f"沸点聚集后60日收益              | +0.58%              | {mini_hot_60:+.2f}%")
    report.append("")
    
    report.append("=" * 70)
    
    # 保存
    report_text = "\n".join(report)
    with open(os.path.join(output_dir, "verify_10stocks_report.txt"), "w", encoding="utf-8") as f:
        f.write(report_text)
    
    # 保存小市场数据
    mini.to_csv(os.path.join(output_dir, "mini_market_10stocks.csv"), index=False, encoding='utf-8-sig')
    
    print(report_text)
    print(f"\n报告已保存: {output_dir}/verify_10stocks_report.txt")
    print(f"小市场数据: {output_dir}/mini_market_10stocks.csv")


if __name__ == "__main__":
    main()
