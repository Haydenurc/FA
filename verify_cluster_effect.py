# -*- coding: utf-8 -*-
"""
验证用户观察：冰点/沸点"聚集"效应
"""
import os
import pandas as pd
import numpy as np
import matplotlib
import matplotlib.pyplot as plt
import matplotlib.dates as mdates

# 中文字体设置
font_candidates = ['SimHei', 'Microsoft YaHei', 'SimSun', 'FangSong', 'KaiTi']
font_found = False
for font in font_candidates:
    try:
        plt.rcParams['font.sans-serif'] = [font]
        plt.rcParams['axes.unicode_minus'] = False
        fig_test, ax_test = plt.subplots(figsize=(1, 1))
        ax_test.set_title('测试')
        plt.close(fig_test)
        font_found = True
        print(f"使用字体: {font}")
        break
    except:
        continue

if not font_found:
    from matplotlib import font_manager
    cjk_fonts = [f.name for f in font_manager.fontManager.ttflist if 'CJK' in f.name or 'Hei' in f.name or 'YaHei' in f.name or 'Sim' in f.name]
    if cjk_fonts:
        plt.rcParams['font.sans-serif'] = cjk_fonts[:3]
        plt.rcParams['axes.unicode_minus'] = False


def load_data():
    output_dir = r"D:\项目\通达信指标\FA\output"
    df = pd.read_csv(os.path.join(output_dir, "market_style_index.csv"))
    df['date'] = pd.to_datetime(df['date'])
    df = df.sort_values('date').reset_index(drop=True)
    return df, output_dir


def analyze_clusters(df):
    """分析冰点/沸点聚集效应"""
    
    # 计算滚动聚集度（20日平均）
    df['冰点聚集度'] = df['冰点指数'].rolling(20, min_periods=5).mean()
    df['沸点聚集度'] = df['沸点指数'].rolling(20, min_periods=5).mean()
    
    # 定义聚集状态
    df['冰点聚集'] = df['冰点聚集度'] >= 10   # 20日平均冰点≥10%
    df['沸点聚集'] = df['沸点聚集度'] >= 5    # 20日平均沸点≥5%
    df['双无'] = (~df['冰点聚集']) & (~df['沸点聚集'])
    
    # 未来收益
    for d in [5, 10, 20, 40, 60]:
        df[f'future_ret_{d}d'] = df['avg_close'].shift(-d) / df['avg_close'] - 1
    
    return df


