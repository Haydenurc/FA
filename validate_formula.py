# -*- coding: utf-8 -*-
import os
import pandas as pd
import numpy as np
from glob import glob

def mema(series, n):
    """MEMA: Modified Exponential Moving Average
    MEMA(X,N) = (X + (N-1)*REF(MEMA,1))/N
    Similar to EMA but with smoothing factor = 1/N
    """
    result = series.copy()
    alpha = 1.0 / n
    # Use pandas ewm with span adjusted for MEMA
    # MEMA(X,N) formula: MEMA_t = (X_t + (N-1)*MEMA_{t-1}) / N
    # Which is equivalent to: MEMA_t = alpha * X_t + (1-alpha) * MEMA_{t-1} where alpha = 1/N
    return result.ewm(alpha=alpha, adjust=False).mean()

def hhv(series, n):
    """Highest high value over last n periods (including current)"""
    return series.rolling(window=n, min_periods=1).max()

def llv(series, n):
    """Lowest low value over last n periods (including current)"""
    return series.rolling(window=n, min_periods=1).min()

def ref(series, n):
    """Reference: value n periods ago"""
    return series.shift(n)

def process_stock(filepath):
    """Process a single stock file and extract signals"""
    try:
        df = pd.read_csv(filepath, encoding='utf-8')
    except Exception as e:
        try:
            df = pd.read_csv(filepath, encoding='gbk')
        except:
            return None
    
    if len(df) < 100:
        return None
    
    # Sort by date ascending
    df = df.sort_values(by=df.columns[0]).reset_index(drop=True)
    
    # Map columns by position (based on typical Chinese stock data)
    # Columns: date, open, high, low, close, volume, amount, ...
    col_names = list(df.columns)
    
    # Get amount (成交额) - typically column 6 (index 6)
    # Volume is typically column 5
    amount_col = col_names[6] if len(col_names) > 6 else None
    volume_col = col_names[5] if len(col_names) > 5 else None
    date_col = col_names[0]
    close_col = col_names[4] if len(col_names) > 4 else col_names[3]
    
    if amount_col is None:
        return None
    
    # Make sure amount is numeric
    df[amount_col] = pd.to_numeric(df[amount_col], errors='coerce')
    df[close_col] = pd.to_numeric(df[close_col], errors='coerce')
    
    # Drop rows with invalid amount
    df = df.dropna(subset=[amount_col])
    if len(df) < 100:
        return None
    
    # Parameters from formula
    P = 15
    P2 = 50
    LLV_PERIOD = 90
    
    # Formula calculations
    # am = 1/amount
    # faq = pow(am, 1) = am
    df['am'] = 1.0 / df[amount_col]
    df['faq'] = df['am']  # pow(am, 1) = am
    
    # mv = mema(faq, P)
    df['mv'] = mema(df['faq'], P)
    
    # hhfaq = hhv(faq, P2)
    df['hhfaq'] = hhv(df['faq'], P2)
    
    # llfag = llv(faq, 90)
    df['llfag'] = llv(df['faq'], LLV_PERIOD)
    
    # sth: drawicon(faq>hhv(ref(faq,1),P2),mv,12) - PEAK signal
    # Current faq > highest faq in previous P2 periods (excluding current)
    prev_hhv = hhv(ref(df['faq'], 1), P2)
    df['peak_signal'] = df['faq'] > prev_hhv
    
    # stl: drawicon(faq<llv(ref(faq,1),P2),mv,16) - VALLEY signal
    prev_llv = llv(ref(df['faq'], 1), P2)
    df['valley_signal'] = df['faq'] < prev_llv
    
    # risk: drawicon((faq-llfag)/faq<0.5,faq,5) - RISK signal
    df['risk_signal'] = (df['faq'] - df['llfag']) / df['faq'] < 0.5
    
    # sD: if(mv<ref(mv,1),mv,null) - downtrend
    df['trend_down'] = df['mv'] < ref(df['mv'], 1)
    
    # sU: if(mv>ref(mv,1),mv,null) - uptrend
    df['trend_up'] = df['mv'] > ref(df['mv'], 1)
    
    # 比值: faq/hhv(faq,200)*100
    df['ratio'] = df['faq'] / hhv(df['faq'], 200) * 100
    
    return df[[date_col, close_col, amount_col, 'faq', 'mv', 'hhfaq', 'llfag', 
               'peak_signal', 'valley_signal', 'risk_signal', 
               'trend_down', 'trend_up', 'ratio']]


