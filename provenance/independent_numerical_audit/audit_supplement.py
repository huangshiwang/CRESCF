"""Independent, read-only pandemic supplement and fixed CR5 refresh audit."""
from pathlib import Path
from hashlib import sha256
from datetime import datetime, timezone
import json
import os

os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')
os.environ.setdefault('OMP_NUM_THREADS', '1')
import numpy as np
import pandas as pd
from scipy.stats import t as student_t, f as f_distribution

ROOT=Path(__file__).resolve().parents[2]
OUT=Path(__file__).resolve().parent
paths=[ROOT/p for p in ['code/pandemic_check.py','analysis/pandemic_descriptive_interactions.csv',
    'analysis/pandemic_descriptive_panel.csv','analysis/results.json','data/derived/analysis_panel.csv',
    'data/derived/observed_firm_year_panel.csv','data/derived/report_features.csv',
    'work/operational_checks/cr5_spotcheck.csv','work/pre_pandemic_check/results.json']]
hashes={p.relative_to(ROOT).as_posix():sha256(p.read_bytes()).hexdigest() for p in paths}
checks=[]


def check(name,condition,detail=None):
    checks.append({'name':name,'pass':bool(condition),'detail':detail})
    assert condition, f'{name}: {detail}'


def close(name,a,b,tol=1e-10):
    a,b=np.asarray(a,float),np.asarray(b,float)
    diff=float(np.nanmax(abs(a-b),initial=0))
    limit=tol*(1+float(np.nanmax(abs(b),initial=0)))
    check(name,a.shape==b.shape and np.array_equal(np.isnan(a),np.isnan(b)) and diff<=limit,
          {'max_abs_error':diff,'tolerance':limit})


result=json.loads((ROOT/'analysis/results.json').read_text(encoding='utf-8'))
old=json.loads((ROOT/'work/pre_pandemic_check/results.json').read_text(encoding='utf-8'))
first_audit=json.loads((OUT/'checks.json').read_text(encoding='utf-8'))
snapshot_hash_matches=hashes['analysis/results.json']==first_audit['summary']['input_hashes']['analysis/results.json']
check('current result hash matches first audit snapshot',snapshot_hash_matches)
check('original audited panel hash preserved',hashes['data/derived/analysis_panel.csv']==first_audit['summary']['input_hashes']['data/derived/analysis_panel.csv'])
check('all previous result sections invariant',{k:v for k,v in result.items() if k!='pandemic_descriptive'}==old)
check('primary M5 invariant',result['main']['M5']==old['main']['M5'])
analysis=pd.read_csv(ROOT/'data/derived/analysis_panel.csv',dtype={'code':str})
observed=pd.read_csv(ROOT/'data/derived/observed_firm_year_panel.csv',dtype={'code':str})
features=pd.read_csv(ROOT/'data/derived/report_features.csv',dtype={'code':str})
saved_panel=pd.read_csv(ROOT/'analysis/pandemic_descriptive_panel.csv',dtype={'code':str})
saved_coefs=pd.read_csv(ROOT/'analysis/pandemic_descriptive_interactions.csv')
codes=set(analysis.loc[analysis.primary_cohort,'code'])
panel=observed.loc[observed.code.isin(codes)&observed.year.between(2016,2024)].reset_index(drop=True)
check('pandemic fixed cohort and years',len(codes)==19 and len(panel)==171
      and panel.groupby('code').year.apply(list).map(lambda x:x==list(range(2016,2025))).all())
check('pandemic panel key identity',list(zip(panel.code,panel.year))==list(zip(saved_panel.code,saved_panel.year)))
check('no missing or nonpositive revenue',panel.revenue.gt(0).all() and panel.log_revenue.notna().all())
close('saved observed revenue',saved_panel.revenue,panel.revenue)
close('saved log revenue',saved_panel.log_revenue,np.log(panel.revenue))
base=panel.loc[panel.year==2018].set_index('code')
source2018=features.loc[features.year==2018].set_index('code').loc[base.index]
check('FY2018 source provenance',base.report_sha256.eq(source2018.report_sha256).all()
      and base.report_url.eq(source2018.report_url).all())
check('FY2018 exposure public before2020',(pd.to_datetime(base.disclosure_date)<pd.Timestamp('2020-01-01')).all())
close('FY2018 disclosure exposure',base.dtd,np.log1p(source2018.digital_per_10000))
exposure=(base.dtd-base.dtd.mean())/base.dtd.std(ddof=1)
z=panel.code.map(exposure).to_numpy()
close('baseline exposure cross-sectional standardization',saved_panel.baseline_dtd2018_z,z)
check('baseline exposure fixed within firm',saved_panel.groupby('code').baseline_dtd2018_z.nunique().eq(1).all())
expected_high=panel.code.map(base.dtd)>=base.dtd.median()
check('fixed descriptive median groups',expected_high.eq(saved_panel.high_dtd2018).all())
revenue2019=panel.loc[panel.year==2019].set_index('code').revenue
close('2019 revenue index',saved_panel.revenue_index_2019,panel.revenue/panel.code.map(revenue2019)*100)
close('2019 index reference',saved_panel.loc[saved_panel.year==2019,'revenue_index_2019'],np.repeat(100.,19))

