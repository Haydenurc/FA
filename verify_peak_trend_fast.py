# -*- coding: utf-8 -*-
import os
import pandas as pd
import numpy as np
from glob import glob

def mema(series, n):
    return series.ewm(alpha=1.0/n, adjust=False).mean()

def hhv(series, n):
    return series.rolling(window=n, min_periods=1).max()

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
    
    close_col = df.columns[4] if len(df.columns) > 4 else df.columns[3]
    amount_col = df.columns[6] if len(df.columns) > 6 else None
    if amount_col is None:
        return None
    
    df[close_col] = pd.to_numeric(df[close_col], errors='coerce')
    df[amount_col] = pd.to_numeric(df[amount_col], errors='coerce')
    df = df.dropna(subset=[close_col, amount_col])
    
    if len(df) < 100:
        return None
    
    P2 = 50
    df['faq'] = 1.0 / df[amount_col]
    df['hhfaq'] = hhv(df['faq'], P2)
    df['peak_signal'] = df['faq'] > hhv(ref(df['faq'], 1), P2)
    
    # Compute horizontal days for ALL rows at once
    # Find next row where hhfaq changes
    hhfaq_arr = df['hhfaq'].values
    n = len(df)
    next_change = np.zeros(n, dtype=int)
    
    # Reverse scan to find next change index
    next_idx = n
    for i in range(n-1, -1, -1):
        if i < n-1 and hhfaq_arr[i] != hhfaq_arr[i+1]:
            next_idx = i+1
        next_change[i] = next_idx
    
    df['hhv_horizontal_days'] = next_change - np.arange(n) - 1
    
    # Price returns
    close_vals = df[close_col].values
    for d in [5, 10, 20]:
        df[f'ret_{d}d_before'] = np.nan
        df[f'ret_{d}d_after'] = np.nan
        if len(df) > d:
            df.loc[df.index[d:], f'ret_{d}d_before'] = close_vals[d:] / close_vals[:-d] - 1
            df.loc[df.index[:-d], f'ret_{d}d_after'] = close_vals[d:] / close_vals[:-d] - 1
    
    peaks = df[df['peak_signal']].copy()
    if len(peaks) == 0:
        return None
    
    stock_code = os.path.basename(filepath).replace('.csv', '')
    peaks['stock'] = stock_code
    
    return peaks[[peaks.columns[0], close_col, 'faq', 'hhfaq', 'hhv_horizontal_days',
                  'ret_20d_before', 'ret_10d_before', 'ret_5d_before',
                  'ret_5d_after', 'ret_10d_after', 'ret_20d_after', 'stock']]


