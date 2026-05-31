# -*- coding: utf-8 -*-
import os
import pandas as pd
import numpy as np
from glob import glob

def mema(series, n):
    alpha = 1.0 / n
    return series.ewm(alpha=alpha, adjust=False).mean()

def hhv(series, n):
    return series.rolling(window=n, min_periods=1).max()

def llv(series, n):
    return series.rolling(window=n, min_periods=1).min()

def ref(series, n):
    return series.shift(n)

def analyze_peak_trend(filepath):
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
    
    P2 = 50
    
    df['am'] = 1.0 / df[amount_col]
    df['faq'] = df['am']
    df['hhfaq'] = hhv(df['faq'], P2)
    
    # Peak signal: faq > highest of previous 50 days
    prev_hhv = hhv(ref(df['faq'], 1), P2)
    df['peak_signal'] = df['faq'] > prev_hhv
    
    # Price trends around peak
    df['price_return_20d_before'] = df[close_col] / df[close_col].shift(20) - 1
    df['price_return_10d_before'] = df[close_col] / df[close_col].shift(10) - 1
    df['price_return_5d_before'] = df[close_col] / df[close_col].shift(5) - 1
    df['price_return_5d_after'] = df[close_col].shift(-5) / df[close_col] - 1
    df['price_return_10d_after'] = df[close_col].shift(-10) / df[close_col] - 1
    df['price_return_20d_after'] = df[close_col].shift(-20) / df[close_col] - 1
    
    # HHV behavior after peak: how long does hhfaq stay flat (horizontal)?
    # After a peak, hhfaq becomes the new high and stays there until a higher value appears
    df['hhv_new_high'] = df['hhfaq'] > ref(df['hhfaq'], 1)
    df['days_since_hhv_high'] = 0
    
    # Simple forward check: after peak, how many days until next new hhfaq high?
    # We'll compute this separately for each peak
    
    return df, close_col


