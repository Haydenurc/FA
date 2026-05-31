# -*- coding: utf-8 -*-
"""
通达信 FA 市场监控 - 历史时间序列图
生成多面板图表，直观展示大顶大底位置
"""
import os
import pandas as pd
import numpy as np
import matplotlib
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from matplotlib.patches import FancyBboxPatch

# 设置中文字体
font_candidates = ['SimHei', 'Microsoft YaHei', 'SimSun', 'FangSong', 'KaiTi']
font_found = False
for font in font_candidates:
    try:
        plt.rcParams['font.sans-serif'] = [font]
        plt.rcParams['axes.unicode_minus'] = False
        # 测试一下
        fig_test, ax_test = plt.subplots(figsize=(1, 1))
        ax_test.set_title('测试')
        plt.close(fig_test)
        font_found = True
        print(f"使用字体: {font}")
        break
    except:
        continue

if not font_found:
    # 回退：使用 font_manager 查找
    from matplotlib import font_manager
    cjk_fonts = [f.name for f in font_manager.fontManager.ttflist if 'CJK' in f.name or 'Hei' in f.name or 'YaHei' in f.name or 'Sim' in f.name]
    if cjk_fonts:
        plt.rcParams['font.sans-serif'] = cjk_fonts[:3]
        plt.rcParams['axes.unicode_minus'] = False
        print(f"使用字体: {cjk_fonts[0]}")
    else:
        print("警告：未找到中文字体，图表文字可能显示异常")


def load_data():
    output_dir = r"D:\项目\通达信指标\FA\output"
    csv_path = os.path.join(output_dir, "market_style_index.csv")
    
    if not os.path.exists(csv_path):
        raise FileNotFoundError(f"找不到文件: {csv_path}")
    
    df = pd.read_csv(csv_path)
    df['date'] = pd.to_datetime(df['date'])
    df = df.sort_values('date').reset_index(drop=True)
    return df, output_dir


def annotate_major_events(ax, df):
    """标注历史重大顶底事件"""
    events = []
    
    # 基于数据自动识别一些极端日期
    # 1. 极端冰点日 (>=30%)
    cold_extreme = df[df['冰点指数'] >= 30]
    for _, row in cold_extreme.iterrows():
        events.append((row['date'], row['avg_close'], '冰点', 'green'))
    
    # 2. 极端沸点日 (>=50%)
    hot_extreme = df[df['沸点指数'] >= 50]
    for _, row in hot_extreme.iterrows():
        events.append((row['date'], row['avg_close'], '沸点', 'red'))
    
    # 3. 手动补充一些已知的重要日期（如果数据中有）
    important_dates = {
        '2020-02-03': 'COVID底',
        '2020-03-19': '全球熔断底',
        '2021-02-18': '春节后顶',
        '2022-04-27': '上海封控底',
        '2022-10-31': '港股底',
        '2024-02-05': '微盘股底',
        '2024-09-24': '政策底',
        '2024-10-08': '节后沸点',
    }
    
    for dstr, label in important_dates.items():
        match = df[df['date'] == dstr]
        if len(match) > 0:
            row = match.iloc[0]
            color = 'green' if '底' in label else 'red'
            events.append((row['date'], row['avg_close'], label, color))
    
    # 去重：同一日期只保留一个
    seen = set()
    unique_events = []
    for date, price, label, color in events:
        key = date.strftime('%Y-%m-%d')
        if key not in seen:
            seen.add(key)
            unique_events.append((date, price, label, color))
    
    # 标注
    for date, price, label, color in unique_events:
        ax.annotate(label, xy=(date, price), xytext=(10, 20),
                    textcoords='offset points', fontsize=7,
                    color=color, fontweight='bold',
                    arrowprops=dict(arrowstyle='->', color=color, lw=0.8))


