"""Prespecified descriptive trajectories; the common pandemic is not a causal DID design."""
from pathlib import Path
import json
import shutil
import numpy as np
import pandas as pd
from scipy.stats import f as f_distribution
from statsmodels.regression.linear_model import OLS

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'analysis'
results_path = OUT / 'results.json'
before = json.loads(results_path.read_text(encoding='utf-8'))
snapshot = ROOT / 'work/pre_pandemic_check'
snapshot.mkdir(parents=True, exist_ok=True)
if not (snapshot / 'results.json').exists():
    shutil.copy2(results_path, snapshot / 'results.json')
analysis = pd.read_csv(ROOT / 'data/derived/analysis_panel.csv', dtype={'code': str})
codes = set(analysis.loc[analysis.primary_cohort, 'code'])
panel = pd.read_csv(ROOT / 'data/derived/observed_firm_year_panel.csv', dtype={'code': str})
panel = panel.loc[panel.code.isin(codes) & panel.year.between(2016, 2024)].copy().reset_index(drop=True)
base = panel.loc[panel.year == 2018].set_index('code')
assert len(base) == 19 and (pd.to_datetime(base.disclosure_date) < pd.Timestamp('2020-01-01')).all()
raw_exposure = base.dtd
exposure = (raw_exposure - raw_exposure.mean()) / raw_exposure.std(ddof=1)
panel['baseline_dtd2018_z'] = panel.code.map(exposure)
panel['high_dtd2018'] = panel.code.map(raw_exposure) >= raw_exposure.median()
revenue2019 = panel.loc[panel.year == 2019].set_index('code').revenue
panel['revenue_index_2019'] = panel.revenue / panel.code.map(revenue2019) * 100
x = pd.DataFrame({'const': np.ones(len(panel))})
terms = []
for year in range(2016, 2025):
    if year == 2019:
        continue
    name = f'DTD2018_x_{year}'
    x[name] = panel.baseline_dtd2018_z * (panel.year == year)
    terms.append(name)
x = pd.concat([x, pd.get_dummies(panel.code, prefix='firm', drop_first=True, dtype=float),
               pd.get_dummies(panel.year, prefix='year', drop_first=True, dtype=float)], axis=1)
assert np.linalg.matrix_rank(x.to_numpy()) == x.shape[1]
fit = OLS(panel.log_revenue.to_numpy(float), x).fit(
    cov_type='cluster', cov_kwds={'groups': panel.code, 'use_correction': True}, use_t=True)
ci = fit.conf_int()
rows = []
for year in range(2016, 2025):
    name = f'DTD2018_x_{year}'
    if year == 2019:
        rows.append({'year': year, 'b': 0., 'se': 0., 'ci_low': 0., 'ci_high': 0., 'p': None, 'reference': True})
    else:
        rows.append({'year': year, 'b': float(fit.params[name]), 'se': float(fit.bse[name]),
                     'ci_low': float(ci.loc[name, 0]), 'ci_high': float(ci.loc[name, 1]),
                     'p': float(fit.pvalues[name]), 'reference': False})
tests = {}
for label, years in [('pre_period', [2016, 2017, 2018]), ('pandemic_and_after', [2020, 2021, 2022, 2023, 2024])]:
    names = [f'DTD2018_x_{year}' for year in years]
    beta = fit.params[names].to_numpy()
    covariance = fit.cov_params().loc[names, names].to_numpy()
    statistic = float(beta @ np.linalg.solve(covariance, beta) / len(names))
    tests[label] = {'F': statistic, 'df_num': len(names), 'df_denom': 18,
                    'p': float(f_distribution.sf(statistic, len(names), 18))}
pd.DataFrame(rows).to_csv(OUT / 'pandemic_descriptive_interactions.csv', index=False)
panel[['code', 'year', 'revenue', 'log_revenue', 'baseline_dtd2018_z', 'high_dtd2018', 'revenue_index_2019']].to_csv(OUT / 'pandemic_descriptive_panel.csv', index=False)
before['pandemic_descriptive'] = {'n': len(panel), 'firms': len(codes), 'reference_year': 2019,
    'baseline_exposure_fiscal_year': 2018, 'all_exposures_public_before_2020': True,
    'outcome': 'log revenue', 'interpretation': 'Descriptive baseline-exposure interactions, not a causal pandemic treatment effect',
    'coefficients': rows, 'joint_tests': tests}
original_m5 = json.loads((snapshot / 'results.json').read_text())['main']['M5']
assert before['main']['M5'] == original_m5
results_path.write_text(json.dumps(before, indent=2, allow_nan=False), encoding='utf-8')
with (ROOT / 'work/analysis_log.md').open('a', encoding='utf-8') as stream:
    stream.write('\n2026-12-12: Independent audit identified the prespecified pandemic descriptive interaction check was not yet implemented. Added only that check using the frozen source2018 exposure and2019 reference, with no change to main models, samples or coefficients. Main M5 invariance asserted; prior results retained.\n')
print(json.dumps(before['pandemic_descriptive']))
