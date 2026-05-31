import pandas as pd

d = pd.read_csv('output/market_style_index.csv')

print('Correlation with market_ret_20d:')
for col in ['冰点指数', '沸点指数', 'ratio_median', '量能上升占比']:
    corr = d[col].corr(d['market_ret_20d'])
    print(f'  {col}: {corr:.4f}')

print()
print('Some notable dates:')

for date_str in ['2020-02-03', '2024-09-30', '2024-10-08', '2018-01-03', '2024-02-05']:
    row = d[d['date'] == date_str]
    if len(row) > 0:
        print(f'{date_str}: 冰点={row.iloc[0]["冰点指数"]:.1f}%, 沸点={row.iloc[0]["沸点指数"]:.1f}%, ratio={row.iloc[0]["ratio_median"]:.1f}, ret20d={row.iloc[0]["market_ret_20d"]:.3f}')