# Independent QR/FWL, never import pandemic_check.py or its OLS estimator.
years=[y for y in range(2016,2025) if y!=2019]
x=np.column_stack([z*(panel.year.to_numpy()==year) for year in years])
h=np.column_stack([np.ones(len(panel)),pd.get_dummies(panel.code,dtype=float).to_numpy()[:,1:],
                   pd.get_dummies(panel.year,dtype=float).to_numpy()[:,1:]])
q=np.linalg.qr(h,mode='reduced')[0]
xw=x-q@(q.T@x)
y=panel.log_revenue.to_numpy()
yw=y-q@(q.T@y)
b=np.linalg.lstsq(xw,yw,rcond=None)[0]
u=yw-xw@b
bread=np.linalg.inv(xw.T@xw)
groups,indices=np.unique(panel.code,return_inverse=True)
scores=np.zeros((len(groups),len(years)))
np.add.at(scores,indices,xw*u[:,None])
n,k,g=len(panel),h.shape[1]+x.shape[1],len(groups)
correction=g/(g-1)*(n-1)/(n-k)
cov=correction*bread@(scores.T@scores)@bread
se=np.sqrt(np.diag(cov))
p=2*student_t.sf(abs(b/se),g-1)
critical=student_t.ppf(.975,g-1)
check('all nine interaction rows retained',saved_coefs.year.tolist()==list(range(2016,2025)))
nonref=saved_coefs.loc[~saved_coefs.reference]
check('2019 only omitted interaction',nonref.year.tolist()==years and saved_coefs.loc[saved_coefs.reference,'year'].tolist()==[2019])
reference=saved_coefs.loc[saved_coefs.year==2019]
close('2019 fixed reference coefficients',reference[['b','se','ci_low','ci_high']],np.zeros((1,4)))
check('2019 reference p unestimated',reference.p.isna().all())
for key,actual in [('b',b),('se',se),('p',p),('ci_low',b-critical*se),('ci_high',b+critical*se)]:
    close('pandemic independent '+key,nonref[key],actual)
saved=result['pandemic_descriptive']
check('pandemic result metadata',saved['n']==171 and saved['firms']==19 and saved['reference_year']==2019
      and saved['baseline_exposure_fiscal_year']==2018 and saved['all_exposures_public_before_2020'])
saved_json=pd.DataFrame(saved['coefficients'])
close('CSV/JSON interaction values',saved_coefs[['year','b','se','p','ci_low','ci_high']],saved_json[['year','b','se','p','ci_low','ci_high']])
tests={}
for label,subset in [('pre_period',[2016,2017,2018]),('pandemic_and_after',[2020,2021,2022,2023,2024])]:
    ix=[years.index(y) for y in subset]
    statistic=float(b[ix]@np.linalg.solve(cov[np.ix_(ix,ix)],b[ix])/len(ix))
    probability=float(f_distribution.sf(statistic,len(ix),g-1))
    target=saved['joint_tests'][label]
    close(label+' joint F',statistic,target['F'])
    close(label+' joint p',probability,target['p'])
    check(label+' degrees of freedom',target['df_num']==len(ix) and target['df_denom']==g-1)
    tests[label]={'F':statistic,'p':probability,'df_num':len(ix),'df_denom':g-1}

# Retain every source value and historical parser field from the fixed manual audit.
manual=pd.read_csv(ROOT/'work/operational_checks/cr5_spotcheck.csv',dtype={'code':str})
fixed={('002056',2018),('300118',2022),('600438',2021),('601012',2019),
       ('002202',2020),('300443',2019),('601218',2017),('603218',2024)}
check('CR5 selection remains fixed',len(manual)==8 and set(zip(manual.code,manual.year))==fixed)
current=features.set_index(['code','year']).loc[list(zip(manual.code,manual.year))].reset_index()
check('CR5 source PDFs unchanged',manual.report_sha256.eq(current.report_sha256).all() and manual.report_url.eq(current.report_url).all())
refreshed=manual.copy()
for kind in ['customer','supplier']:
    values=current[kind+'_cr5'].to_numpy()
    close('current '+kind+' CR5 vs manual',values,manual['source_'+kind+'_cr5_pct'])
    refreshed['current_parser_'+kind+'_cr5_pct']=values
    refreshed['current_parser_'+kind+'_status']=current[kind+'_status'].to_numpy()
    refreshed['current_'+kind+'_comparison']=np.where(np.isclose(values,manual['source_'+kind+'_cr5_pct']),'match','discrepancy')
