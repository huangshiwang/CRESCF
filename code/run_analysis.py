"""Prespecified observational estimates. No matching of the lost study's numbers."""
from pathlib import Path
from itertools import product
from hashlib import sha256
import json
import math
import os

os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')
os.environ.setdefault('OMP_NUM_THREADS', '1')
import numpy as np
import pandas as pd
from scipy.stats import t as student_t
from statsmodels.regression.linear_model import OLS

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'analysis'
OUT.mkdir(exist_ok=True)
SEED = 4728493
DTD = 'dtd_l2_z'
Y = 'downside_sales_growth'
CONTROLS = ['log_assets_l2', 'leverage_l2', 'cash_assets_l2', 'log_revenue_l2']
data = pd.read_csv(ROOT / 'data/derived/analysis_panel.csv', dtype={'code': str})
data = data.loc[data.main_complete_case].reset_index(drop=True)
primary = data.loc[data.primary_cohort].copy().reset_index(drop=True)
assert primary.code.nunique() == 19 and len(primary) == 133
assert primary.exposure_predates_outcome.all()


def design(frame, terms, fe='both'):
    x = pd.DataFrame({'const': np.ones(len(frame))}, index=frame.index)
    for term in terms:
        x[term] = frame[term].astype(float)
    if fe in ['firm', 'both', 'sector_year']:
        x = pd.concat([x, pd.get_dummies(frame.code, prefix='firm', drop_first=True, dtype=float)], axis=1)
    if fe in ['year', 'both', 'sector_year']:
        years = pd.get_dummies(frame.year, prefix='year', drop_first=True, dtype=float)
        x = pd.concat([x, years], axis=1)
        if fe == 'sector_year':
            for col in years:
                x[col + '_wind'] = years[col] * frame.wind
    assert np.isfinite(x.to_numpy()).all()
    assert np.linalg.matrix_rank(x.to_numpy()) == x.shape[1], 'Inspect specification rank instead of silently dropping regressors'
    return x


def estimate(frame, terms, outcome=Y, fe='both', cluster='code'):
    frame = frame.dropna(subset=terms + [outcome, cluster]).reset_index(drop=True)
    x = design(frame, terms, fe)
    assert len(frame) > x.shape[1] and frame[cluster].nunique() > 1
    result = OLS(frame[outcome].to_numpy(float), x).fit(
        cov_type='cluster', cov_kwds={'groups': frame[cluster].astype(str), 'use_correction': True}, use_t=True)
    return result, frame, x


def packed(result, frame, terms, cluster='code'):
    ci = result.conf_int()
    return {'n': len(frame), 'firms': int(frame.code.nunique()), 'clusters': int(frame[cluster].nunique()),
            'r2_overall': float(result.rsquared), 'cluster': cluster,
            'coefficients': {term: {'b': float(result.params[term]), 'se': float(result.bse[term]),
                                    'p': float(result.pvalues[term]), 'ci_low': float(ci.loc[term, 0]),
                                    'ci_high': float(ci.loc[term, 1])} for term in terms},
            'covariance': {a: {b: float(result.cov_params().loc[a, b]) for b in terms} for a in terms}}


def fit_store(store, key, frame, terms, outcome=Y, fe='both', cluster='code'):
    result, frame, x = estimate(frame, terms, outcome, fe, cluster)
    store[key] = packed(result, frame, terms, cluster)
    return result, frame, x


def wild_cluster(result, frame, x, target, cluster='code', repetitions=999):
    """Restricted wild cluster bootstrap; enumerate all signs for at most ten clusters."""
    groups, names = pd.factorize(frame[cluster].astype(str), sort=True)
    restricted_x = x.drop(columns=target)
    restricted = OLS(frame[Y].to_numpy(float), restricted_x).fit()
    observed = abs(float(result.tvalues[target]))
    if len(names) <= 10:
        signs = product([-1., 1.], repeat=len(names))
        total = 2 ** len(names)
        exact = True
    else:
        rng = np.random.default_rng(SEED)
        signs = rng.choice([-1., 1.], size=(repetitions, len(names)))
        total = repetitions
        exact = False
    exceed = valid = 0
    for sign in signs:
        boot_y = np.asarray(restricted.fittedvalues) + np.asarray(restricted.resid) * np.asarray(sign)[groups]
        boot = OLS(boot_y, x).fit(cov_type='cluster', cov_kwds={'groups': groups, 'use_correction': True}, use_t=True)
        value = float(boot.tvalues[target])
        if np.isfinite(value):
            valid += 1
            exceed += abs(value) >= observed - 1e-12
    assert valid == total
    return {'p': exceed / valid if exact else (exceed + 1) / (valid + 1),
            'replications': valid, 'clusters': len(names), 'exact_sign_enumeration': exact, 'seed': SEED}


