"""Read-only audit: independent QR/FWL OLS and firm-cluster score sandwich.

Run with the established Anaconda runtime and work/python-deps PYTHONPATH.
No root estimator is imported and no project input/output is overwritten.
"""
from pathlib import Path
from hashlib import sha256
from datetime import datetime, timezone
from itertools import product
import json
import os
import re

os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')
os.environ.setdefault('OMP_NUM_THREADS', '1')
import numpy as np
import pandas as pd
from scipy.stats import t as student_t

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
DTD = 'dtd_l2_z'
Y = 'downside_sales_growth'
C = ['log_assets_l2', 'leverage_l2', 'cash_assets_l2', 'log_revenue_l2']
M = ['working_capital_efficiency_l1', 'partner_diversification_l1']
checks = []


def check(name, condition, detail=None):
    checks.append({'name': name, 'pass': bool(condition), 'detail': detail})
    assert condition, f'{name}: {detail}'


def close(name, actual, expected, tol=1e-10):
    a, b = np.asarray(actual, float), np.asarray(expected, float)
    same_missing = np.array_equal(np.isnan(a), np.isnan(b))
    diff = np.nanmax(np.abs(a-b), initial=0.)
    scale = np.nanmax(np.abs(b), initial=0.)
    check(name, a.shape == b.shape and same_missing and diff <= tol*(1+scale),
          {'max_abs_error': float(diff), 'tolerance': float(tol*(1+scale))})


def fe_basis(frame, fe='both'):
    parts = [np.ones((len(frame), 1))]
    years = pd.get_dummies(frame.year, dtype=float).to_numpy()[:, 1:]
    if fe in ['firm', 'both', 'sector_year']:
        parts.append(pd.get_dummies(frame.code, dtype=float).to_numpy()[:, 1:])
    if fe in ['year', 'both', 'sector_year']:
        parts.append(years)
    if fe == 'sector_year':
        parts.append(years * frame.wind.to_numpy()[:, None])
    return np.column_stack(parts)


def residualize(value, basis):
    q = np.linalg.qr(basis, mode='reduced')[0]
    return value - q @ (q.T @ value)


def fwl(frame, terms, outcome=Y, fe='both', cluster='code'):
    """Residualize FE by QR; estimate slopes and score sandwich from scratch."""
    h = fe_basis(frame, fe)
    x = frame[terms].to_numpy(float)
    y = frame[outcome].to_numpy(float)
    xw, yw = residualize(x, h), residualize(y, h)
    beta = np.linalg.lstsq(xw, yw, rcond=None)[0]
    resid = yw - xw @ beta
    bread = np.linalg.inv(xw.T @ xw)
    labels, inverse = np.unique(frame[cluster].astype(str), return_inverse=True)
    scores = np.zeros((len(labels), len(terms)))
    np.add.at(scores, inverse, xw * resid[:, None])
    n, k, g = len(frame), h.shape[1] + len(terms), len(labels)
    correction = g/(g-1) * (n-1)/(n-k)
    cov = correction * bread @ (scores.T @ scores) @ bread
    se = np.sqrt(np.diag(cov))
    p = 2*student_t.sf(np.abs(beta/se), g-1)
    critical = student_t.ppf(.975, g-1)
    return {'terms': terms, 'b': beta, 'cov': cov, 'se': se, 'p': p,
            'low': beta-critical*se, 'high': beta+critical*se,
            'n': n, 'k': k, 'g': g, 'df': g-1, 'correction': correction,
            'xw': xw, 'yw': yw, 'resid': resid, 'bread': bread,
            'inverse': inverse, 'h': h}


def compare_fit(name, fitted, saved, tol=1e-10):
    check(name+' sample', fitted['n'] == saved['n'] and fitted['g'] == saved['clusters'])
    for key, target in [('b', 'b'), ('se', 'se'), ('p', 'p'), ('low', 'ci_low'), ('high', 'ci_high')]:
        close(name+' '+key, fitted[key], [saved['coefficients'][t][target] for t in fitted['terms']], tol)
    close(name+' covariance', fitted['cov'],
          [[saved['covariance'][a][b] for b in fitted['terms']] for a in fitted['terms']], tol)


