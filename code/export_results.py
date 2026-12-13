"""Render manuscript exhibits from the saved estimates, without refitting models."""
from pathlib import Path
import json
import re
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
from matplotlib import font_manager
from docx import Document
from docx.shared import Pt

ROOT = Path(__file__).resolve().parents[1]
RELEASE = ROOT / 'release'
FIG = RELEASE / 'figures'
TABLES = ROOT / 'analysis/tables'
for path in [FIG, TABLES]:
    path.mkdir(parents=True, exist_ok=True)
R = json.loads((ROOT / 'analysis/results.json').read_text())
P = pd.read_csv(ROOT / 'data/derived/analysis_panel.csv', dtype={'code': str})
P = P.loc[P.primary_cohort].copy()
RAW = pd.read_csv(ROOT / 'data/derived/observed_firm_year_panel.csv', dtype={'code': str})
RAW = RAW.loc[RAW.code.isin(P.code)].copy()
font = font_manager.findfont('Times New Roman', fallback_to_default=False)
assert Path(font).is_file()
plt.rcParams.update({'font.family': 'Times New Roman', 'font.size': 11,
    'text.color': 'black', 'axes.labelcolor': 'black', 'xtick.color': 'black',
    'ytick.color': 'black', 'axes.titlecolor': 'black', 'axes.spines.top': False,
    'axes.spines.right': False, 'savefig.facecolor': 'white', 'figure.facecolor': 'white',
    'pdf.fonttype': 42, 'ps.fonttype': 42, 'axes.unicode_minus': False})
BLUE, ORANGE, GRAY = '#28638e', '#b05c28', '#666666'


def save(fig, stem):
    fig.savefig(FIG / (stem + '.pdf'), bbox_inches='tight')
    fig.savefig(FIG / (stem + '.png'), dpi=360, bbox_inches='tight')
    fig.savefig(FIG / (stem + '.jpg'), dpi=360, bbox_inches='tight', pil_kwargs={'quality': 96})
    plt.close(fig)


def forest(ax, labels, values, lows, highs, color=BLUE):
    y = np.arange(len(labels))
    ax.axvline(0, color='black', lw=.8, ls='--')
    ax.errorbar(values, y, xerr=[np.array(values)-lows, np.array(highs)-values],
                fmt='o', color=color, ecolor=color, capsize=4, ms=6, lw=1.6)
    ax.set_yticks(y, labels)
    ax.invert_yaxis()
    ax.grid(axis='x', color='#dedede', lw=.6)
    ax.set_axisbelow(True)


# Theory diagram: arrows are candidate associations, not estimates.
fig, ax = plt.subplots(figsize=(9.2, 4.8))
ax.set(xlim=(-.1, 10.1), ylim=(-.2, 6.1)); ax.axis('off')
boxes = [(0.1, 2.35, 2.25, 1.25, 'Digital technology\ndisclosure\nFiscal year t - 2'),
         (3.45, 3.8, 2.75, 1.1, 'Reversed cash cycle\nFiscal year t - 1'),
         (3.45, 1.0, 2.75, 1.1, 'Partner diversification\nFiscal year t - 1'),
         (7.5, 2.35, 2.35, 1.25, 'Operating downside\nmin(0, sales growth)\nFiscal year t'),
         (3.1, 5.2, 3.45, .65, 'Regional digital financial inclusion'),
         (3.1, .05, 3.45, .65, 'Geographic exposure: proximity SLX')]
for x, y, w, h, label in boxes:
    ax.add_patch(FancyBboxPatch((x,y),w,h,boxstyle='round,pad=0.08',
                               facecolor='#edf3f7',edgecolor=BLUE,lw=1.1))
    ax.text(x+w/2,y+h/2,label,ha='center',va='center',color='black',fontsize=11)
