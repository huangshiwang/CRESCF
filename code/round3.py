"""Reconstruct the 80-code frame and generate R3 exhibits without accessing external services."""
from pathlib import Path
from collections import Counter
import csv
import json
import statistics

root = Path(__file__).resolve().parents[1]
derived = root / 'data/derived'
out = root / 'analysis'
def read(p):
    with p.open(encoding='utf-8-sig') as f:
        return list(csv.DictReader(f))
def write(p,rows):
    with p.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0])
        w.writeheader()
        w.writerows(rows)

frame=read(root/'data/retrieval_frame.csv')
cohort={r['code']:r for r in read(root/'data/cohort.csv')}
business={r['code']:r for r in read(derived/'baseline_business_review.csv')}
assert len(frame)==len({r['code'] for r in frame})==80
assert len(business)==36 and set(business)==set(cohort)
manifest=json.loads((root/'data/raw/report_manifest.json').read_text(encoding='utf-8'))['records']
reports={(i['stock_code'],i['fiscal_year']):i for i in manifest}
assert len(reports)==len(manifest)==324
flows=[]
choices=[]
for r in frame:
    c=r['code']
    if not r['exchange']: status='Outside SH/SZ match'
    elif r['listing_date']>'2016-12-31': status='Listed later'
    else:
        s=business[c]
        assert r['listing_date']==cohort[c]['listing_date']
        assert reports[c,2016]['sha256']==s['report_sha256'] and s['report_url']==reports[c,2016]['url']
        flag=s['renewable_majority_2016']
        status={'true':'Include','false':'Other','unknown':'Mixed'}[flag]
        share=s['share_pct_used_for_majority']
        basis='not separately quantified'
        if share:
            assert float(share)>50 and status=='Include'
            if s['ratio_numerator_yuan']:
                assert abs(100*float(s['ratio_numerator_yuan'])/float(s['ratio_denominator_total_revenue_yuan'])-float(share))<=.0051
            basis='derived' if s['derived_renewable_lower_bound_pct'] else 'reported'
        elif r['component_pct']:
            share=r['component_pct']
            basis='partial component'
        choices.append(dict(code=c,sector=cohort[c]['sector'],business=r['short_description'],
                            share=share,source=basis,decision=status,pages=r['evidence_pages']))
    flows.append(dict(**r,decision=status,reviewed_2016=c in business,
                      baseline_classification=business[c]['baseline_classification'] if c in business else '',
                      share_pct_used_for_majority=business[c]['share_pct_used_for_majority'] if c in business else '',
                      share_basis=business[c]['majority_basis_type'] if c in business else '',
                      source_pdf=business[c]['report_url'] if c in business else '',
                      pdf_sha256=business[c]['report_sha256'] if c in business else ''))
assert Counter(x['decision'] for x in flows)=={'Outside SH/SZ match':5,'Listed later':39,'Other':13,'Mixed':4,'Include':19}
assert sum(x['source']=='derived' for x in choices)==7
write(derived/'screening_log.csv',flows)
# Verify all counts in the inline sample-flow table against the reconstructed files.
panel=read(derived/'analysis_panel.csv')
main=[x for x in panel if x['primary_cohort'].lower()=='true' and x['main_complete_case'].lower()=='true']
assert len(panel)==252 and len(main)==133 and len({x['code'] for x in main})==19
assert sum(bool(x['partner_diversification_l1'] and x['working_capital_efficiency_l1']) for x in main)==131
assert len(read(out/'pandemic_descriptive_panel.csv'))==171
assert all(len(read(root/'data/raw/financials'/f'{name}.csv'))==360 for name in ['income','balance','cashflow'])
write(out/'tables/firm_screen.csv',choices)
ctx=read(derived/'context_readings.csv')
totals={(r['code'],int(r['year'])):int(r['digital_count']) for r in read(derived/'report_features.csv')}
primary={c for c,r in business.items() if r['renewable_majority_2016']=='true'}
keys={(c,y) for c in primary for y in range(2016,2023) if totals[c,y]}
assert len(keys)==len(ctx)==121 and sum(totals[k] for k in keys)==1255
assert {(x['code'],int(x['fiscal_year'])) for x in ctx}==keys
from hashlib import sha256
for x in ctx:
    c,y=x['code'],int(x['fiscal_year'])
    assert int(x['matches'])==totals[c,y] and reports[c,y]['sha256']==x['report_sha256']
    assert int(x['ordinal'])==min(range(1,totals[c,y]+1),key=lambda j:sha256(f'{c}|{y}|{j}'.encode('ascii')).digest())