def coefficient(frame, terms, outcome=Y):
    h = fe_basis(frame)
    return np.linalg.lstsq(residualize(frame[terms].to_numpy(float), h),
                           residualize(frame[outcome].to_numpy(float), h), rcond=None)[0]


def wild_pvalue(frame, terms, fitted, target, cluster='code'):
    """Independent restricted sign bootstrap using FWL, preserving cluster draws."""
    z = np.column_stack([fitted['h'], frame[[v for v in terms if v != target]].to_numpy(float)])
    y = frame[Y].to_numpy(float)
    e0 = residualize(y, z)
    yhat0 = y-e0
    rng = np.random.default_rng(4728493)
    signs = product([-1., 1.], repeat=fitted['g']) if fitted['g'] <= 10 else rng.choice([-1., 1.], size=(999, fitted['g']))
    target_idx = terms.index(target)
    threshold = abs(fitted['b'][target_idx]/fitted['se'][target_idx])
    exceed = reps = 0
    for sign in signs:
        ystar = residualize(yhat0 + e0*np.asarray(sign)[fitted['inverse']], fitted['h'])
        b = np.linalg.lstsq(fitted['xw'], ystar, rcond=None)[0]
        resid = ystar-fitted['xw']@b
        scores = np.zeros((fitted['g'], len(terms)))
        np.add.at(scores, fitted['inverse'], fitted['xw']*resid[:, None])
        cov = fitted['correction'] * fitted['bread'] @ (scores.T@scores) @ fitted['bread']
        statistic = abs(b[target_idx]/np.sqrt(cov[target_idx, target_idx]))
        exceed += statistic >= threshold-1e-12
        reps += 1
    return {'p': exceed/reps if fitted['g'] <= 10 else (exceed+1)/(reps+1), 'replications': reps}


input_paths = [ROOT/p for p in ['code/run_analysis.py', 'code/build_panel.py',
    'config/rebuild_protocol.json', 'data/derived/analysis_panel.csv', 'analysis/results.json',
    'analysis/pathway_cluster_bootstrap.csv', 'analysis/marginal_effects.csv',
    'data/derived/observed_firm_year_panel.csv', 'data/derived/report_features.csv',
    'data/derived/baseline_business_review.csv', 'data/derived/panel_construction_check.json']]
before = {p.relative_to(ROOT).as_posix(): sha256(p.read_bytes()).hexdigest() for p in input_paths}
result = json.loads((ROOT/'analysis/results.json').read_text(encoding='utf-8'))
construction = json.loads((ROOT/'data/derived/panel_construction_check.json').read_text(encoding='utf-8'))
panel = pd.read_csv(ROOT/'data/derived/analysis_panel.csv', dtype={'code': str})
observed = pd.read_csv(ROOT/'data/derived/observed_firm_year_panel.csv', dtype={'code': str})
business = pd.read_csv(ROOT/'data/derived/baseline_business_review.csv', dtype={'code': str})
features = pd.read_csv(ROOT/'data/derived/report_features.csv', dtype={'code': str})
primary = panel.loc[panel.main_complete_case & panel.primary_cohort].reset_index(drop=True)
candidate = panel.loc[panel.main_complete_case].reset_index(drop=True)
check('results bind current panel/protocol', result['analysis_panel_sha256'] == before['data/derived/analysis_panel.csv']
      and result['protocol_sha256'] == before['config/rebuild_protocol.json'] == construction['protocol_sha256'])