for start, end in [((2.43,3.05),(7.4,3.05)),((2.43,3.5),(3.4,4.25)),
                   ((6.25,4.25),(7.5,3.5)),((2.43,2.45),(3.4,1.55)),
                   ((6.25,1.55),(7.5,2.45))]:
    ax.annotate('',end,start,arrowprops={'arrowstyle':'->','color':GRAY,'lw':1.1})
ax.text(4.9,3.17,'Conditional association',ha='center',va='bottom',fontsize=10)
ax.annotate('',(6.8,3.05),(6.8,5.5),arrowprops={'arrowstyle':'->','linestyle':':','color':GRAY})
ax.plot([6.63,6.8],[5.5,5.5],color=GRAY,ls=':',lw=1)
save(fig, 'fig01_framework')

# Annual profiles keep different variables on separate axes/panels.
fig, axes = plt.subplots(1,2,figsize=(9.2,3.65),layout='constrained')
yearly = RAW.loc[RAW.year.between(2016,2024)].groupby('year').dtd.agg(['mean','median'])
axes[0].plot(yearly.index,yearly['mean'],'o-',color=BLUE,label='Mean')
axes[0].plot(yearly.index,yearly['median'],'s--',color=ORANGE,label='Median')
axes[0].set(title='(a) Report disclosure intensity',xlabel='Report fiscal year',ylabel='Log dictionary intensity')
axes[0].legend(frameon=False)
annual = P.groupby('year').sales_contraction.mean()*100
axes[1].bar(annual.index,annual,color=BLUE,width=.65)
axes[1].set(title='(b) Firm-years with sales contraction',xlabel='Outcome year',ylabel='Share of 19 firms (%)',ylim=(0,100))
for ax in axes:
    ax.set_xticks(list(range(2016 if ax is axes[0] else 2018,2025,2)))
    ax.grid(axis='y',color='#dedede',lw=.6); ax.set_axisbelow(True)
save(fig,'fig02_profiles')

fig,ax=plt.subplots(figsize=(8.3,4.1),layout='constrained')
v=[R['main'][f'M{i}']['coefficients']['dtd_l2_z'] for i in range(1,7)]
forest(ax,['M1: Bivariate','M2: Controls','M3: Firm effects','M4: Year effects',
           'M5: Firm and year effects','M6: Firm and sector-year effects'],
       [x['b'] for x in v],np.array([x['ci_low'] for x in v]),np.array([x['ci_high'] for x in v]))
ax.set(xlabel='Association per 1 SD of lagged digital disclosure (95% CI)')
save(fig,'fig03_main_models')

ind=R['mechanisms']['indirect_effects']
keys=['total','direct','working_capital','partner_structure','joint_indirect']
fig,ax=plt.subplots(figsize=(8.3,3.9),layout='constrained')
forest(ax,['Total association','Direct conditional association','Cash-cycle indirect association',
           'Partner-structure indirect association','Joint indirect association'],
       [ind[k]['estimate'] for k in keys],np.array([ind[k]['ci_low'] for k in keys]),
       np.array([ind[k]['ci_high'] for k in keys]))
ax.set(xlabel='Estimate and 95% firm-cluster bootstrap interval')
save(fig,'fig04_pathways')

curve=pd.read_csv(ROOT/'analysis/marginal_effects.csv')
assert ((curve.firm_low<0)&(curve.firm_high>0)&(curve.province_low<0)&(curve.province_high>0)).all()
fig,ax=plt.subplots(figsize=(7.7,4.2),layout='constrained')
ax.fill_between(curve.dfi_index,curve.province_low,curve.province_high,color='#dce7ef',label='Province-cluster 95% interval')
ax.fill_between(curve.dfi_index,curve.firm_low,curve.firm_high,color='#9cb9ce',alpha=.75,label='Firm-cluster 95% interval')
ax.plot(curve.dfi_index,curve.firm_effect,color=BLUE,lw=2,label='Conditional slope')
ax.axhline(0,color='black',lw=.8,ls='--')
ax.set(xlabel='Observed lagged digital financial inclusion index',ylabel='Conditional disclosure slope')
ax.legend(frameon=False,fontsize=10,loc='lower left')
save(fig,'fig05_marginal_effects')

