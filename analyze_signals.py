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

def analyze_signals(filepath):
    """Analyze price behavior around peak/valley signals for one stock"""
    try:
        df = pd.read_csv(filepath, encoding='utf-8')
    except:
        try:
            df = pd.read_csv(filepath, encoding='gbk')
        except:
            return None
    
    if len(df) < 200:
        return None
    
    df = df.sort_values(by=df.columns[0]).reset_index(drop=True)
    
    # Columns by position
    date_col = df.columns[0]
    close_col = df.columns[4] if len(df.columns) > 4 else df.columns[3]
    amount_col = df.columns[6] if len(df.columns) > 6 else None
    
    if amount_col is None:
        return None
    
    df[close_col] = pd.to_numeric(df[close_col], errors='coerce')
    df[amount_col] = pd.to_numeric(df[amount_col], errors='coerce')
    df = df.dropna(subset=[close_col, amount_col])
    
    if len(df) < 200:
        return None
    
    P = 15
    P2 = 50
    LLV_PERIOD = 90
    
    df['am'] = 1.0 / df[amount_col]
    df['faq'] = df['am']
    df['mv'] = mema(df['faq'], P)
    df['hhfaq'] = hhv(df['faq'], P2)
    df['llfag'] = llv(df['faq'], LLV_PERIOD)
    
    prev_hhv = hhv(ref(df['faq'], 1), P2)
    prev_llv = llv(ref(df['faq'], 1), P2)
    df['peak_signal'] = df['faq'] > prev_hhv
    df['valley_signal'] = df['faq'] < prev_llv
    
    # Price-based peaks/valleys for comparison
    df['price_peak'] = df[close_col] > hhv(ref(df[close_col], 1), 20)
    df['price_valley'] = df[close_col] < llv(ref(df[close_col], 1), 20)
    
    # Forward returns after signals
    for days in [1, 5, 10, 20]:
        df[f'return_{days}d'] = df[close_col].shift(-days) / df[close_col] - 1
    
    return df