results = {'protocol_sha256': sha256((ROOT / 'config/rebuild_protocol.json').read_bytes()).hexdigest(),
           'analysis_panel_sha256': sha256((ROOT / 'data/derived/analysis_panel.csv').read_bytes()).hexdigest(),
           'main': {}, 'robustness': {}, 'mechanisms': {}, 'moderation': {}, 'heterogeneity': {}, 'spatial': {}}
models = [([DTD], 'none'), ([DTD] + CONTROLS, 'none'), ([DTD] + CONTROLS, 'firm'),
          ([DTD] + CONTROLS, 'year'), ([DTD] + CONTROLS, 'both'), ([DTD] + CONTROLS, 'sector_year')]
primary_fit = None
for i, (terms, fe) in enumerate(models, 1):
    fitted = fit_store(results['main'], f'M{i}', primary, terms, fe=fe)
    if i == 5:
        primary_fit = fitted
    print(json.dumps({'model': f'M{i}', **results['main'][f'M{i}']['coefficients'][DTD]}), flush=True)
results['main']['M5']['wild_cluster'] = wild_cluster(*primary_fit, DTD)


# R3 diagnostic. Keep M5's original exposure units across omissions.
omissions = []
base = results['main']['M5']['coefficients'][DTD]['b']
for code, block in primary.groupby('code', sort=True):
    keep = primary.loc[primary.code != code]
    fit, kept, _ = estimate(keep, [DTD] + CONTROLS, fe='both', cluster='code')
    assert len(block) == 7 and len(kept) == 126 and kept.code.nunique() == 18
    assert fit.df_resid_inference == 17 and set(kept.year) == set(primary.year)
    coef = packed(fit, kept, [DTD])['coefficients'][DTD]
    # Independent within transformation checks the refit on the balanced panel.
    z = kept[[Y, DTD] + CONTROLS]
    within = z - z.groupby(kept.code).transform('mean') - z.groupby(kept.year).transform('mean') + z.mean()
    verify = np.linalg.lstsq(within[[DTD] + CONTROLS], within[Y], rcond=None)[0][0]
    assert abs(verify - coef['b']) < 1e-10
    omissions.append(dict(omitted_code=code, sector=block.sector.iloc[0], n=len(kept),
                          firms=kept.code.nunique(), **coef, difference=coef['b']-base))
influence = pd.DataFrame(omissions)
assert len(influence) == influence.omitted_code.nunique() == 19
influence.to_csv(OUT / 'leave_one_firm_out.csv', index=False, encoding='utf-8-sig')


# Descriptive sector fits. Group-specific controls and year effects differ from a pooled interaction.
sector_rows = []
for sector, part in primary.groupby('sector', sort=True):
    fit, kept, _ = estimate(part, [DTD] + CONTROLS)
    assert len(kept) == 7 * kept.code.nunique() == {'PV': 77, 'Wind': 56}[sector]
    sector_rows.append(dict(sector=sector, n=len(kept), firms=kept.code.nunique(),
                            **packed(fit, kept, [DTD])['coefficients'][DTD]))
pd.DataFrame(sector_rows).to_csv(OUT / 'sector_fits.csv', index=False)

for key, frame, terms, outcome, fe, cluster in [
    ('narrow_dictionary', primary, ['dtd_narrow_l2_z'] + CONTROLS, Y, 'both', 'code'),
    ('broader_candidate_cohort', data, [DTD] + CONTROLS, Y, 'both', 'code'),
    ('exclude_later_cancelled_exposure', primary.loc[~primary.later_cancelled_l2.astype(bool)], [DTD] + CONTROLS, Y, 'both', 'code'),
    ('explicit_report_province_only', primary.loc[(primary.province_source_l1 == 'annual_report_explicit') & (primary.province_source_l2 == 'annual_report_explicit')], [DTD] + CONTROLS, Y, 'both', 'code'),
    ('province_cluster', primary, [DTD] + CONTROLS, Y, 'both', 'province_baseline'),
    ('full_sales_growth', primary, [DTD] + CONTROLS, 'sales_growth', 'both', 'code'),
    ('any_sales_contraction', primary, [DTD] + CONTROLS, 'sales_contraction', 'both', 'code'),
]:
    fit_store(results['robustness'], key, frame, terms, outcome, fe, cluster)
winsor = primary.copy()
for col in [Y] + CONTROLS:
    winsor[col] = winsor[col].clip(winsor[col].quantile(.01), winsor[col].quantile(.99))
fit_store(results['robustness'], 'winsor_1_99', winsor, [DTD] + CONTROLS)

# All pathway equations use the same observations, controls, FE and weights.
mediators = ['working_capital_efficiency_l1', 'partner_diversification_l1']
common = primary.dropna(subset=mediators).reset_index(drop=True)
first = []
for name in mediators:
    first.append(fit_store(results['mechanisms'], name + '_first_stage', common, [DTD] + CONTROLS, outcome=name)[0])