fig,axes=plt.subplots(1,3,figsize=(9.4,3.7),layout='constrained',sharey=True)
for panel,ax,h in zip('abc',axes,['200','400','800']):
    s=R['spatial'][h]
    co=[s['coefficients']['dtd_l2_z'],s['coefficients']['W_dtd_l2_z'],s['total_association']]
    forest(ax,['Own','Neighbor','Combined'],[x['b'] for x in co],
           np.array([x['ci_low'] for x in co]),np.array([x['ci_high'] for x in co]))
    ax.set(title='('+panel+') '+h+' km bandwidth',xlabel='Estimate (95% CI)',xlim=(-.63,.63))
save(fig,'fig06_spatial')

pan=pd.read_csv(ROOT/'analysis/pandemic_descriptive_panel.csv',dtype={'code':str})
events=pd.read_csv(ROOT/'analysis/pandemic_descriptive_interactions.csv')
fig,axes=plt.subplots(1,2,figsize=(9.4,3.9),layout='constrained')
for group,color,marker,label in [(True,BLUE,'o','Higher 2018 disclosure (10 firms)'),
                                 (False,ORANGE,'s','Lower 2018 disclosure (9 firms)')]:
    line=pan.loc[pan.high_dtd2018==group].groupby('year').revenue_index_2019.mean()
    axes[0].plot(line.index,line.values,marker+'-',color=color,label=label)
axes[0].set(title='(a) Indexed revenue trajectories',xlabel='Year',ylabel='Mean firm revenue index (2019 = 100)')
axes[0].legend(frameon=False,fontsize=8.5)
axes[1].axhline(0,color='black',lw=.8,ls='--')
axes[1].errorbar(events.year,events.b,yerr=[events.b-events.ci_low,events.ci_high-events.b],
                 fmt='o-',color=BLUE,capsize=3,lw=1.1)
axes[1].set(title='(b) Continuous disclosure interactions',xlabel='Year (2019 reference)',ylabel='Log-revenue interaction (95% CI)')
for ax in axes:
    ax.set_xticks(range(2016,2025,2));ax.grid(axis='y',color='#dedede',lw=.6);ax.set_axisbelow(True)
save(fig,'fig07_pandemic')

cases=pd.read_csv(ROOT/'data/derived/operational_case_checks.csv',dtype={'code':str})
case_table=[]
fig,axes=plt.subplots(1,2,figsize=(9.4,3.8),layout='constrained')
for ax,code,title in zip(axes,['601012','002202'],['(a) LONGi: modules sold','(b) Goldwind: turbines sold']):
    q=cases.loc[cases.code==code].sort_values('year').merge(RAW[['code','year','revenue']],on=['code','year'],validate='one_to_one')
    q['physical_index']=q.external_sales_capacity_mw/q.external_sales_capacity_mw.iloc[0]*100
    q['revenue_index']=q.revenue/q.revenue.iloc[0]*100
    ax.plot(q.year,q.physical_index,'o-',color=BLUE,label='External sales in rated MW')
    ax.plot(q.year,q.revenue_index,'s--',color=ORANGE,label='Consolidated revenue')
    ax.set(title=title,xlabel='Year',ylabel='Index (2019 = 100)',xticks=[2019,2020,2021,2022])
    ax.legend(frameon=False,fontsize=9);ax.grid(axis='y',color='#dedede',lw=.6);ax.set_axisbelow(True)
    case_table.extend(q[['company','year','external_sales_capacity_mw','revenue','physical_index','revenue_index']].to_dict('records'))
save(fig,'fig08_operational_cases')
pd.DataFrame(case_table).to_csv(ROOT/'analysis/operational_comparison.csv',index=False)