def main():
    data_dir = r"D:\data\data\全A股"
    output_dir = r"D:\项目\通达信指标\FA\output"
    
    all_files = glob(os.path.join(data_dir, "*.csv"))
    print(f"Total files: {len(all_files)}")
    
    all_peaks = []
    for i, filepath in enumerate(all_files):
        if i % 1000 == 0:
            print(f"Processing {i}...")
        result = analyze_stock(filepath)
        if result is not None:
            all_peaks.append(result)
    
    peak_df = pd.concat(all_peaks, ignore_index=True)
    print(f"Total peaks: {len(peak_df)}")
    
    # Analysis
    report = []
    report.append("=" * 70)
    report.append("峰值信号(PEAK) 与 HHV 水平移动、股价走势关系验证报告")
    report.append("=" * 70)
    report.append("")
    report.append("【验证目标】")
    report.append("  观察：峰值信号出现时，HHV(faq,50) 水平移动，对应股价是一波上涨")
    report.append("  验证：统计峰值前后的股价收益，以及HHV在新高后保持水平的天数")
    report.append("")
    report.append(f"【样本】总峰值信号数: {len(peak_df)}")
    report.append("")
    
    # Price trend before peak
    report.append("【峰值信号出现前的股价走势】")
    for col, name in [('ret_20d_before', '前20日'), ('ret_10d_before', '前10日'), ('ret_5d_before', '前5日')]:
        vals = peak_df[col].dropna() * 100
        report.append(f"  {name}: 均值={vals.mean():.3f}%, 中位数={vals.median():.3f}%, 上涨比例={(vals>0).mean()*100:.1f}%")
    report.append("")
    
    # Price trend after peak
    report.append("【峰值信号出现后的股价走势】")
    for col, name in [('ret_5d_after', '后5日'), ('ret_10d_after', '后10日'), ('ret_20d_after', '后20日')]:
        vals = peak_df[col].dropna() * 100
        report.append(f"  {name}: 均值={vals.mean():.3f}%, 中位数={vals.median():.3f}%, 上涨比例={(vals>0).mean()*100:.1f}%")
    report.append("")
    
    # HHV horizontal days
    hhv_days = peak_df['hhv_horizontal_days'].dropna()
    report.append("【HHV(faq,50) 在峰值后的水平持续时间】")
    report.append(f"  均值: {hhv_days.mean():.1f} 天")
    report.append(f"  中位数: {hhv_days.median():.1f} 天")
    report.append(f"  ≤5天: {(hhv_days<=5).sum()/len(hhv_days)*100:.1f}%")
    report.append(f"  ≤10天: {(hhv_days<=10).sum()/len(hhv_days)*100:.1f}%")
    report.append(f"  ≤20天: {(hhv_days<=20).sum()/len(hhv_days)*100:.1f}%")
    report.append("")
    
    # Key: HHV horizontal vs price
    report.append("【关键验证：HHV水平移动 vs 股价走势】")
    
    short_h = peak_df[peak_df['hhv_horizontal_days'] <= 5]
    long_h = peak_df[peak_df['hhv_horizontal_days'] > 5]
    
    if len(short_h) > 0 and len(long_h) > 0:
        report.append(f"  HHV短期水平(≤5天) 样本: {len(short_h)}")
        report.append(f"    前20日收益: 均值={short_h['ret_20d_before'].dropna().mean()*100:.3f}%, 上涨比例={(short_h['ret_20d_before'].dropna()>0).mean()*100:.1f}%")
        report.append(f"    后20日收益: 均值={short_h['ret_20d_after'].dropna().mean()*100:.3f}%, 上涨比例={(short_h['ret_20d_after'].dropna()>0).mean()*100:.1f}%")
        report.append("")
        report.append(f"  HHV长期水平(>5天) 样本: {len(long_h)}")
        report.append(f"    前20日收益: 均值={long_h['ret_20d_before'].dropna().mean()*100:.3f}%, 上涨比例={(long_h['ret_20d_before'].dropna()>0).mean()*100:.1f}%")
        report.append(f"    后20日收益: 均值={long_h['ret_20d_after'].dropna().mean()*100:.3f}%, 上涨比例={(long_h['ret_20d_after'].dropna()>0).mean()*100:.1f}%")
    report.append("")
    
    # Peak after price rise
    rising_before = peak_df[peak_df['ret_20d_before'] > 0]
    report.append(f"【峰值信号出现在股价上涨之后的情况】")
    report.append(f"  前20日上涨时出现峰值: {len(rising_before)} 次 ({len(rising_before)/len(peak_df)*100:.1f}%)")
    if len(rising_before) > 0:
        report.append(f"    这些信号后20日收益: 均值={rising_before['ret_20d_after'].dropna().mean()*100:.3f}%")
    report.append("")
    
    # Specific check: user's observation
    report.append("【对目测观察的量化验证】")
    report.append("  观察: '每个峰值出现，HHV水平方向移动，对应股价是一波上涨'")
    
    # When HHV moves horizontally for a while (>5 days), check pre-peak price
    long_h_rising = long_h[long_h['ret_10d_before'] > 0]
    report.append(f"  HHV水平>5天且前10日上涨: {len(long_h_rising)} 次 ({len(long_h_rising)/len(peak_df)*100:.1f}%)")
    if len(long_h_rising) > 0:
        report.append(f"    前20日平均收益: {long_h_rising['ret_20d_before'].dropna().mean()*100:.3f}%")
    
    report.append("")
    report.append("=" * 70)
    
    report_text = "\n".join(report)
    
    with open(os.path.join(output_dir, "peak_hhv_verification.txt"), "w", encoding="utf-8") as f:
        f.write(report_text)
    
    peak_df.to_csv(os.path.join(output_dir, "peak_detailed.csv"), index=False, encoding='utf-8-sig')
    
    print(report_text)
    print(f"\n保存至: {output_dir}/peak_hhv_verification.txt")

if __name__ == "__main__":
    main()