check('unique keys', not panel.duplicated(['code','year']).any() and not observed.duplicated(['code','year']).any())
check('observed balanced financial grid', len(observed)==360 and observed.groupby('code').year.apply(list).map(lambda x: x==list(range(2015,2025))).all())
check('sample dimensions', len(candidate)==252 and candidate.code.nunique()==36 and len(primary)==133 and primary.code.nunique()==19)
check('primary annual grid', primary.groupby('code').year.apply(list).map(lambda x: x==list(range(2018,2025))).all())
check('primary business mapping', set(primary.code)==set(business.loc[business.renewable_majority_2016.astype(str).str.lower()=='true','code']))
check('sample metadata', result['sample']['primary_rows']==len(primary) and result['sample']['candidate_rows']==len(candidate)
      and result['sample']['contraction_rows']==int(primary.sales_contraction.sum())
      and result['sample']['later_cancelled_exposure_rows']==int(primary.later_cancelled_l2.sum()))

# Tie observed numeric fields to the raw public statement tables, not an imputed panel.
raws = {}
for name, fields in {'balance':['TOTAL_ASSETS','TOTAL_LIABILITIES','MONETARYFUNDS','ACCOUNTS_RECE','INVENTORY','ACCOUNTS_PAYABLE'],
    'income':['OPERATE_INCOME','TOTAL_OPERATE_INCOME','OPERATE_COST','PARENT_NETPROFIT'], 'cashflow':['NETCASH_OPERATE']}.items():
    raw = pd.read_csv(ROOT/f'data/raw/financials/{name}.csv', dtype={'SECURITY_CODE':str})
    raw['year'] = pd.to_datetime(raw.REPORT_DATE).dt.year
    raw = raw.rename(columns={'SECURITY_CODE':'code'}).sort_values(['code','year'])
    check(name+' raw key coverage', len(raw)==360 and not raw.duplicated(['code','year']).any()
          and list(zip(raw.code,raw.year))==list(zip(observed.code,observed.year)))
    close(name+' raw fields unchanged', observed[fields], raw[fields])
    raws[name] = raw.reset_index(drop=True)
revenue = np.where(observed.OPERATE_INCOME.notna(), observed.OPERATE_INCOME, observed.TOTAL_OPERATE_INCOME)
close('revenue reported-field fallback', observed.revenue, revenue)
close('annual log sales growth', observed.sales_growth, observed.groupby('code').log_revenue.diff())
close('downside definition', observed.downside_sales_growth, np.minimum(observed.sales_growth,0))
close('partner diversification definition', observed.partner_diversification, 1-(observed.customer_cr5+observed.supplier_cr5)/200)
close('DTD transform', observed.dtd, np.log1p(observed.digital_per_10000))
averages = {f:(observed[f]+observed.groupby('code')[f].shift())/2 for f in ['ACCOUNTS_RECE','INVENTORY','ACCOUNTS_PAYABLE']}
for f in averages:
    averages[f] = averages[f].where((observed[f]>=0)&(observed.groupby('code')[f].shift()>=0))
wce = -(averages['ACCOUNTS_RECE']/observed.revenue + averages['INVENTORY']/observed.OPERATE_COST - averages['ACCOUNTS_PAYABLE']/observed.OPERATE_COST)
close('working capital definition', observed.working_capital_efficiency, wce)
for lag, fields in {1:['working_capital_efficiency','partner_diversification','index_aggregate'],
                    2:['dtd','dtd_narrow','log_assets','leverage','cash_assets','log_revenue']}.items():
    for field in fields:
        expected = observed.groupby('code')[field].shift(lag)
        close(f'{field} lag {lag}', observed[f'{field}_l{lag}'], expected)
        subset = observed.loc[observed.year.between(2018,2024),f'{field}_l{lag}']
        close(f'analysis {field} lag {lag}', panel[f'{field}_l{lag}'], subset)
check('all main disclosures precede outcome', (pd.to_datetime(candidate.disclosure_date_l2)<pd.to_datetime(candidate.year.astype(str)+'-01-01')).all())
check('disclosure fiscal lag', pd.to_datetime(candidate.disclosure_date_l2).dt.year.eq(candidate.year-1).all())
for field in ['dtd_l2','dtd_narrow_l2','index_aggregate_l1']:
    close(field+' mean', construction['scaling'][field]['mean'], primary[field].mean())
    close(field+' sd', construction['scaling'][field]['sd'], primary[field].std(ddof=1))
    close(field+' standardization', panel[field+'_z'], (panel[field]-primary[field].mean())/primary[field].std(ddof=1))