for name in mediators:
    fit_store(results['mechanisms'], name + '_separate', common, [DTD, name] + CONTROLS)
total_fit, _, _ = fit_store(results['mechanisms'], 'total_common_sample', common, [DTD] + CONTROLS)
joint, _, _ = fit_store(results['mechanisms'], 'joint', common, [DTD] + mediators + CONTROLS)
products_point = [float(first[i].params[DTD] * joint.params[name]) for i, name in enumerate(mediators)]
gap = float(total_fit.params[DTD] - joint.params[DTD] - sum(products_point))
assert abs(gap) < 1e-10, gap

rng = np.random.default_rng(SEED)
firms = common.code.unique()
boot_rows = []
for draw in range(999):
    sampled = rng.choice(firms, len(firms), replace=True)
    parts = [common.loc[common.code == code].assign(code=f'{code}_resample_{j}') for j, code in enumerate(sampled)]
    boot = pd.concat(parts, ignore_index=True)
    base_x = design(boot, [DTD] + CONTROLS)
    full_x = design(boot, [DTD] + mediators + CONTROLS)
    base = np.linalg.lstsq(base_x.to_numpy(), boot[Y].to_numpy(), rcond=None)[0]
    direct = np.linalg.lstsq(full_x.to_numpy(), boot[Y].to_numpy(), rcond=None)[0]
    a = [np.linalg.lstsq(base_x.to_numpy(), boot[name].to_numpy(), rcond=None)[0][1] for name in mediators]
    effects = [a[i] * direct[full_x.columns.get_loc(name)] for i, name in enumerate(mediators)]
    assert abs(base[1] - direct[1] - sum(effects)) < 1e-9
    boot_rows.append([base[1], direct[1], effects[0], effects[1], sum(effects)])
boot_df = pd.DataFrame(boot_rows, columns=['total', 'direct', 'working_capital', 'partner_structure', 'joint_indirect'])
boot_df.to_csv(OUT / 'pathway_cluster_bootstrap.csv', index=False)
points = [float(total_fit.params[DTD]), float(joint.params[DTD]), *products_point, sum(products_point)]
results['mechanisms']['indirect_effects'] = {
    name: {'estimate': points[i], 'ci_low': float(boot_df[name].quantile(.025)), 'ci_high': float(boot_df[name].quantile(.975))}
    for i, name in enumerate(boot_df.columns)}
results['mechanisms']['identity_gap'] = gap
results['mechanisms']['bootstrap_repetitions'] = len(boot_df)
results['mechanisms']['bootstrap_seed'] = SEED
print(json.dumps({'pathway_identity_gap': gap, 'pathway_n': len(common), 'indirect': results['mechanisms']['indirect_effects']}), flush=True)

mod_terms = [DTD, 'index_aggregate_l1_z', 'dtd_x_dfi'] + CONTROLS
moderation, mod_frame, mod_x = fit_store(results['moderation'], 'firm_cluster', primary, mod_terms)
province_fit, province_frame, province_x = fit_store(results['moderation'], 'province_cluster', primary, mod_terms, cluster='province_baseline')
results['moderation']['wild_province'] = wild_cluster(province_fit, province_frame, province_x, 'dtd_x_dfi', cluster='province_baseline')
construction = json.loads((ROOT / 'data/derived/panel_construction_check.json').read_text(encoding='utf-8'))
scale = construction['scaling']['index_aggregate_l1']
grid = np.linspace(mod_frame.index_aggregate_l1.min(), mod_frame.index_aggregate_l1.max(), 101)
grid_z = (grid - scale['mean']) / scale['sd']
curve = pd.DataFrame({'dfi_index': grid, 'dfi_z': grid_z})
for label, fitted, frame, cluster in [('firm', moderation, mod_frame, 'code'), ('province', province_fit, province_frame, 'province_baseline')]:
    cov = fitted.cov_params()
    slope = fitted.params[DTD] + fitted.params.dtd_x_dfi * grid_z
    variance = cov.loc[DTD, DTD] + grid_z ** 2 * cov.loc['dtd_x_dfi', 'dtd_x_dfi'] + 2 * grid_z * cov.loc[DTD, 'dtd_x_dfi']
    assert np.min(variance) > -1e-12
    critical = student_t.ppf(.975, frame[cluster].nunique() - 1)
    curve[label + '_effect'] = slope
    curve[label + '_low'] = slope - critical * np.sqrt(np.maximum(variance, 0))
    curve[label + '_high'] = slope + critical * np.sqrt(np.maximum(variance, 0))