audit=Counter(i['context_group'] for i in ctx)
broad=Counter(i['context_group'] for i in ctx if i['term'] in ('信息化','数字化'))
assert sum(broad.values())==60 and set(audit)==set('IPGRAU')
examples=[
 ('I','Use, trial or rollout','002487',2016,'Trial operation of a financial ERP platform'),
 ('P','Plan or objective','300443',2016,'Proposed MES to shorten scheduling delays'),
 ('G','Industry outlook','002506',2020,'AI as a source of semiconductor demand'),
 ('R','Risk response','603218',2022,'Proposed response to low capacity use'),
 ('A','Administrative or financial','600537',2017,'Term in the name of a ministry'),
 ('U','Unclear or generic','300274',2019,'Platform features offered to customers')]
contexts=[]
for key,label,c,y,example in examples:
    row=next(x for x in ctx if x['code']==c and int(x['fiscal_year'])==y)
    assert row['context_group']==key
    contexts.append(dict(context=label,total=audit[key],broad=broad[key],other=audit[key]-broad[key],
                         locator=f"{c}, {y}, p. {row['page']}",example=example))
write(out/'tables/keyword_contexts.csv',contexts)

omits=read(out/'leave_one_firm_out.csv')
assert len(omits)==19 and {o['omitted_code'] for o in omits}==primary
assert all(int(o['n'])==126 and int(o['firms'])==18 for o in omits)
for row in omits:
    assert abs(float(row['b'])-float(row['difference'])-.006193367532352123)<1e-9
stats={'n':len(omits),'median':statistics.median(float(o['b']) for o in omits),
       'n_negative':sum(float(o['b'])<0 for o in omits),
       'intervals_cover_zero':sum(float(o['ci_low'])<=0<=float(o['ci_high']) for o in omits),
       'largest_shift':max(omits,key=lambda o:abs(float(o['difference'])))['omitted_code'],
       'contexts':dict(audit),'broad':dict(broad)}
(out/'round3_checks.json').write_text(json.dumps(stats,indent=2),encoding='utf-8')
print(stats)

extra={}
def table(label,caption,fmt,header,body):
    arr=[r'\begin{table}[H]',r'\caption{'+caption+r'\label{tab:'+label+'}}',
        r'\centering\fontsize{8.5}{10.1}\selectfont\setlength{\tabcolsep}{4pt}',
        r'\begin{adjustbox}{max width=\textwidth}',r'\begin{tabular}{'+fmt+'}',r'\toprule',
        ' & '.join(header)+r' \\', r'\midrule']
    for row in body:
        assert len(row)==len(header)
        arr.append(' & '.join(row)+r' \\')
    arr += [r'\bottomrule',r'\end{tabular}',r'\end{adjustbox}',r'\end{table}']
    extra[label]='\n'.join(arr)+'\n'
    (out/f'tables/{label}.tex').write_text(extra[label],encoding='utf-8',newline='\n')

table('firm_screen','Business evidence and primary selection for all 36 candidates in fiscal 2016.',
      'clrccl',['Code','Business in 2016',r'Share (\%)','Basis','Decision','PDF pages'],
      [[x['code'],x['business'],x['share'] or 'NA',
        {'reported':'D','derived':'C','partial component':'P','not separately quantified':'NA'}[x['source']],
        x['decision'],x['pages'].replace(';',', ')] for x in choices])
table('keyword_contexts','Contexts of one selected keyword occurrence per report with a match.',
      'lrrrlp{4.2cm}',['Context','All','Broad','Other','Code, FY, PDF page','Illustrative meaning'],
      [[x['context'],str(x['total']),str(x['broad']),str(x['other']),x['locator'],x['example']] for x in contexts])
table('influence','Disclosure coefficient after omitting each firm from the primary regression.',
      'ccrrrrr',['Omitted code','Sector','Estimate','Change','Clustered SE',r'95\% interval',r'$p$ value'],
      [[o['omitted_code'],o['sector'],f"{float(o['b']):.4f}",f"{float(o['difference']):.4f}",
        f"{float(o['se']):.4f}",f"[{float(o['ci_low']):.4f}, {float(o['ci_high']):.4f}]",f"{float(o['p']):.3f}"] for o in omits])
(out/'tables/round3_fragments.json').write_text(json.dumps(extra,indent=2),encoding='utf-8')