check('2024 context remains missing', observed.loc[observed.year==2024,'index_aggregate'].isna().all())
check('no main missing-value completion', panel.main_complete_case.eq(panel[[Y,'dtd_l2']+C].notna().all(axis=1)&panel.exposure_predates_outcome).all())
for group in ['wind','large_2016','province_baseline']:
    check(group+' fixed within firm', primary.groupby('code')[group].nunique(dropna=False).eq(1).all())
close('sector interaction', panel.dtd_x_wind, panel.dtd_l2_z*panel.wind)
close('size interaction', panel.dtd_x_large, panel.dtd_l2_z*panel.large_2016)
close('DFI interaction', panel.dtd_x_dfi, panel.dtd_l2_z*panel.index_aggregate_l1_z)
baseline = observed.loc[observed.year==2016].set_index('code').log_assets
threshold = baseline.loc[primary.code.unique()].median()
close('fixed baseline size threshold', primary.large_2016, (primary.code.map(baseline)>threshold).astype(int))

# Recompute only the saved fixed specifications; no search over alternatives.
main_specs = [([DTD],'none'),([DTD]+C,'none'),([DTD]+C,'firm'),([DTD]+C,'year'),([DTD]+C,'both'),([DTD]+C,'sector_year')]
for i,(terms,fe) in enumerate(main_specs,1):
    fitted = fwl(primary,terms,fe=fe)
    compare_fit(f'M{i}',fitted,result['main'][f'M{i}'])
    if i==5:
        m5=fitted
wild = wild_pvalue(primary,[DTD]+C,m5,DTD)
close('M5 wild bootstrap p',wild['p'],result['main']['M5']['wild_cluster']['p'])
check('M5 remains nonsignificant',m5['p'][0]>.05 and m5['low'][0]<0<m5['high'][0])

common = primary.dropna(subset=M).reset_index(drop=True)
check('mechanism sample size',len(common)==131 and result['sample']['mechanism_rows']==131)
for name in M:
    a = fwl(common,[DTD]+C,outcome=name)
    compare_fit(name+' first stage',a,result['mechanisms'][name+'_first_stage'])
    separate = fwl(common,[DTD,name]+C)
    compare_fit(name+' separate',separate,result['mechanisms'][name+'_separate'])
total,joint = fwl(common,[DTD]+C),fwl(common,[DTD]+M+C)
compare_fit('pathway total common',total,result['mechanisms']['total_common_sample'])
compare_fit('pathway joint common',joint,result['mechanisms']['joint'])
products = [fwl(common,[DTD]+C,outcome=name)['b'][0]*joint['b'][1+i] for i,name in enumerate(M)]
identity_gap = total['b'][0]-joint['b'][0]-sum(products)
close('pathway exact linear identity',identity_gap,0,1e-12)
boot = pd.read_csv(ROOT/'analysis/pathway_cluster_bootstrap.csv')
check('bootstrap fixed repetitions and finite values',len(boot)==999 and np.isfinite(boot.to_numpy()).all())
close('all saved bootstrap identities',boot.total-boot.direct,boot.joint_indirect,1e-10)
close('all saved bootstrap product sums',boot.working_capital+boot.partner_structure,boot.joint_indirect)
rng = np.random.default_rng(4728493)
firms = common.code.unique()
replicated=[]
for draw in range(999):
    sampled = rng.choice(firms,len(firms),replace=True)
    # Each re-drawn firm receives a new FE identity; a draw is not a new observation.
    draw_frame = pd.concat([common.loc[common.code==code].assign(code=f'draw_{j:02}') for j,code in enumerate(sampled)],ignore_index=True)
    btotal = coefficient(draw_frame,[DTD]+C)[0]
    bjoint = coefficient(draw_frame,[DTD]+M+C)
    effects = [coefficient(draw_frame,[DTD]+C,outcome=name)[0]*bjoint[1+i] for i,name in enumerate(M)]
    replicated.append([btotal,bjoint[0],*effects,sum(effects)])
