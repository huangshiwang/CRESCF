"""Construct observed variables; preserve missingness and source timing."""
from pathlib import Path
from hashlib import sha256
import json
import re
import shutil

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'data/derived'
OUT.mkdir(parents=True, exist_ok=True)
cohort = pd.read_csv(ROOT / 'data/cohort.csv', dtype={'code': str})
business = pd.read_csv(OUT / 'baseline_business_review.csv', dtype={'code': str})
assert len(business) == 36 and business.code.is_unique
primary_codes = set(business.loc[business.renewable_majority_2016.astype(str).str.lower() == 'true', 'code'])
assert primary_codes and primary_codes <= set(cohort.code)
features = pd.read_csv(OUT / 'report_features.csv', dtype={'code': str})
assert len(features) == 324 and not features.duplicated(['code', 'year']).any()
frames = []
for name, fields in {
    'balance': ['TOTAL_ASSETS', 'TOTAL_LIABILITIES', 'MONETARYFUNDS', 'ACCOUNTS_RECE', 'INVENTORY', 'ACCOUNTS_PAYABLE'],
    'income': ['OPERATE_INCOME', 'TOTAL_OPERATE_INCOME', 'OPERATE_COST', 'PARENT_NETPROFIT'],
    'cashflow': ['NETCASH_OPERATE'],
}.items():
    raw = pd.read_csv(ROOT / 'data/raw/financials' / (name + '.csv'), dtype={'SECURITY_CODE': str})
    raw['year'] = pd.to_datetime(raw.REPORT_DATE).dt.year
    raw = raw.rename(columns={'SECURITY_CODE': 'code', 'NOTICE_DATE': name + '_notice_date'})
    assert len(raw) == 360 and not raw.duplicated(['code', 'year']).any()
    frames.append(raw[['code', 'year', name + '_notice_date'] + fields])
panel = frames[0].merge(frames[1], on=['code', 'year'], validate='one_to_one').merge(frames[2], on=['code', 'year'], validate='one_to_one')
panel = panel.sort_values(['code', 'year']).reset_index(drop=True)
panel['revenue'] = panel.OPERATE_INCOME.fillna(panel.TOTAL_OPERATE_INCOME)
panel['assets'] = panel.TOTAL_ASSETS
panel['log_revenue'] = np.log(panel.revenue.where(panel.revenue > 0))
panel['log_assets'] = np.log(panel.assets.where(panel.assets > 0))
panel['leverage'] = panel.TOTAL_LIABILITIES / panel.assets.where(panel.assets > 0)
panel['cash_assets'] = panel.MONETARYFUNDS / panel.assets.where(panel.assets > 0)
panel['cashflow_assets'] = panel.NETCASH_OPERATE / panel.assets.where(panel.assets > 0)
panel['sales_growth'] = panel.groupby('code').log_revenue.diff()
panel['downside_sales_growth'] = panel.sales_growth.clip(upper=0)
panel['sales_contraction'] = (panel.sales_growth < 0).astype(float).where(panel.sales_growth.notna())
averages = {}
for field in ['ACCOUNTS_RECE', 'INVENTORY', 'ACCOUNTS_PAYABLE']:
    lag = panel.groupby('code')[field].shift(1)
    averages[field] = ((panel[field] + lag) / 2).where((panel[field] >= 0) & (lag >= 0))
panel['dso'] = 365 * averages['ACCOUNTS_RECE'] / panel.revenue.where(panel.revenue > 0)
panel['dio'] = 365 * averages['INVENTORY'] / panel.OPERATE_COST.where(panel.OPERATE_COST > 0)
panel['dpo'] = 365 * averages['ACCOUNTS_PAYABLE'] / panel.OPERATE_COST.where(panel.OPERATE_COST > 0)
panel['ccc_days'] = panel.dso + panel.dio - panel.dpo
panel['working_capital_efficiency'] = -panel.ccc_days / 365
panel = panel.merge(features, on=['code', 'year'], how='left', validate='one_to_one')
panel['dtd'] = np.log1p(panel.digital_per_10000)
panel['dtd_narrow'] = np.log1p(panel.digital_narrow_per_10000)
panel['partner_diversification'] = 1 - (panel.customer_cr5 + panel.supplier_cr5) / 200
assert panel.customer_cr5.dropna().between(0, 100).all() and panel.supplier_cr5.dropna().between(0, 100).all()
assert panel.partner_diversification.dropna().between(0, 1).all()
panel = panel.merge(cohort, on='code', how='left', validate='many_to_one')
panel['province_used'] = panel.province_report.fillna(panel.province)
panel['province_source'] = np.where(panel.province_report.notna(), 'annual_report_explicit', 'current_profile_fallback')
panel['disclosure_date'] = pd.to_datetime(panel.disclosure_date)