# One export per table, reused in the main text and machine-readable supplements.
TABLE_TEX={}
workbook=pd.ExcelWriter(TABLES/'result_tables.xlsx',engine='openpyxl')
doc=Document()
doc.styles['Normal'].font.name='Times New Roman'
doc.styles['Normal'].font.size=Pt(9)


def esc(value):
    return str(value).replace('&',r'\&').replace('%',r'\%').replace('_',r'\_')


def publish(key,title,frame,notes):
    frame.to_csv(TABLES/(key+'.csv'),index=False)
    frame.to_excel(workbook,sheet_name=key[:31],index=False)
    doc.add_heading(title,level=2)
    t=doc.add_table(rows=1,cols=len(frame.columns));t.style='Table Grid'
    for cell,col in zip(t.rows[0].cells,frame.columns):cell.text=str(col)
    for row in frame.itertuples(index=False,name=None):
        for cell,value in zip(t.add_row().cells,row):cell.text=str(value)
    doc.add_paragraph(notes)
    lines=[r'\begin{table}[H]',r'\caption{'+title+r'.\label{tab:'+key+'}}',
           r'\centering\fontsize{8.6}{10.3}\selectfont',r'\begin{adjustbox}{max width=\textwidth}',
           r'\begin{tabular}{l'+'c'*(len(frame.columns)-1)+'}',r'\toprule',
           ' & '.join(esc(c) for c in frame.columns)+r' \\',r'\midrule']
    lines += [' & '.join(esc(v) for v in row)+r' \\' for row in frame.itertuples(index=False,name=None)]
    lines += [r'\bottomrule',r'\end{tabular}',r'\end{adjustbox}',
              r'\begin{adjustwidth}{0cm}{0cm}\footnotesize '+notes+r'\end{adjustwidth}',r'\end{table}']
    content='\n'.join(lines)+'\n'
    (TABLES/(key+'.tex')).write_text(content,encoding='utf-8')
    TABLE_TEX[key]=content


def f(x):return f'{x:.4f}'
def p(x):return '<0.001' if x<.001 else f'{x:.3f}'
def ci(x):return '['+f(x['ci_low'])+', '+f(x['ci_high'])+']'

desc=pd.read_csv(ROOT/'analysis/descriptive_statistics.csv',index_col=0)
labels={'downside_sales_growth':'Operating downside', 'sales_growth':'Log revenue growth',
        'sales_contraction':'Contraction indicator', 'dtd_l2':'Disclosure intensity (raw log)',
        'working_capital_efficiency_l1':'Reversed cash cycle', 'partner_diversification_l1':'Partner diversification',
        'index_aggregate_l1':'Digital financial inclusion', 'log_assets_l2':'Log assets',
        'leverage_l2':'Liabilities / assets', 'cash_assets_l2':'Cash / assets', 'log_revenue_l2':'Log revenue'}
df=pd.DataFrame([{'Variable':label,'N':int(desc.loc[k,'count']),'Mean':f(desc.loc[k,'mean']),
                 'SD':f(desc.loc[k,'std']),'Min':f(desc.loc[k,'min']),'Max':f(desc.loc[k,'max'])} for k,label in labels.items()])
publish('descriptives','Descriptive statistics for the primary analysis',df,
        r'Outcome years are 2018--2024. Disclosure and financial controls refer to fiscal $t-2$; cash-cycle, partner and context measures refer to $t-1$. Digital disclosure is standardized in regressions; its unstandardized log value is reported here. No values are imputed.')

variables={'dtd_l2_z':'Digital disclosure (1 SD)','log_assets_l2':'Log assets',
           'leverage_l2':'Liabilities / assets','cash_assets_l2':'Cash / assets','log_revenue_l2':'Log revenue'}
rows=[]
for term,label in variables.items():
    row={'Term':label}
    se_row={'Term':''}
    for key,model in R['main'].items():
        c=model['coefficients'].get(term)
        row[key]=f(c['b']) if c else ''
        se_row[key]='('+f(c['se'])+')' if c else ''
    rows.append(row)
    rows.append(se_row)