curve.to_csv(OUT / 'marginal_effects.csv', index=False)
results['moderation']['covariance_cross_term_included'] = True
results['moderation']['observed_dfi_range'] = [float(grid[0]), float(grid[-1])]

for key, interaction in [('sector', 'dtd_x_wind'), ('baseline_size', 'dtd_x_large')]:
    fit_store(results['heterogeneity'], key, primary, [DTD, interaction] + CONTROLS)

geo = json.loads((ROOT / 'data/raw/china_province_boundaries.json').read_text(encoding='utf-8'))
def short_name(value):
    import re
    return re.sub(r'省$|市$|壮族自治区$|回族自治区$|维吾尔自治区$|自治区$|特别行政区$', '', value)
locations = {short_name(f['properties']['name']): f['properties']['center'] for f in geo['features'] if f['properties'].get('name') and f['properties'].get('center')}
for bandwidth in [200, 400, 800]:
    parts = []
    for year, frame in primary.groupby('year', sort=True):
        frame = frame.sort_values('code').copy()
        coords = np.radians(np.array([locations[p] for p in frame.province_used_l2]))
        lon, lat = coords[:, 0], coords[:, 1]
        a = np.sin((lat[:, None] - lat[None, :]) / 2) ** 2 + np.cos(lat[:, None]) * np.cos(lat[None, :]) * np.sin((lon[:, None] - lon[None, :]) / 2) ** 2
        distance = 6371.0088 * 2 * np.arcsin(np.sqrt(np.clip(a, 0, 1)))
        w = np.exp(-distance / bandwidth)
        np.fill_diagonal(w, 0)
        w /= w.sum(axis=1, keepdims=True)
        assert np.allclose(w.sum(axis=1), 1) and np.allclose(np.diag(w), 0)
        for name in [DTD] + CONTROLS:
            frame['W_' + name] = w @ frame[name].to_numpy()
        np.save(OUT / f'W_{year}_{bandwidth}km.npy', w)
        frame[['code', 'year', 'province_used_l2']].to_csv(OUT / f'W_order_{year}_{bandwidth}km.csv', index=False, encoding='utf-8-sig')
        parts.append(frame)
    spatial = pd.concat(parts, ignore_index=True)
    terms = [DTD, 'W_' + DTD] + CONTROLS + ['W_' + name for name in CONTROLS]
    fitted, frame, x = fit_store(results['spatial'], str(bandwidth), spatial, terms)
    cov = fitted.cov_params()
    total = float(fitted.params[DTD] + fitted.params['W_' + DTD])
    var = float(cov.loc[DTD, DTD] + cov.loc['W_' + DTD, 'W_' + DTD] + 2 * cov.loc[DTD, 'W_' + DTD])
    critical = student_t.ppf(.975, frame.code.nunique() - 1)
    assert var >= 0
    results['spatial'][str(bandwidth)]['total_association'] = {'b': total, 'se': math.sqrt(var), 'ci_low': total - critical * math.sqrt(var), 'ci_high': total + critical * math.sqrt(var)}
    assert abs(total - sum(results['spatial'][str(bandwidth)]['coefficients'][name]['b'] for name in [DTD, 'W_' + DTD])) < 1e-12

desc_cols = [Y, 'sales_growth', 'sales_contraction', 'dtd_l2', 'dtd_l2_z', 'working_capital_efficiency_l1',
             'partner_diversification_l1', 'index_aggregate_l1'] + CONTROLS
primary[desc_cols].describe().T.to_csv(OUT / 'descriptive_statistics.csv')
primary[desc_cols].corr().to_csv(OUT / 'correlations.csv')
primary.groupby('year')[[Y, 'sales_growth', 'sales_contraction', 'dtd_l2', 'digital_per_10000']].agg(['mean', 'std', 'count']).to_csv(OUT / 'annual_descriptives.csv')
results['sample'] = {'primary_firms': int(primary.code.nunique()), 'primary_rows': len(primary),
                     'candidate_firms': int(data.code.nunique()), 'candidate_rows': len(data),
                     'mechanism_rows': len(common), 'province_clusters': int(primary.province_baseline.nunique()),
                     'years': sorted(primary.year.unique().tolist()),
                     'contraction_rows': int(primary.sales_contraction.sum()),
                     'later_cancelled_exposure_rows': int(primary.later_cancelled_l2.sum())}
results['environment'] = {'numpy': np.__version__, 'pandas': pd.__version__}
(OUT / 'results.json').write_text(json.dumps(results, indent=2, allow_nan=False), encoding='utf-8')
print(json.dumps({'completed': True, 'sample': results['sample'], 'main': results['main']['M5'],
                  'moderation_interaction': results['moderation']['firm_cluster']['coefficients']['dtd_x_dfi'],
                  'moderation_wild': results['moderation']['wild_province']}), flush=True)