def plot_market_dashboard(df, output_dir):
    """绘制多面板市场监控仪表盘"""
    
    fig, axes = plt.subplots(5, 1, figsize=(16, 18), sharex=True,
                             gridspec_kw={'height_ratios': [3, 1, 1, 1, 1]})
    fig.suptitle('通达信 FA 公式 - 全市场风格监控仪表盘 (2018-2026)', 
                 fontsize=16, fontweight='bold', y=0.995)
    
    dates = df['date']
    
    # ===== Panel 1: 市场指数 + 极端信号标记 =====
    ax1 = axes[0]
    ax1.plot(dates, df['avg_close'], color='black', linewidth=1.2, label='全A等权指数')
    ax1.fill_between(dates, df['avg_close'], alpha=0.1, color='gray')
    
    # 标记冰点日（绿色点）
    cold_days = df[df['冰点指数'] >= 15]
    ax1.scatter(cold_days['date'], cold_days['avg_close'], 
                color='green', s=30, marker='v', alpha=0.7, label='冰点日(地量≥15%)', zorder=5)
    
    # 标记沸点日（红色点）
    hot_days = df[df['沸点指数'] >= 8]
    ax1.scatter(hot_days['date'], hot_days['avg_close'], 
                color='red', s=30, marker='^', alpha=0.7, label='沸点日(天量≥8%)', zorder=5)
    
    # 标注重大事件
    annotate_major_events(ax1, df)
    
    ax1.set_ylabel('等权平均股价', fontsize=11)
    ax1.legend(loc='upper left', fontsize=9)
    ax1.grid(True, alpha=0.3)
    ax1.set_title('市场指数与极端量能信号', fontsize=12, fontweight='bold')
    
    # 添加背景色带：牛市区/熊市区（基于20日均线）
    df['ma20'] = df['avg_close'].rolling(20).mean()
    bull = df['avg_close'] >= df['ma20']
    ax1.fill_between(dates, ax1.get_ylim()[0], ax1.get_ylim()[1], 
                     where=bull, alpha=0.05, color='red', transform=ax1.get_xaxis_transform())
    
    # ===== Panel 2: 冰点指数 =====
    ax2 = axes[1]
    ax2.bar(dates, df['冰点指数'], color='steelblue', alpha=0.7, width=1)
    ax2.axhline(y=15, color='green', linestyle='--', linewidth=1, label='阈值 15%')
    ax2.axhline(y=30, color='darkgreen', linestyle='--', linewidth=1.5, label='极端 30%')
    ax2.fill_between(dates, 0, df['冰点指数'], where=df['冰点指数']>=15, 
                     color='green', alpha=0.3)
    ax2.set_ylabel('冰点指数 %', fontsize=10)
    ax2.legend(loc='upper left', fontsize=8)
    ax2.grid(True, alpha=0.3)
    ax2.set_title('冰点指数 (全市场地量股票占比)', fontsize=11)
    ax2.set_ylim(0, max(df['冰点指数'].max()*1.1, 35))
    
    # ===== Panel 3: 沸点指数 =====
    ax3 = axes[2]
    ax3.bar(dates, df['沸点指数'], color='coral', alpha=0.7, width=1)
    ax3.axhline(y=8, color='red', linestyle='--', linewidth=1, label='阈值 8%')
    ax3.axhline(y=20, color='darkred', linestyle='--', linewidth=1.5, label='极端 20%')
    ax3.fill_between(dates, 0, df['沸点指数'], where=df['沸点指数']>=8, 
                     color='red', alpha=0.3)
    ax3.set_ylabel('沸点指数 %', fontsize=10)
    ax3.legend(loc='upper left', fontsize=8)
    ax3.grid(True, alpha=0.3)
    ax3.set_title('沸点指数 (全市场天量股票占比)', fontsize=11)
    ax3.set_ylim(0, max(df['沸点指数'].max()*1.1, 25))
    
    # ===== Panel 4: 比值中位数 =====
    ax4 = axes[3]
    ax4.plot(dates, df['ratio_median'], color='purple', linewidth=1)
    ax4.axhline(y=30, color='orange', linestyle='--', linewidth=1, label='极度缩量 30')
    ax4.axhline(y=50, color='gray', linestyle='--', linewidth=1, label='缩量 50')
    ax4.fill_between(dates, 0, df['ratio_median'], where=df['ratio_median']<=30, 
                     color='gold', alpha=0.3)
    ax4.set_ylabel('比值中位数', fontsize=10)
    ax4.legend(loc='upper left', fontsize=8)
    ax4.grid(True, alpha=0.3)
    ax4.set_title('比值中位数 (全市场量能相对200日高点)', fontsize=11)
    ax4.set_ylim(0, 100)
    
    # ===== Panel 5: 量能上升占比 =====
    ax5 = axes[4]
    ax5.fill_between(dates, 0, df['量能上升占比'], color='lightblue', alpha=0.5)
    ax5.plot(dates, df['量能上升占比'], color='blue', linewidth=1)
    ax5.axhline(y=50, color='gray', linestyle='--', linewidth=1, label='中性 50%')
    ax5.axhline(y=70, color='red', linestyle='--', linewidth=1.5, label='强势 70%')
    ax5.fill_between(dates, 0, df['量能上升占比'], where=df['量能上升占比']>=70, 
                     color='red', alpha=0.3)
    ax5.set_ylabel('量能上升占比 %', fontsize=10)
    ax5.set_xlabel('日期', fontsize=11)
    ax5.legend(loc='upper left', fontsize=8)
    ax5.grid(True, alpha=0.3)
    ax5.set_title('量能上升占比 (mv趋势向上的股票比例)', fontsize=11)
    ax5.set_ylim(0, 100)
    
    # 格式化X轴
    ax5.xaxis.set_major_locator(mdates.YearLocator())
    ax5.xaxis.set_major_formatter(mdates.DateFormatter('%Y'))
    ax5.xaxis.set_minor_locator(mdates.MonthLocator(interval=3))
    plt.xticks(rotation=0)
    
    plt.tight_layout()
    plt.subplots_adjust(top=0.97)
    
    output_path = os.path.join(output_dir, "market_dashboard.png")
    plt.savefig(output_path, dpi=200, bbox_inches='tight', facecolor='white')
    print(f"图表已保存: {output_path}")
    plt.close()


