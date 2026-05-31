# -*- coding: utf-8 -*-
"""
将 FA.txt 公式改造为市场风格/情绪监控指标
"""
import os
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
    """返回单只股票的每日信号"""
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
    df['risk_signal'] = (df['faq'] - df['llfag']) / df['faq'] < 0.5
    df['trend_up'] = df['mv'] > ref(df['mv'], 1)
    df['trend_down'] = df['mv'] < ref(df['mv'], 1)
    df['ratio'] = df['faq'] / hhv(df['faq'], 200) * 100
    df['close_col_name'] = close_col
    
    return df[[date_col, close_col, 'peak_signal', 'valley_signal', 'risk_signal',
               'trend_up', 'trend_down', 'ratio', 'faq', 'mv', 'close_col_name']]


def main():
    data_dir = r"D:\data\data\全A股"
    output_dir = r"D:\项目\通达信指标\FA\output"
    
    all_files = glob(os.path.join(data_dir, "*.csv"))
    print(f"Processing {len(all_files)} stocks...")
    
    # 收集每只股票的信号序列
    all_signals = []
    
    for i, filepath in enumerate(all_files):
        if i % 1000 == 0:
            print(f"  {i}/{len(all_files)}")
        
        stock_code = os.path.basename(filepath).replace('.csv', '')
        df = analyze_stock(filepath)
        if df is None:
            continue
        
        df['stock'] = stock_code
        all_signals.append(df)
    
    # 合并
    combined = pd.concat(all_signals, ignore_index=True)
    date_col = combined.columns[0]
    combined[date_col] = pd.to_datetime(combined[date_col].astype(str), errors='coerce')
    combined = combined.dropna(subset=[date_col])
    
    print(f"\nTotal records: {len(combined)}")
    print(f"Date range: {combined[date_col].min()} to {combined[date_col].max()}")
    
    # 获取实际的收盘价列名（每只股票可能不同，但通常在同一列）
    actual_close_col = combined.columns[1]  # 第2列是收盘价
    
    # 按日期聚合市场层面指标
    daily = combined.groupby(date_col).agg({
        'peak_signal': 'sum',
        'valley_signal': 'sum',
        'risk_signal': 'sum',
        'trend_up': 'sum',
        'trend_down': 'sum',
        'ratio': 'median',
        'faq': 'median',
        'mv': 'median',
        'stock': 'count',
        actual_close_col: 'mean'  # 等权平均股价作为市场指数
    }).reset_index()
    
    daily.columns = ['date', 'peak_count', 'valley_count', 'risk_count',
                     'trend_up_count', 'trend_down_count', 'ratio_median',
                     'faq_median', 'mv_median', 'stock_count', 'avg_close']
    
    daily = daily.sort_values('date').reset_index(drop=True)
    
    # 计算比例指标
    daily['冰点指数'] = daily['peak_count'] / daily['stock_count'] * 100  # 地量占比
    daily['沸点指数'] = daily['valley_count'] / daily['stock_count'] * 100  # 天量占比
    daily['风险占比'] = daily['risk_count'] / daily['stock_count'] * 100
    daily['量能上升占比'] = daily['trend_up_count'] / daily['stock_count'] * 100
    daily['量能下降占比'] = daily['trend_down_count'] / daily['stock_count'] * 100
    daily['ratio_median'] = daily['ratio_median']
    
    # 计算市场指数收益率
    daily['market_ret_1d'] = daily['avg_close'].pct_change()
    daily['market_ret_5d'] = daily['avg_close'].shift(-5) / daily['avg_close'] - 1
    daily['market_ret_10d'] = daily['avg_close'].shift(-10) / daily['avg_close'] - 1
    daily['market_ret_20d'] = daily['avg_close'].shift(-20) / daily['avg_close'] - 1
    
    # 保存市场指标
    daily.to_csv(os.path.join(output_dir, "market_style_index.csv"), index=False, encoding='utf-8-sig')
    
    # ========== 验证各指标的有效性 ==========
    report = []
    report.append("=" * 70)
    report.append("FA.txt 改造为市场风格/情绪监控指标 - 验证报告")
    report.append("=" * 70)
    report.append("")
    
    # 1. 冰点指数（地量占比）极端值分析
    report.append("【一、冰点指数 = 全市场地量股票占比】")
    report.append("  逻辑: 当大量股票同时出现地量，说明市场情绪极度冷清，可能接近底部")
    
    for threshold in [5, 10, 15]:
        extreme = daily[daily['冰点指数'] >= threshold]
        report.append(f"\n  冰点指数 >= {threshold}% 的日子: {len(extreme)} 天")
        if len(extreme) > 0:
            report.append(f"    当日市场平均收益: {extreme['market_ret_1d'].mean()*100:.3f}%")
            report.append(f"    未来5日市场收益: {extreme['market_ret_5d'].mean()*100:.3f}%")
            report.append(f"    未来10日市场收益: {extreme['market_ret_10d'].mean()*100:.3f}%")
            report.append(f"    未来20日市场收益: {extreme['market_ret_20d'].mean()*100:.3f}%")
            report.append(f"    未来20日上涨概率: {(extreme['market_ret_20d']>0).mean()*100:.1f}%")
    
    report.append("")
    
    # 2. 沸点指数（天量占比）极端值分析
    report.append("【二、沸点指数 = 全市场天量股票占比】")
    report.append("  逻辑: 当大量股票同时出现天量，说明市场过度活跃，可能接近顶部")
    
    for threshold in [3, 5, 8]:
        extreme = daily[daily['沸点指数'] >= threshold]
        report.append(f"\n  沸点指数 >= {threshold}% 的日子: {len(extreme)} 天")
        if len(extreme) > 0:
            report.append(f"    当日市场平均收益: {extreme['market_ret_1d'].mean()*100:.3f}%")
            report.append(f"    未来5日市场收益: {extreme['market_ret_5d'].mean()*100:.3f}%")
            report.append(f"    未来10日市场收益: {extreme['market_ret_10d'].mean()*100:.3f}%")
            report.append(f"    未来20日市场收益: {extreme['market_ret_20d'].mean()*100:.3f}%")
            report.append(f"    未来20日上涨概率: {(extreme['market_ret_20d']>0).mean()*100:.1f}%")
    
    report.append("")
    
    # 3. 比值中位数（全市场中位数）
    report.append("【三、比值中位数 = 全市场量能相对200日高点的中位水平】")
    report.append("  逻辑: 比值越低，说明整体市场越缩量；比值越高，整体越接近历史高量")
    
    for threshold in [30, 50, 70]:
        low_ratio = daily[daily['ratio_median'] <= threshold]
        report.append(f"\n  比值中位数 <= {threshold} 的日子: {len(low_ratio)} 天")
        if len(low_ratio) > 0:
            report.append(f"    未来5日市场收益: {low_ratio['market_ret_5d'].mean()*100:.3f}%")
            report.append(f"    未来20日市场收益: {low_ratio['market_ret_20d'].mean()*100:.3f}%")
            report.append(f"    未来20日上涨概率: {(low_ratio['market_ret_20d']>0).mean()*100:.1f}%")
    
    report.append("")
    
    # 4. 量能趋势占比
    report.append("【四、量能趋势占比 = mv上升的股票占比】")
    for threshold in [30, 50, 70]:
        high_trend = daily[daily['量能上升占比'] >= threshold]
        report.append(f"\n  量能上升占比 >= {threshold}% 的日子: {len(high_trend)} 天")
        if len(high_trend) > 0:
            report.append(f"    未来5日市场收益: {high_trend['market_ret_5d'].mean()*100:.3f}%")
            report.append(f"    未来20日市场收益: {high_trend['market_ret_20d'].mean()*100:.3f}%")
    
    report.append("")
    
    # 5. 组合信号：冰点+比值极低
    report.append("【五、组合信号：冰点指数 >= 10% 且 比值中位数 <= 50】")
    combo = daily[(daily['冰点指数'] >= 10) & (daily['ratio_median'] <= 50)]
    report.append(f"  出现次数: {len(combo)} 天")
    if len(combo) > 0:
        report.append(f"  未来5日市场收益: {combo['market_ret_5d'].mean()*100:.3f}%")
        report.append(f"  未来10日市场收益: {combo['market_ret_10d'].mean()*100:.3f}%")
        report.append(f"  未来20日市场收益: {combo['market_ret_20d'].mean()*100:.3f}%")
        report.append(f"  未来20日上涨概率: {(combo['market_ret_20d']>0).mean()*100:.1f}%")
    
    report.append("")
    
    # 6. 时间序列统计
    report.append("【六、各市场指标统计摘要】")
    report.append(f"  冰点指数: 均值={daily['冰点指数'].mean():.2f}%, 中位数={daily['冰点指数'].median():.2f}%, 最大={daily['冰点指数'].max():.2f}%")
    report.append(f"  沸点指数: 均值={daily['沸点指数'].mean():.2f}%, 中位数={daily['沸点指数'].median():.2f}%, 最大={daily['沸点指数'].max():.2f}%")
    report.append(f"  比值中位数: 均值={daily['ratio_median'].mean():.2f}, 中位数={daily['ratio_median'].median():.2f}, 最小={daily['ratio_median'].min():.2f}")
    
    report.append("")
    report.append("=" * 70)
    
    report_text = "\n".join(report)
    with open(os.path.join(output_dir, "market_style_report.txt"), "w", encoding="utf-8") as f:
        f.write(report_text)
    
    print(report_text)
    print(f"\n市场指标序列已保存: {output_dir}/market_style_index.csv")
    print(f"分析报告: {output_dir}/market_style_report.txt")

if __name__ == "__main__":
    main()