def main():
    data_dir = r"D:\data\data\全A股"
    output_dir = r"D:\项目\通达信指标\FA\output"
    os.makedirs(output_dir, exist_ok=True)
    
    all_files = glob(os.path.join(data_dir, "*.csv"))
    print(f"Total files: {len(all_files)}")
    
    all_signals = []
    peak_count = 0
    valley_count = 0
    risk_count = 0
    
    sample_stocks = []  # For detailed analysis
    
    for i, filepath in enumerate(all_files):
        if i % 500 == 0:
            print(f"Processing {i}/{len(all_files)}...")
        
        stock_code = os.path.basename(filepath).replace('.csv', '')
        result = process_stock(filepath)
        
        if result is None:
            continue
        
        # Count signals
        peaks = result[result['peak_signal'] == True]
        valleys = result[result['valley_signal'] == True]
        risks = result[result['risk_signal'] == True]
        
        peak_count += len(peaks)
        valley_count += len(valleys)
        risk_count += len(risks)
        
        # Save signals
        if len(peaks) > 0:
            for _, row in peaks.iterrows():
                all_signals.append({
                    'stock': stock_code,
                    'date': row.iloc[0],
                    'signal': 'PEAK',
                    'close': row.iloc[1],
                    'faq': row['faq'],
                    'mv': row['mv'],
                    'ratio': row['ratio']
                })
        
        if len(valleys) > 0:
            for _, row in valleys.iterrows():
                all_signals.append({
                    'stock': stock_code,
                    'date': row.iloc[0],
                    'signal': 'VALLEY',
                    'close': row.iloc[1],
                    'faq': row['faq'],
                    'mv': row['mv'],
                    'ratio': row['ratio']
                })
        
        # Save detailed data for first few stocks as sample
        if len(sample_stocks) < 5:
            result.to_csv(os.path.join(output_dir, f"{stock_code}_signals.csv"), index=False, encoding='utf-8-sig')
            sample_stocks.append(stock_code)
    
    # Save all signals
    signals_df = pd.DataFrame(all_signals)
    if len(signals_df) > 0:
        signals_df.to_csv(os.path.join(output_dir, "all_signals.csv"), index=False, encoding='utf-8-sig')
    
    # Summary report
    report = f"""
========================================
通达信公式 FA.txt 信号验证报告
========================================

公式参数:
  P (MEMA周期) = 15
  P2 (HHV/LLV周期) = 50
  LLV周期 = 90

处理股票数: {len(all_files)}
有效股票数: {len(sample_stocks)}+ (样本保存了前5只)

信号统计:
  峰值信号 (PEAK, icon 12): {peak_count} 次
  谷值信号 (VALLEY, icon 16): {valley_count} 次
  风险信号 (RISK, icon 5): {risk_count} 次

公式逻辑:
  1. am = 1/amount (成交额倒数)
  2. faq = am^1 = am
  3. mv = MEMA(faq, 15) - 成交额倒数的平滑曲线
  4. hhfaq = HHV(faq, 50) - 50日最高
  5. llfag = LLV(faq, 90) - 90日最低
  
  峰值信号: faq > HHV(REF(faq,1), 50)
    - 当日成交额倒数突破前50日最高
    - 意味着当日成交额创50日新低（缩量极值）
  
  谷值信号: faq < LLV(REF(faq,1), 50)
    - 当日成交额倒数跌破前50日最低
    - 意味着当日成交额创50日新高（放量极值）
  
  风险信号: (faq - llfag)/faq < 0.5
    - 当前值接近90日最低（成交额接近90日最高）

输出文件:
  {output_dir}/all_signals.csv - 所有交易信号
  {output_dir}/*_signals.csv - 个股详细数据

========================================
"""
    
    with open(os.path.join(output_dir, "report.txt"), "w", encoding="utf-8") as f:
        f.write(report)
    
    print(report)
    print(f"\nResults saved to: {output_dir}")

if __name__ == "__main__":
    main()