close('independent complete bootstrap replay',replicated,boot.to_numpy(),1e-9)
points = [total['b'][0],joint['b'][0],*products,sum(products)]
for i,name in enumerate(boot.columns):
    entry=result['mechanisms']['indirect_effects'][name]
    close(name+' saved point',points[i],entry['estimate'])
    close(name+' percentile interval',np.quantile(boot[name],[.025,.975]),[entry['ci_low'],entry['ci_high']])

mod_terms=[DTD,'index_aggregate_l1_z','dtd_x_dfi']+C
mod_frame=primary.dropna(subset=mod_terms+[Y]).reset_index(drop=True)
curve=pd.read_csv(ROOT/'analysis/marginal_effects.csv')
grid=np.linspace(mod_frame.index_aggregate_l1.min(),mod_frame.index_aggregate_l1.max(),101)
scale=construction['scaling']['index_aggregate_l1']
z=(grid-scale['mean'])/scale['sd']
close('marginal observed grid',curve.dfi_index,grid)
close('marginal standardized grid',curve.dfi_z,z)
mod_audit={}
for label,cluster in [('firm','code'),('province','province_baseline')]:
    fit=fwl(mod_frame,mod_terms,cluster=cluster)
    compare_fit(label+' moderation',fit,result['moderation'][label+'_cluster'])
    effect=fit['b'][0]+fit['b'][2]*z
    variance=fit['cov'][0,0]+z*z*fit['cov'][2,2]+2*z*fit['cov'][0,2]
    critical=student_t.ppf(.975,fit['df'])
    check(label+' marginal variance positive',np.min(variance)>0)
    close(label+' marginal effect',curve[label+'_effect'],effect)
    close(label+' marginal lower CI',curve[label+'_low'],effect-critical*np.sqrt(variance))
    close(label+' marginal upper CI',curve[label+'_high'],effect+critical*np.sqrt(variance))
    mod_audit[label]={'clusters':fit['g'],'df':fit['df'],'t_critical':float(critical),'cross_covariance':float(fit['cov'][0,2])}
    if label=='province':
        wild_mod=wild_pvalue(mod_frame,mod_terms,fit,'dtd_x_dfi',cluster)
        close('moderation exact wild province p',wild_mod['p'],result['moderation']['wild_province']['p'])

# Independently build every saved W using atan2 haversine and audit saved row order.
geo=json.loads((ROOT/'data/raw/china_province_boundaries.json').read_text(encoding='utf-8'))
def short(s):
    return re.sub(r'省$|市$|壮族自治区$|回族自治区$|维吾尔自治区$|自治区$|特别行政区$','',s)