def print_stats(df, output_dir):
    """打印聚集效应统计"""
    report = []
    report.append("=" * 70)
    report.append("冰点/沸点 '聚集效应' 量化验证报告")
    report.append("=" * 70)
    report.append("")
    report.append("【定义】")
    report.append("  冰点聚集 = 过去20日冰点指数均值 ≥ 10%")
    report.append("  沸点聚集 = 过去20日沸点指数均值 ≥ 5%")
    report.append("  双无 = 两者都不满足（震荡/常态）")
    report.append("")
    
    # 各状态占比
    total = len(df)
    cold_days = df['冰点聚集'].sum()
    hot_days = df['沸点聚集'].sum()
    both_days = (df['冰点聚集'] & df['沸点聚集']).sum()
    neither_days = df['双无'].sum()
    
    report.append(f"【样本分布】总交易日: {total} 天")
    report.append(f"  冰点聚集期: {cold_days} 天 ({cold_days/total*100:.1f}%)")
    report.append(f"  沸点聚集期: {hot_days} 天 ({hot_days/total*100:.1f}%)")
    report.append(f"  两者重叠:   {both_days} 天")
    report.append(f"  双无常态期: {neither_days} 天 ({neither_days/total*100:.1f}%)")
    report.append("")
    
    # 各状态未来收益
    report.append("【未来收益对比】")
    report.append("")
    
    for state_name, mask in [
        ("冰点聚集期", df['冰点聚集']),
        ("沸点聚集期", df['沸点聚集']),
        ("双无常态期", df['双无'])
    ]:
        report.append(f"--- {state_name} ({mask.sum()} 天) ---")
        for d in [5, 10, 20, 40, 60]:
            col = f'future_ret_{d}d'
            vals = df.loc[mask, col].dropna() * 100
            if len(vals) > 0:
                report.append(f"  未来{d:2d}日: 均值={vals.mean():+6.2f}%, 中位数={vals.median():+6.2f}%, 胜率={(vals>0).mean()*100:5.1f}%")
        report.append("")
    
    # 更精细的阈值分析
    report.append("【冰点聚集度分级 vs 未来60日收益】")
    for thresh in [5, 8, 10, 12, 15]:
        mask = df['冰点聚集度'] >= thresh
        vals = df.loc[mask, 'future_ret_60d'].dropna() * 100
        if len(vals) > 0:
            report.append(f"  聚集度≥{thresh:2d}%: {len(vals):4d}天, 60日收益={vals.mean():+6.2f}%, 胜率={(vals>0).mean()*100:5.1f}%")
    report.append("")
    
    report.append("【沸点聚集度分级 vs 未来60日收益】")
    for thresh in [3, 5, 8, 10, 15]:
        mask = df['沸点聚集度'] >= thresh
        vals = df.loc[mask, 'future_ret_60d'].dropna() * 100
        if len(vals) > 0:
            report.append(f"  聚集度≥{thresh:2d}%: {len(vals):4d}天, 60日收益={vals.mean():+6.2f}%, 胜率={(vals>0).mean()*100:5.1f}%")
    report.append("")
    
    # 聚集后是否大涨/大跌的统计
    report.append("【用户观察验证：聚集后是否大涨/大跌】")
    report.append("")
    
    # 冰点聚集后大涨（20日+5%）比例
    cold_mask = df['冰点聚集']
    cold_ret20 = df.loc[cold_mask, 'future_ret_20d'].dropna()
    cold_ret60 = df.loc[cold_mask, 'future_ret_60d'].dropna()
    report.append(f"冰点聚集后:")
    report.append(f"  20日大涨(>5%)比例: {(cold_ret20>0.05).mean()*100:.1f}%")
    report.append(f"  20日大跌(<-5%)比例: {(cold_ret20<-0.05).mean()*100:.1f}%")
    report.append(f"  60日大涨(>10%)比例: {(cold_ret60>0.10).mean()*100:.1f}%")
    report.append(f"  60日大跌(<-10%)比例: {(cold_ret60<-0.10).mean()*100:.1f}%")
    report.append("")
    
    # 沸点聚集后大跌比例
    hot_mask = df['沸点聚集']
    hot_ret20 = df.loc[hot_mask, 'future_ret_20d'].dropna()
    hot_ret60 = df.loc[hot_mask, 'future_ret_60d'].dropna()
    report.append(f"沸点聚集后:")
    report.append(f"  20日大涨(>5%)比例: {(hot_ret20>0.05).mean()*100:.1f}%")
    report.append(f"  20日大跌(<-5%)比例: {(hot_ret20<-0.05).mean()*100:.1f}%")
    report.append(f"  60日大涨(>10%)比例: {(hot_ret60>0.10).mean()*100:.1f}%")
    report.append(f"  60日大跌(<-10%)比例: {(hot_ret60<-0.10).mean()*100:.1f}%")
    report.append("")
    
    # 找出具体的聚集期
    report.append("【历史主要聚集期列表】")
    report.append("")
    
    # 冰点聚集期
    df['cold_group'] = (df['冰点聚集'] != df['冰点聚集'].shift()).cumsum()
    cold_clusters = df[df['冰点聚集']].groupby('cold_group').agg({
        'date': ['min', 'max', 'count'],
        '冰点聚集度': 'max',
        'future_ret_60d': 'first'
    }).reset_index()
    cold_clusters.columns = ['group', 'start', 'end', 'days', 'max_cluster', 'ret60d']
    cold_clusters = cold_clusters[cold_clusters['days'] >= 3].sort_values('start')
    
    report.append("--- 主要冰点聚集期 (持续≥3天) ---")
    for _, row in cold_clusters.tail(15).iterrows():
        ret = row['ret60d']
        ret_str = f"{ret*100:+.1f}%" if pd.notna(ret) else "N/A"
        report.append(f"  {row['start'].strftime('%Y-%m-%d')} ~ {row['end'].strftime('%Y-%m-%d')} "
                     f"(持续{int(row['days'])}天, 峰值{row['max_cluster']:.1f}%, 后60日{ret_str})")
    report.append("")
    
    # 沸点聚集期
    df['hot_group'] = (df['沸点聚集'] != df['沸点聚集'].shift()).cumsum()
    hot_clusters = df[df['沸点聚集']].groupby('hot_group').agg({
        'date': ['min', 'max', 'count'],
        '沸点聚集度': 'max',
        'future_ret_60d': 'first'
    }).reset_index()
    hot_clusters.columns = ['group', 'start', 'end', 'days', 'max_cluster', 'ret60d']
    hot_clusters = hot_clusters[hot_clusters['days'] >= 3].sort_values('start')
    
    report.append("--- 主要沸点聚集期 (持续≥3天) ---")
    for _, row in hot_clusters.tail(15).iterrows():
        ret = row['ret60d']
        ret_str = f"{ret*100:+.1f}%" if pd.notna(ret) else "N/A"
        report.append(f"  {row['start'].strftime('%Y-%m-%d')} ~ {row['end'].strftime('%Y-%m-%d')} "
                     f"(持续{int(row['days'])}天, 峰值{row['max_cluster']:.1f}%, 后60日{ret_str})")
    report.append("")
    
    report.append("=" * 70)
    
    report_text = "\n".join(report)
    with open(os.path.join(output_dir, "cluster_effect_report.txt"), "w", encoding="utf-8") as f:
        f.write(report_text)
    
    print(report_text)
    return df