refreshed['refresh_utc']=datetime.now(timezone.utc).isoformat()
refreshed.to_csv(OUT/'cr5_spotcheck_refreshed.csv',index=False,encoding='utf-8-sig')
after={p.relative_to(ROOT).as_posix():sha256(p.read_bytes()).hexdigest() for p in paths}
check('root and prior manual files unchanged',hashes==after)
summary={'status':'PASS','checks_passed':len(checks),'checks_failed':0,
         'timestamp_utc':datetime.now(timezone.utc).isoformat(),'input_hashes':hashes,
         'pandemic':{'n':n,'firms':g,'years':[2016,2024],'K_including_FE':k,'t_df':g-1,
            'small_sample_correction':correction,'t_critical':float(critical),'joint_tests':tests,
            'all_individual_intervals_include_zero':bool(((b-critical*se)<0).all() and ((b+critical*se)>0).all()),
            'exposure_disclosure_min':str(pd.to_datetime(base.disclosure_date).min().date()),
            'exposure_disclosure_max':str(pd.to_datetime(base.disclosure_date).max().date())},
         'current_result_matches_first_audit_byte_hash':snapshot_hash_matches,
         'original_audited_result_sha256':first_audit['summary']['input_hashes']['analysis/results.json'],
         'cr5':{'fixed_firm_year_pairs':8,'numeric_matches':16,'discrepancies':0,
            'resolved_previous_missing_value':'603218 FY2024 customer CR5 = 53.16 percent'},
         'limits':['Pandemic interactions are descriptive and do not identify a causal treatment effect.',
             'The baseline exposure is measured in the FY2018 report disclosed in2019; interactions for2016-2018 are retrospective associations.',
             'The CR5 refresh verifies the same eight fixed manual readings, not a representative parser accuracy study.']}
(OUT/'supplement_checks.json').write_text(json.dumps({'summary':summary,'checks':checks},indent=2,allow_nan=False),encoding='utf-8')
report=f'''# Pandemic and CR5 supplement audit

All {len(checks)} checks passed. The independent QR/FWL estimator reproduces all eight estimated FY2016 to FY2024 interactions, with FY2019 as the omitted reference, for the same 19 firms (171 observed rows). Coefficients, firm-cluster covariance, standard errors, t(18) probabilities and confidence limits agree. K including firm/year effects is {k}; the finite-sample correction is {correction:.12f}.

The FY2018 disclosure exposure was standardized across the 19 baseline firms and remains fixed within each firm. Its report disclosure dates are {summary['pandemic']['exposure_disclosure_min']} to {summary['pandemic']['exposure_disclosure_max']}, all before2020. Revenue indices use each firm's actual2019 revenue. Neither the continuous exposure nor descriptive median grouping changes by outcome or significance.

The independent pre-period joint test is F(3,18)={tests['pre_period']['F']:.12f}, p={tests['pre_period']['p']:.12f}; the pandemic-and-after test is F(5,18)={tests['pandemic_and_after']['F']:.12f}, p={tests['pandemic_and_after']['p']:.12f}. Every estimated individual interval includes zero. These tests are descriptive; lack of a significant pre-period test does not establish parallel trends or causal identification. Baseline2018 disclosure is retrospective relative to the2016 to2018 interactions.

The result object preserves every section from its pre-pandemic snapshot exactly, including M5. Its current byte hash also matches the original332-check audit's recorded result hash. The first audit began after the supplement was added at02:39:12 UTC, so that first hash already included pandemic_descriptive. The different pre-pandemic snapshot hash is expected: excluding the added section reproduces the snapshot's exact JSON content. There is no result-lineage discrepancy.

Clarification of the first audit's scope-gap wording: the initial code review identified the missing pandemic check, which the coordinator implemented in parallel before the first audit executed. The first audit did not verify that new section and its written statement that the result field was still absent was stale. This supplement closes that verification gap; the earlier332-check numerical conclusions remain unchanged.

All16 current customer/supplier CR5 values match the same eight fixed manual source pairs. The prior missing603218 FY2024 customer entry now equals the explicitly reported53.16 percent. The manual readings, source PDF hashes, report URLs, excerpts and original parser snapshot columns remain unchanged. Refreshed comparisons are in cr5_spotcheck_refreshed.csv. This check supports those16 values and does not estimate general extraction accuracy.

No root file, prior audit output or manual source record was modified by this supplement audit. New files are audit_supplement.py, supplement_checks.json, cr5_spotcheck_refreshed.csv and SUPPLEMENT_AUDIT.md in the same audit folder.
'''
(OUT/'SUPPLEMENT_AUDIT.md').write_text(report,encoding='utf-8')
print(json.dumps(summary,indent=2,allow_nan=False))