def main():
    data_dir = r"D:\data\data\全A股"
    output_dir = r"D:\项目\通达信指标\FA\output"
    
    all_files = glob(os.path.join(data_dir, "*.csv"))
    
    peak_records = []
    hhv_horizontal_days = []  # days hhfaq stays flat after peak
    
    for i, filepath in enumerate(all_files):
        if i % 500 == 0:
            print(f"Processing {i}/{len(all_files)}...")
        
        stock_code = os.path.basename(filepath).replace('.csv', '')
        result = analyze_peak_trend(filepath)
        if result is None:
            continue
        
        df, close_col = result
        peaks = df[df['peak_signal'] == True].copy()
        
        for idx in peaks.index:
            row = df.loc[idx]
            
            # Find how many days hhfaq stays at this new level (horizontal)
            current_hhfaq = row['hhfaq']
            horizontal_count = 0
            for j in range(idx+1, min(len(df), idx+200)):
                if df.loc[j, 'hhfaq'] == current_hhfaq:
                    horizontal_count += 1
                else:
                    break
            
            # Also check: was price in an uptrend before the peak?
            ret_20b = row['price_return_20d_before'] if pd.notna(row['price_return_20d_before']) else np.nan
            ret_10b = row['price_return_10d_before'] if pd.notna(row['price_return_10d_before']) else np.nan
            ret_5b = row['price_return_5d_before'] if pd.notna(row['price_return_5d_before']) else np.nan
            ret_5a = row['price_return_5d_after'] if pd.notna(row['price_return_5d_after']) else np.nan
            ret_10a = row['price_return_10d_after'] if pd.notna(row['price_return_10d_after']) else np.nan
            ret_20a = row['price_return_20d_after'] if pd.notna(row['price_return_20d_after']) else np.nan
            
            peak_records.append({
                'stock': stock_code,
                'date': row.iloc[0],
                'close': row[close_col],
                'faq': row['faq'],
                'hhfaq': row['hhfaq'],
                'hhv_horizontal_days': horizontal_count,
                'ret_20d_before': ret_20b,
                'ret_10d_before': ret_10b,
                'ret_5d_before': ret_5b,
                'ret_5d_after': ret_5a,
                'ret_10d_after': ret_10a,
                'ret_20d_after': ret_20a,
            })
            
            hhv_horizontal_days.append(horizontal_count)
    
    peak_df = pd.DataFrame(peak_records)
    
    # Analysis
    report_lines = []
    report_lines.append("=" * 70)
    report_lines.append("峰值信号(PEAK) 与 HHV 水平移动、股价走势关系验证报告")
    report_lines.append("=" * 70)
    report_lines.append("")
    report_lines.append("【验证目标】")
    report_lines.append("  观察：峰值信号出现时，HHV(faq,50) 水平移动，对应股价是一波上涨")
    report_lines.append("  验证：统计峰值前后的股价收益，以及HHV在新高后保持水平的天数")
    report_lines.append("")
    report_lines.append(f"【样本】总峰值信号数: {len(peak_df)}")
    report_lines.append("")
    
    # Price trend before peak
    report_lines.append("【峰值信号出现前的股价走势】")
    for col, name in [('ret_20d_before', '前20日'), ('ret_10d_before', '前10日'), ('ret_5d_before', '前5日')]:
        vals = peak_df[col].dropna() * 100
        report_lines.append(f"  {name}: 均值={vals.mean():.3f}%, 中位数={vals.median():.3f}%, 上涨比例={(vals>0).mean()*100:.1f}%")
    report_lines.append("")
    
    # Price trend after peak
    report_lines.append("【峰值信号出现后的股价走势】")
    for col, name in [('ret_5d_after', '后5日'), ('ret_10d_after', '后10日'), ('ret_20d_after', '后20日')]:
        vals = peak_df[col].dropna() * 100
        report_lines.append(f"  {name}: 均值={vals.mean():.3f}%, 中位数={vals.median():.3f}%, 上涨比例={(vals>0).mean()*100:.1f}%")
    report_lines.append("")
    
    # HHV horizontal days
    hhv_days = pd.Series(hhv_horizontal_days)
    report_lines.append("【HHV(faq,50) 在峰值后的水平持续时间】")
    report_lines.append(f"  均值: {hhv_days.mean():.1f} 天")
    report_lines.append(f"  中位数: {hhv_days.median():.1f} 天")
    report_lines.append(f"  分布: ≤5天={(hhv_days<=5).sum()/len(hhv_days)*100:.1f}%, ≤10天={(hhv_days<=10).sum()/len(hhv_days)*100:.1f}%, ≤20天={(hhv_days<=20).sum()/len(hhv_days)*100:.1f}%")
    report_lines.append("")
    
    # Key finding: when HHV stays horizontal for a while, what happens to price?
    report_lines.append("【关键验证：HHV水平移动 vs 股价走势】")
    
    # Split into short horizontal (≤5 days) vs long horizontal (>5 days)
    short_h = peak_df[peak_df['hhv_horizontal_days'] <= 5]
    long_h = peak_df[peak_df['hhv_horizontal_days'] > 5]
    
    if len(short_h) > 0 and len(long_h) > 0:
        report_lines.append(f"  HHV短期水平(≤5天) 样本: {len(short_h)}")
        report_lines.append(f"    前20日收益: 均值={short_h['ret_20d_before'].dropna().mean()*100:.3f}%, 上涨比例={(short_h['ret_20d_before'].dropna()>0).mean()*100:.1f}%")
        report_lines.append(f"    后20日收益: 均值={short_h['ret_20d_after'].dropna().mean()*100:.3f}%, 上涨比例={(short_h['ret_20d_after'].dropna()>0).mean()*100:.1f}%")
        report_lines.append("")
        report_lines.append(f"  HHV长期水平(>5天) 样本: {len(long_h)}")
        report_lines.append(f"    前20日收益: 均值={long_h['ret_20d_before'].dropna().mean()*100:.3f}%, 上涨比例={(long_h['ret_20d_before'].dropna()>0).mean()*100:.1f}%")
        report_lines.append(f"    后20日收益: 均值={long_h['ret_20d_after'].dropna().mean()*100:.3f}%, 上涨比例={(long_h['ret_20d_after'].dropna()>0).mean()*100:.1f}%")
    report_lines.append("")
    
    # Additional: check if peak happens after a price rise
    rising_before = peak_df[peak_df['ret_20d_before'].dropna() > 0]
    report_lines.append(f"【峰值信号出现在股价上涨之后的情况】")
    report_lines.append(f"  前20日上涨时出现峰值信号: {len(rising_before)} 次 ({len(rising_before)/len(peak_df)*100:.1f}%)")
    if len(rising_before) > 0:
        report_lines.append(f"    这些信号后20日收益: 均值={rising_before['ret_20d_after'].dropna().mean()*100:.3f}%")
    report_lines.append("")
    
    report_lines.append("=" * 70)
    
    report = "\n".join(report_lines)
    
    with open(os.path.join(output_dir, "peak_hhv_verification.txt"), "w", encoding="utf-8") as f:
        f.write(report)
    
    peak_df.to_csv(os.path.join(output_dir, "peak_detailed.csv"), index=False, encoding='utf-8-sig')
    
    print(report)
    print(f"\n详细数据已保存: {output_dir}/peak_detailed.csv")

if __name__ == "__main__":
    main()