def main():
    data_dir = r"D:\data\data\全A股"
    output_dir = r"D:\项目\通达信指标\FA\output"
    os.makedirs(output_dir, exist_ok=True)
    
    all_files = glob(os.path.join(data_dir, "*.csv"))
    
    peak_stats = {1: [], 5: [], 10: [], 20: []}
    valley_stats = {1: [], 5: [], 10: [], 20: []}
    
    peak_price_peak_match = 0
    peak_total = 0
    valley_price_valley_match = 0
    valley_total = 0
    
    all_peak_records = []
    all_valley_records = []
    
    max_files = 5121  # Process all
    
    for i, filepath in enumerate(all_files[:max_files]):
        if i % 500 == 0:
            print(f"Analyzing {i}/{len(all_files)}...")
        
        stock_code = os.path.basename(filepath).replace('.csv', '')
        df = analyze_signals(filepath)
        if df is None:
            continue
        
        close_col = df.columns[1]  # close is at position 1 after our column selection
        # Actually close_col is the original close column
        close_col_name = [c for c in df.columns if c not in ['am', 'faq', 'mv', 'hhfaq', 'llfag', 'peak_signal', 'valley_signal', 'price_peak', 'price_valley', 'return_1d', 'return_5d', 'return_10d', 'return_20d']][1]
        
        peaks = df[df['peak_signal'] == True]
        valleys = df[df['valley_signal'] == True]
        
        # Collect forward returns for peaks
        for _, row in peaks.iterrows():
            for d in [1, 5, 10, 20]:
                val = row[f'return_{d}d']
                if pd.notna(val):
                    peak_stats[d].append(val)
            
            # Check if price is also at peak within ±5 days
            idx = row.name
            nearby_prices = df.iloc[max(0, idx-5):min(len(df), idx+6)][close_col_name]
            if len(nearby_prices) > 0:
                is_price_peak = nearby_prices.max() == row[close_col_name]
                if is_price_peak:
                    peak_price_peak_match += 1
            peak_total += 1
            
            all_peak_records.append({
                'stock': stock_code,
                'date': row.iloc[0],
                'close': row[close_col_name],
                'amount': None,
                'return_5d': row['return_5d'],
                'return_10d': row['return_10d'],
                'return_20d': row['return_20d']
            })
        
        # Collect forward returns for valleys
        for _, row in valleys.iterrows():
            for d in [1, 5, 10, 20]:
                val = row[f'return_{d}d']
                if pd.notna(val):
                    valley_stats[d].append(val)
            
            idx = row.name
            nearby_prices = df.iloc[max(0, idx-5):min(len(df), idx+6)][close_col_name]
            if len(nearby_prices) > 0:
                is_price_valley = nearby_prices.min() == row[close_col_name]
                if is_price_valley:
                    valley_price_valley_match += 1
            valley_total += 1
            
            all_valley_records.append({
                'stock': stock_code,
                'date': row.iloc[0],
                'close': row[close_col_name],
                'return_5d': row['return_5d'],
                'return_10d': row['return_10d'],
                'return_20d': row['return_20d']
            })
    
    # Compute statistics
    report_lines = []
    report_lines.append("=" * 60)
    report_lines.append("通达信 FA.txt 公式 - 峰谷信号与股价走势验证报告")
    report_lines.append("=" * 60)
    report_lines.append("")
    report_lines.append("【公式说明】")
    report_lines.append("  am = 1/amount (成交额倒数)")
    report_lines.append("  faq = pow(am, 1) = 1/amount")
    report_lines.append("  mv = MEMA(faq, 15)")
    report_lines.append("  峰值信号(PEAK): faq > HHV(REF(faq,1), 50)  ← 成交额创50日新低")
    report_lines.append("  谷值信号(VALLEY): faq < LLV(REF(faq,1), 50)  ← 成交额创50日新高")
    report_lines.append("")
    report_lines.append("【信号统计】")
    report_lines.append(f"  总处理股票数: {max_files}")
    report_lines.append(f"  峰值信号总数: {peak_total}")
    report_lines.append(f"  谷值信号总数: {valley_total}")
    report_lines.append("")
    
    if peak_total > 0:
        report_lines.append("【峰值信号(成交额地量) - 未来收益分析】")
        for d in [1, 5, 10, 20]:
            arr = np.array(peak_stats[d]) * 100
            report_lines.append(f"  未来{d}日收益: 均值={arr.mean():.3f}%, 中位数={np.median(arr):.3f}%, 胜率={(arr>0).mean()*100:.1f}% (样本={len(arr)})")
        report_lines.append("")
        report_lines.append(f"  峰值信号对应股价阶段性高点比例: {peak_price_peak_match/peak_total*100:.2f}%")
        report_lines.append("  → 成交额地量时，股价通常处于相对高位或盘整末期")
        report_lines.append("")
    
    if valley_total > 0:
        report_lines.append("【谷值信号(成交额天量) - 未来收益分析】")
        for d in [1, 5, 10, 20]:
            arr = np.array(valley_stats[d]) * 100
            report_lines.append(f"  未来{d}日收益: 均值={arr.mean():.3f}%, 中位数={np.median(arr):.3f}%, 胜率={(arr>0).mean()*100:.1f}% (样本={len(arr)})")
        report_lines.append("")
        report_lines.append(f"  谷值信号对应股价阶段性低点比例: {valley_price_valley_match/valley_total*100:.2f}%")
        report_lines.append("  → 成交额天量时，股价通常处于相对低位或恐慌抛售/放量启动")
        report_lines.append("")
    
    report_lines.append("【交易信号提取逻辑】")
    report_lines.append("  1. 峰值信号(PEAK) = 成交额缩量至极值")
    report_lines.append("     - 解读: 市场交投清淡，可能处于变盘前夕")
    report_lines.append("     - 建议: 观察后续放量方向，缩量后若放量上涨可跟进")
    report_lines.append("")
    report_lines.append("  2. 谷值信号(VALLEY) = 成交额放量至极值")
    report_lines.append("     - 解读: 市场交投活跃，多空分歧大")
    report_lines.append("     - 建议: 结合价格位置判断，低位放量可能是底部，高位放量需警惕")
    report_lines.append("")
    report_lines.append("  3. 风险信号(RISK) = (faq-llfag)/faq < 0.5")
    report_lines.append("     - 解读: 当前成交额接近90日最高（faq接近90日最低）")
    report_lines.append("     - 建议: 关注量能持续性，若后续缩量可能见顶")
    report_lines.append("")
    
    report_lines.append("【信号与价格走势关系结论】")
    if peak_total > 0 and valley_total > 0:
        peak_5d = np.array(peak_stats[5]).mean() * 100
        valley_5d = np.array(valley_stats[5]).mean() * 100
        
        if peak_5d < 0 and valley_5d > 0:
            report_lines.append("  [OK] 验证结果: 成交额地量(PEAK)后股价倾向于下跌，天量(VALLEY)后倾向于上涨")
            report_lines.append("  [OK] 说明: 该公式较好地捕捉了'地量见地价、天量见天价'的逆反逻辑")
            report_lines.append("          或更可能是'天量启动、地量盘整'的量能周期")
        elif peak_5d > 0 and valley_5d < 0:
            report_lines.append("  [OK] 验证结果: 成交额地量(PEAK)后股价倾向于上涨，天量(VALLEY)后倾向于下跌")
            report_lines.append("  [OK] 说明: 该公式捕捉了经典的'地量见地价、天量见天价'逻辑")
        else:
            report_lines.append(f"  - 峰值后5日收益: {peak_5d:.3f}%, 谷值后5日收益: {valley_5d:.3f}%")
            report_lines.append("  - 建议结合更多过滤条件使用")
    
    report_lines.append("")
    report_lines.append("=" * 60)
    
    report = "\n".join(report_lines)
    
    with open(os.path.join(output_dir, "analysis_report.txt"), "w", encoding="utf-8") as f:
        f.write(report)
    
    # Save signals to CSV
    if all_peak_records:
        pd.DataFrame(all_peak_records).to_csv(os.path.join(output_dir, "peak_signals.csv"), index=False, encoding='utf-8-sig')
    if all_valley_records:
        pd.DataFrame(all_valley_records).to_csv(os.path.join(output_dir, "valley_signals.csv"), index=False, encoding='utf-8-sig')
    
    print(report)
    print(f"\n分析报告已保存至: {output_dir}/analysis_report.txt")
    print(f"峰值信号明细: {output_dir}/peak_signals.csv")
    print(f"谷值信号明细: {output_dir}/valley_signals.csv")

if __name__ == "__main__":
    main()