def plot_heatmap(df, output_dir):
    """绘制月度热力图：沸点指数 vs 市场收益"""
    df['year'] = df['date'].dt.year
    df['month'] = df['date'].dt.month
    
    # 计算月度平均沸点指数和月度收益
    monthly = df.groupby(['year', 'month']).agg({
        '沸点指数': 'mean',
        '冰点指数': 'mean',
        'avg_close': 'last'
    }).reset_index()
    monthly['monthly_ret'] = monthly['avg_close'].pct_change() * 100
    
    pivot = monthly.pivot(index='year', columns='month', values='沸点指数')
    
    fig, ax = plt.subplots(figsize=(12, 6))
    im = ax.imshow(pivot.values, cmap='YlOrRd', aspect='auto', vmin=0, vmax=20)
    
    ax.set_xticks(range(12))
    ax.set_xticklabels([f'{m}月' for m in range(1, 13)])
    ax.set_yticks(range(len(pivot.index)))
    ax.set_yticklabels(pivot.index)
    
    # 添加数值标注
    for i in range(len(pivot.index)):
        for j in range(12):
            val = pivot.iloc[i, j]
            if not np.isnan(val):
                ax.text(j, i, f'{val:.1f}', ha='center', va='center', 
                        fontsize=8, color='white' if val > 10 else 'black')
    
    ax.set_title('月度沸点指数热力图 (2018-2026)', fontsize=14, fontweight='bold')
    plt.colorbar(im, ax=ax, label='平均沸点指数 %')
    plt.tight_layout()
    
    output_path = os.path.join(output_dir, "market_heatmap.png")
    plt.savefig(output_path, dpi=200, bbox_inches='tight', facecolor='white')
    print(f"热力图已保存: {output_path}")
    plt.close()


def main():
    df, output_dir = load_data()
    print(f"数据加载完成: {len(df)} 天, {df['date'].min().date()} 至 {df['date'].max().date()}")
    
    plot_market_dashboard(df, output_dir)
    plot_heatmap(df, output_dir)
    
    print("\n全部图表生成完毕!")

if __name__ == "__main__":
    main()