for name,values in [('Firm FE',['No','No','Yes','No','Yes','Yes']),('Year FE',['No','No','No','Yes','Yes','Yes']),
                    ('Sector-year FE',['No','No','No','No','No','Yes']),
                    ('Observations',[133]*6),('Firms',[19]*6),
                    ('Overall R squared',[f(x['r2_overall']) for x in R['main'].values()]),
                    ('Disclosure p value',[p(x['coefficients']['dtd_l2_z']['p']) for x in R['main'].values()])]:
    rows.append(dict(zip(['Term']+list(R['main']),[name]+values)))
publish('main_models','Digital disclosure and operating downside',pd.DataFrame(rows),
        r'Firm-clustered standard errors appear in parentheses below the coefficients. All six specifications use the same 133 observations; controls are measured at $t-2$. M5 is the primary specification. R squared includes fitted fixed effects. M5 has a 95\% confidence interval of $[-0.0362,0.0486]$ and a restricted wild-cluster bootstrap $p$ value of 0.757 (999 draws). No significance stars are used.')

labels_ind={'total':'Total association','direct':'Direct conditional association','working_capital':'Cash-cycle indirect',
            'partner_structure':'Partner-structure indirect','joint_indirect':'Joint indirect'}
df=pd.DataFrame([{'Quantity':labels_ind[k],'Estimate':f(v['estimate']),'95% interval':ci(v)} for k,v in ind.items()])
publish('pathways','Joint statistical pathway decomposition',df,
        r'All equations use the same 131 observations from 19 firms and the same controls and fixed effects. Intervals are percentile intervals from 999 firm-cluster resamples (seed 4728493). Total minus direct equals the sum of coefficient products, with an absolute numerical discrepancy below $10^{-15}$. These are statistical associations, not identified causal indirect effects.')

rows=[]
for key,terms in [('working_capital_efficiency_l1_first_stage',['dtd_l2_z']),
                  ('partner_diversification_l1_first_stage',['dtd_l2_z']),
                  ('joint',['dtd_l2_z','working_capital_efficiency_l1','partner_diversification_l1'])]:
    model=R['mechanisms'][key]
    outcome={'working_capital_efficiency_l1_first_stage':'Cash cycle','partner_diversification_l1_first_stage':'Partner structure','joint':'Operating downside'}[key]
    for term in terms:
        c=model['coefficients'][term]
        rows.append({'Outcome':outcome,'Regressor':variables.get(term,labels.get(term,term)),
                     'Estimate':f(c['b']),'SE':f(c['se']),'p value':p(c['p'])})
publish('pathway_equations','Coefficients in the common-sample pathway equations',pd.DataFrame(rows),
        r'Firm-clustered standard errors; 131 observations in every equation. The reduced total coefficient on this common sample is 0.006859. The outcome equation includes both intermediate variables simultaneously.')

rows=[]
for label,store,term in [('DFI interaction: firm clusters',R['moderation']['firm_cluster'],'dtd_x_dfi'),
                        ('DFI interaction: province clusters',R['moderation']['province_cluster'],'dtd_x_dfi'),
                        ('Wind minus photovoltaic',R['heterogeneity']['sector'],'dtd_x_wind'),
                        ('Large minus small (2016 assets)',R['heterogeneity']['baseline_size'],'dtd_x_large')]:
    c=store['coefficients'][term]
    adjusted='' if term=='dtd_x_dfi' else p(min(1,c['p']*(2 if term=='dtd_x_large' else 1)))
    rows.append({'Contrast':label,'Estimate':f(c['b']),'95% interval':ci(c),'p value':p(c['p']),'Holm p':adjusted})
assert float(rows[-1]['Holm p'])>.05
publish('context_groups','Regional moderation and fixed-group slope contrasts',pd.DataFrame(rows),
        r'All models include firm and year fixed effects and the four controls, using 133 observations. Province inference uses 10 baseline-province clusters. The exact 1024-sign province wild-bootstrap test of the DFI interaction gives $p=0.701$. Holm adjustment is applied to the two exploratory group contrasts, not to the separately reported moderation tests. Group membership is fixed; the 2016 size split uses the primary-cohort median.')