def plot_clusters(df, output_dir):
    """绘制聚集效应验证图"""
    
    fig, axes = plt.subplots(4, 1, figsize=(16, 14), sharex=True,
                             gridspec_kw={'height_ratios': [3, 1, 1, 1]})
    fig.suptitle('冰点/沸点 聚集效应验证图 (2018-2026)', 
                 fontsize=16, fontweight='bold', y=0.995)
    
    dates = df['date']
    
    # ===== Panel 1: 市场指数 + 聚集期底色 =====
    ax1 = axes[0]
    ax1.plot(dates, df['avg_close'], color='black', linewidth=1.2, label='全A等权指数')
    ax1.fill_between(dates, df['avg_close'], alpha=0.1, color='gray')
    
    # 冰点聚集期 → 绿色底色
    ax1.fill_between(dates, ax1.get_ylim()[0], ax1.get_ylim()[1], 
                     where=df['冰点聚集'], alpha=0.15, color='green',
                     transform=ax1.get_xaxis_transform(), label='冰点聚集期')
    
    # 沸点聚集期 → 红色底色
    ax1.fill_between(dates, ax1.get_ylim()[0], ax1.get_ylim()[1], 
                     where=df['沸点聚集'], alpha=0.15, color='red',
                     transform=ax1.get_xaxis_transform(), label='沸点聚集期')
    
    ax1.set_ylabel('等权平均股价', fontsize=11)
    ax1.legend(loc='upper left', fontsize=9)
    ax1.grid(True, alpha=0.3)
    ax1.set_title('市场指数与聚集期 (绿底=冰点聚集, 红底=沸点聚集)', fontsize=12, fontweight='bold')
    
    # ===== Panel 2: 冰点聚集度 =====
    ax2 = axes[1]
    ax2.bar(dates, df['冰点指数'], color='steelblue', alpha=0.5, width=1, label='单日冰点指数')
    ax2.plot(dates, df['冰点聚集度'], color='darkgreen', linewidth=2, label='20日聚集度')
    ax2.axhline(y=10, color='green', linestyle='--', linewidth=1.5, label='聚集阈值 10%')
    ax2.fill_between(dates, 0, df['冰点聚集度'], where=df['冰点聚集'], 
                     color='green', alpha=0.3)
    ax2.set_ylabel('冰点 %', fontsize=10)
    ax2.legend(loc='upper left', fontsize=8)
    ax2.grid(True, alpha=0.3)
    ax2.set_title('冰点聚集度 (20日滚动平均)', fontsize=11)
    
    # ===== Panel 3: 沸点聚集度 =====
    ax3 = axes[2]
    ax3.bar(dates, df['沸点指数'], color='coral', alpha=0.5, width=1, label='单日沸点指数')
    ax3.plot(dates, df['沸点聚集度'], color='darkred', linewidth=2, label='20日聚集度')
    ax3.axhline(y=5, color='red', linestyle='--', linewidth=1.5, label='聚集阈值 5%')
    ax3.fill_between(dates, 0, df['沸点聚集度'], where=df['沸点聚集'], 
                     color='red', alpha=0.3)
    ax3.set_ylabel('沸点 %', fontsize=10)
    ax3.legend(loc='upper left', fontsize=8)
    ax3.grid(True, alpha=0.3)
    ax3.set_title('沸点聚集度 (20日滚动平均)', fontsize=11)
    
    # ===== Panel 4: 未来60日收益（验证聚集后走势） =====
    ax4 = axes[3]
    ret60 = df['future_ret_60d'] * 100
    colors = ['green' if r > 5 else 'red' if r < -5 else 'gray' for r in ret60.fillna(0)]
    ax4.bar(dates, ret60, color=colors, alpha=0.6, width=1)
    ax4.axhline(y=0, color='black', linewidth=0.8)
    ax4.axhline(y=10, color='green', linestyle='--', linewidth=1, alpha=0.5, label='+10%')
    ax4.axhline(y=-10, color='red', linestyle='--', linewidth=1, alpha=0.5, label='-10%')
    ax4.set_ylabel('未来60日收益 %', fontsize=10)
    ax4.set_xlabel('日期', fontsize=11)
    ax4.legend(loc='upper left', fontsize=8)
    ax4.grid(True, alpha=0.3)
    ax4.set_title('未来60日收益 (绿柱>5%=大涨, 红柱<-5%=大跌)', fontsize=11)
    
    # 格式化X轴
    ax4.xaxis.set_major_locator(mdates.YearLocator())
    ax4.xaxis.set_major_formatter(mdates.DateFormatter('%Y'))
    ax4.xaxis.set_minor_locator(mdates.MonthLocator(interval=3))
    
    plt.tight_layout()
    plt.subplots_adjust(top=0.97)
    
    output_path = os.path.join(output_dir, "cluster_effect_chart.png")
    plt.savefig(output_path, dpi=200, bbox_inches='tight', facecolor='white')
    print(f"\n聚集效应图已保存: {output_path}")
    plt.close()


def main():
    df, output_dir = load_data()
    print(f"数据加载: {len(df)} 天, {df['date'].min().date()} ~ {df['date'].max().date()}")
    
    df = analyze_clusters(df)
    df = print_stats(df, output_dir)
    plot_clusters(df, output_dir)
    
    print("\n全部完成!")

if __name__ == "__main__":
    main()