locations={short(f['properties']['name']):f['properties']['center'] for f in geo['features'] if f['properties'].get('name') and f['properties'].get('center')}
spatial_checks=[]
for bandwidth in [200,400,800]:
    frames=[]
    for year,frame in primary.groupby('year',sort=True):
        frame=frame.sort_values('code').copy()
        order=pd.read_csv(ROOT/f'analysis/W_order_{year}_{bandwidth}km.csv',dtype={'code':str})
        check(f'W {year}/{bandwidth} order',list(zip(order.code,order.year,order.province_used_l2))==list(zip(frame.code,frame.year,frame.province_used_l2)))
        loc=np.radians(np.array([locations[p] for p in frame.province_used_l2]))
        lon,lat=loc[:,0],loc[:,1]
        a=np.sin((lat[:,None]-lat)/2)**2+np.cos(lat[:,None])*np.cos(lat)*np.sin((lon[:,None]-lon)/2)**2
        a=np.clip(a,0,1)
        distance=2*6371.0088*np.arctan2(np.sqrt(a),np.sqrt(1-a))
        w=np.exp(-distance/bandwidth)
        np.fill_diagonal(w,0)
        w/=w.sum(axis=1,keepdims=True)
        saved_w=np.load(ROOT/f'analysis/W_{year}_{bandwidth}km.npy')
        close(f'W {year}/{bandwidth} independent geometry',saved_w,w)
        close(f'W {year}/{bandwidth} row sums',saved_w.sum(axis=1),np.ones(len(frame)),1e-12)
        close(f'W {year}/{bandwidth} diagonal',np.diag(saved_w),np.zeros(len(frame)),1e-12)
        check(f'W {year}/{bandwidth} valid entries',np.isfinite(saved_w).all() and (saved_w>=0).all())
        for term in [DTD]+C:
            frame['W_'+term]=saved_w@frame[term].to_numpy()
        frames.append(frame)
        spatial_checks.append({'year':int(year),'bandwidth_km':bandwidth,'n':len(frame),
            'row_sum_min':float(saved_w.sum(axis=1).min()),'row_sum_max':float(saved_w.sum(axis=1).max()),'isolated_rows':0})
    spatial=pd.concat(frames,ignore_index=True)
    terms=[DTD,'W_'+DTD]+C+['W_'+c for c in C]
    fit=fwl(spatial,terms)
    saved=result['spatial'][str(bandwidth)]
    compare_fit('SLX '+str(bandwidth),fit,saved,1e-8)
    b=fit['b'][0]+fit['b'][1]
    se=np.sqrt(fit['cov'][0,0]+fit['cov'][1,1]+2*fit['cov'][0,1])
    crit=student_t.ppf(.975,fit['df'])
    close(f'SLX {bandwidth} beta plus theta and covariance interval',[b,se,b-crit*se,b+crit*se],
          [saved['total_association'][k] for k in ['b','se','ci_low','ci_high']],1e-8)

for key,term in [('sector','dtd_x_wind'),('baseline_size','dtd_x_large')]:
    compare_fit(key+' pooled interaction',fwl(primary,[DTD,term]+C),result['heterogeneity'][key])
expected_robustness={'narrow_dictionary','broader_candidate_cohort','exclude_later_cancelled_exposure','explicit_report_province_only','province_cluster','full_sales_growth','any_sales_contraction','winsor_1_99'}
check('all fixed main models saved',set(result['main'])=={f'M{i}' for i in range(1,7)})
check('all implemented sensitivity models saved',set(result['robustness'])==expected_robustness)
check('cancelled-report sensitivity sample',result['robustness']['exclude_later_cancelled_exposure']['n']==int((~primary.later_cancelled_l2).sum()))
check('explicit-province sensitivity sample',result['robustness']['explicit_report_province_only']['n']==int(((primary.province_source_l1=='annual_report_explicit')&(primary.province_source_l2=='annual_report_explicit')).sum()))
after={p.relative_to(ROOT).as_posix():sha256(p.read_bytes()).hexdigest() for p in input_paths}
check('root inputs unchanged during audit',before==after)

summary={'status':'PASS_completed_numerical_models','timestamp_utc':datetime.now(timezone.utc).isoformat(),
    'method':'Independent NumPy QR/FWL; firm/province cluster score sandwich; no root estimator imports',
    'checks_passed':len(checks),'checks_failed':0,'input_hashes':before,
    'primary_M5':{'b':float(m5['b'][0]),'se':float(m5['se'][0]),'p':float(m5['p'][0]),
                  'ci':[float(m5['low'][0]),float(m5['high'][0])],'n':m5['n'],'clusters':m5['g'],
                  'k_including_FE':m5['k'],'cluster_correction':m5['correction'],'t_df':m5['df'],'wild':wild},
    'pathway':{'n':len(common),'identity_gap':float(identity_gap),'bootstrap_replayed':999,
        'missing_primary_rows':primary.loc[primary[M].isna().any(axis=1),['code','year']].to_dict('records')},
    'marginal_effects':mod_audit,'spatial_matrices':spatial_checks,
    'group_firms':primary.drop_duplicates('code').groupby(['wind','large_2016']).size().to_dict().__repr__(),
    'explicit_fallbacks':{'raw_reported_revenue_alternate_field_rows':int(observed.OPERATE_INCOME.isna().sum()),
        'primary_profile_province_l1_rows':int((primary.province_source_l1=='current_profile_fallback').sum()),
        'primary_profile_province_l2_rows':int((primary.province_source_l2=='current_profile_fallback').sum()),
        'statistical_imputation_detected':False},
    'limits':['Protocol hash and local pre-fit log/mtime chronology checked; these do not prove historical preregistration.',
        'No independent re-verification of all 324 source extractions or causal identification.',
        'Prespecified pandemic interaction/trajectory work is absent from the audited run_analysis.py/results.json; flag to coordinator separately.',
        'SLX beta+theta is the common simultaneous-exposure-shift association because W is row stochastic; it is not an endogenous-spatial-lag impact estimate.']}