robust_labels={'narrow_dictionary':'Narrow dictionary','broader_candidate_cohort':'All 36 candidate firms',
               'exclude_later_cancelled_exposure':'Exclude later-cancelled reports',
               'explicit_report_province_only':'Explicit historical province only',
               'province_cluster':'Province-cluster inference','full_sales_growth':'Uncensored revenue growth',
               'any_sales_contraction':'Contraction indicator','winsor_1_99':'1st/99th percentile winsorization'}
rows=[]
for key,model in R['robustness'].items():
    c=model['coefficients']['dtd_narrow_l2_z' if key=='narrow_dictionary' else 'dtd_l2_z']
    rows.append({'Specification':robust_labels[key],'N':model['n'],'Firms':model['firms'],
                 'Estimate':f(c['b']),'95% interval':ci(c),'p value':p(c['p'])})
publish('robustness','Prespecified measurement and specification checks',pd.DataFrame(rows),
        r'Each row retains firm and year fixed effects and the four controls. Standard errors are clustered by firm except in the province-cluster row. The contraction indicator has the opposite desirability direction to the main outcome. Historical-province sensitivity requires explicit provinces for both relevant lags. The narrow dictionary is standardized separately; all other rows retain the primary exposure scaling. Winsorization changes values, not the number of rows.')

rows=[]
for h,model in R['spatial'].items():
    for name,c in [('Own disclosure',model['coefficients']['dtd_l2_z']),
                   ('Neighbor disclosure',model['coefficients']['W_dtd_l2_z']),
                   ('Combined association',model['total_association'])]:
        rows.append({'Bandwidth (km)':h,'Quantity':name,'Estimate':f(c['b']),'SE':f(c['se']),'95% interval':ci(c)})
publish('spatial','Exploratory geographic SLX associations',pd.DataFrame(rows),
        r'Each model has 133 observations, firm and year fixed effects, own controls and spatially lagged controls. Weights are row-normalized exponential distance weights with a zero diagonal; 400 km is the primary bandwidth. Combined association equals own plus neighbor coefficients; its interval includes their covariance. Geographic proximity does not establish a buyer--supplier relationship.')

publish('physical_cases','Documented external sales in two illustrative firms',
        pd.DataFrame([{'Firm':row['company'],'Year':row['year'],'External sales (MW)':f"{row['external_sales_capacity_mw']:,.2f}",
                       'Revenue (RMB bn)':f"{row['revenue']/1e9:.3f}"} for row in case_table]),
        r'MW denotes the rated capacity of externally sold modules for LONGi and turbines for Goldwind, not production capacity, installations or total shipments. LONGi states that its 2022 sales include entrusted processing, limiting exact comparability. Source pages, definitions and report hashes are supplied in the data archive. The two firms are illustrative checks, not a representative validation sample.')

workbook.close()
doc.save(TABLES/'result_tables.docx')
(TABLES/'table_fragments.json').write_text(json.dumps(TABLE_TEX,indent=2),encoding='utf-8')
pd.DataFrame([{'test':label,'raw_p':R['heterogeneity'][key]['coefficients'][term]['p'],
               'holm_p':min(1,R['heterogeneity'][key]['coefficients'][term]['p']*mult)}
              for label,key,term,mult in [('Wind minus photovoltaic','sector','dtd_x_wind',1),
                                        ('Large minus small','baseline_size','dtd_x_large',2)]
             ]).to_csv(ROOT/'analysis/heterogeneity_multiplicity.csv',index=False)
print(json.dumps({'figures':len(list(FIG.glob('*.jpg'))),'tables':len(TABLE_TEX),'font_file':font,
                  'all_marginal_intervals_include_zero':True,'primary_rows':len(P)},indent=2))