def short_province(value):
    return re.sub(r'省$|市$|壮族自治区$|回族自治区$|维吾尔自治区$|自治区$|特别行政区$', '', str(value))

context_file = ROOT / 'data/raw/pku_dfiic_province_2011_2023.csv'
context = pd.read_csv(context_file)
context['province_used'] = context.prov_name.map(short_province)
context['year'] = context.year.astype(int)
assert len(context) == 403 and not context.duplicated(['province_used', 'year']).any()
assert context.year.min() == 2011 and context.year.max() == 2023
panel['province_used'] = panel.province_used.map(short_province)
panel = panel.merge(context[['province_used', 'year', 'index_aggregate', 'coverage_breadth', 'usage_depth', 'digitization_level']], on=['province_used', 'year'], how='left', validate='many_to_one')
panel['province_baseline'] = panel.code.map(panel.loc[panel.year == 2016].set_index('code').province_used)

for lag, variables in {
    1: ['working_capital_efficiency', 'partner_diversification', 'index_aggregate', 'province_used', 'province_source'],
    2: ['dtd', 'dtd_narrow', 'log_assets', 'leverage', 'cash_assets', 'log_revenue', 'disclosure_date', 'province_used', 'province_source', 'later_cancelled'],
}.items():
    for var in variables:
        panel[f'{var}_l{lag}'] = panel.groupby('code')[var].shift(lag)
panel['outcome_year_start'] = pd.to_datetime(panel.year.astype(str) + '-01-01')
panel['exposure_predates_outcome'] = panel.disclosure_date_l2 < panel.outcome_year_start
main = panel.loc[panel.year.between(2018, 2024)].copy()
main['primary_cohort'] = main.code.isin(primary_codes)
required = ['downside_sales_growth', 'dtd_l2', 'log_assets_l2', 'leverage_l2', 'cash_assets_l2', 'log_revenue_l2']
main['main_complete_case'] = main[required].notna().all(axis=1) & main.exposure_predates_outcome
reference = main.loc[main.main_complete_case & main.primary_cohort]
scaling = {}
for col in ['dtd_l2', 'dtd_narrow_l2', 'index_aggregate_l1']:
    mean, sd = reference[col].mean(), reference[col].std(ddof=1)
    assert sd > 0
    main[col + '_z'] = (main[col] - mean) / sd
    scaling[col] = {'mean': float(mean), 'sd': float(sd)}
size2016 = panel.loc[panel.year == 2016].set_index('code').log_assets
main['large_2016'] = (main.code.map(size2016) > size2016.loc[list(primary_codes)].median()).astype(int)
main['wind'] = (main.sector == 'Wind').astype(int)
main['dtd_x_dfi'] = main.dtd_l2_z * main.index_aggregate_l1_z
main['dtd_x_wind'] = main.dtd_l2_z * main.wind
main['dtd_x_large'] = main.dtd_l2_z * main.large_2016
assert not main.duplicated(['code', 'year']).any()
assert main.loc[main.main_complete_case, 'exposure_predates_outcome'].all()
panel.to_csv(OUT / 'observed_firm_year_panel.csv', index=False, encoding='utf-8-sig')
main.to_csv(OUT / 'analysis_panel.csv', index=False, encoding='utf-8-sig')
missing = main[required + ['working_capital_efficiency_l1', 'partner_diversification_l1', 'index_aggregate_l1']].isna().sum().to_dict()
summary = {'financial_firm_years': len(panel), 'annual_reports': len(features),
           'candidate_outcome_rows': len(main), 'main_complete_case_rows': int(main.main_complete_case.sum()),
           'main_firms': int(reference.code.nunique()), 'outcome_years': sorted(reference.year.unique().tolist()),
           'primary_rows': len(reference), 'primary_firms': len(primary_codes),
           'baseline_business_classifications': business.renewable_majority_2016.astype(str).value_counts().to_dict(),
           'missing_counts_before_complete_case': {k: int(v) for k, v in missing.items()},
           'report_province_explicit': int(features.province_report.notna().sum()),
           'province_fallback_outcome_rows': int((main.province_source_l1 == 'current_profile_fallback').sum()),
           'primary_province_fallback_rows': int((reference.province_source_l1 == 'current_profile_fallback').sum()),
           'scaling': scaling, 'protocol_sha256': sha256((ROOT / 'config/rebuild_protocol.json').read_bytes()).hexdigest(),
           'imputation': 'none', 'context_2024_imputed': False}
(OUT / 'panel_construction_check.json').write_text(json.dumps(summary, indent=2), encoding='utf-8')
print(json.dumps(summary))