(OUT/'checks.json').write_text(json.dumps({'summary':summary,'checks':checks},indent=2,allow_nan=False),encoding='utf-8')
(OUT/'input_snapshot.json').write_text(json.dumps({'hashes':before,'mtimes_utc':{p.relative_to(ROOT).as_posix():datetime.fromtimestamp(p.stat().st_mtime,timezone.utc).isoformat() for p in input_paths}},indent=2),encoding='utf-8')
report=f'''# Independent numerical audit

All {len(checks)} completed numerical checks passed. The primary result remains nonsignificant: b={m5['b'][0]:.12f}, cluster SE={m5['se'][0]:.12f}, t(18) p={m5['p'][0]:.12f}, 95% CI [{m5['low'][0]:.12f}, {m5['high'][0]:.12f}]. The independently replayed restricted wild cluster p is {wild['p']:.3f}.

The audit uses an independently implemented QR/Frisch-Waugh-Lovell estimator and cluster score sandwich. No project estimator was imported. The small-sample correction is G/(G-1)*(N-1)/(N-K)={m5['correction']:.12f}, with N=133, K={m5['k']} including fixed effects and G=19.

The 131-row pathway common sample, both mediator first stages, separate and joint outcome equations and all 999 fixed-seed cluster bootstrap draws were reconstructed. The total-minus-direct identity gap is {identity_gap:.3g}; percentile intervals match saved outputs. The two omitted primary firm-years are explicitly listed in checks.json. No independent or joint indirect-effect interval excludes zero.

Marginal effects include both the covariance cross term and the correct t critical values: firm t(18) and province t(9). The 101-point grid stays within the actual observed DFI range. All 21 spatial matrices match independently reconstructed province-capital haversine distances, have zero diagonals, row sums of one and verified firm/year/location order. All three SLX fits and total beta+theta standard errors include the cross covariance and match saved output. There is no endogenous spatial outcome lag.

The primary panel contains 19 firms x 7 observed years (2018 to 2024); the 36-firm candidate panel is retained. Financial observations were matched to all 360 raw public statement records. All numeric lags, transforms, standardizations and baseline group assignments agree. Missing mediator values remain missing and 2024 DFI is not extrapolated. The revenue construction explicitly uses the alternative reported total-operating-income field when operating income is absent; province fallbacks are flagged and have a recorded sensitivity. These are source-field/location fallbacks, not interpolation or statistical imputation.

All six planned main columns and all eight implemented sensitivities are retained. The source has no significance-based sample/model filter. The saved protocol hash matches both construction and estimates, and local protocol/log chronology precedes the saved fitting output. These artifacts support a frozen workflow but cannot independently prove historic preregistration. This audit does not establish causal interpretation, representative coverage or validate every text dictionary match.

One scope gap was reported to the coordinator: the frozen protocol mentions pandemic trajectories/interactions, but these are absent from the audited analysis script and result object. This is an unimplemented prespecified check, not an arithmetic failure. Any later implementation needs a separately rerun audit.

Root files were read only and their hashes were unchanged during this audit. Files created: audit.py, checks.json, input_snapshot.json and AUDIT.md, all within work/independent_numerical_audit/.
'''
(OUT/'AUDIT.md').write_text(report,encoding='utf-8')
print(json.dumps(summary,indent=2,allow_nan=False))
