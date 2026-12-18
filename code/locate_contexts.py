"""Locate the rule-selected R3 examples in local report text (one per positive report)."""
from pathlib import Path
from hashlib import sha256
from bisect import bisect_right
import csv
import json
import re
import sys
import unicodedata
from extract_report_features import pages_of, clean_pages, pattern, ROOT

raw = Path(sys.argv[1]) if len(sys.argv)>1 else ROOT
dest = ROOT / 'work'
dest.mkdir(exist_ok=True)
def read(path):
    with (ROOT/path).open(encoding='utf-8-sig') as f:
        return list(csv.DictReader(f))
keep = {i['code'] for i in read('data/derived/baseline_business_review.csv')
        if i['renewable_majority_2016'].lower()=='true'}
totals = {(i['code'],int(i['year'])):int(i['digital_count']) for i in read('data/derived/report_features.csv')}
metadata = json.loads((ROOT/'data/raw/report_manifest.json').read_text(encoding='utf-8'))['records']
samples, risks = [], []
for entry in sorted(metadata,key=lambda i:(i['stock_code'],i['fiscal_year'])):
    code,year = entry['stock_code'],entry['fiscal_year']
    if code not in keep or not 2016<=year<=2022: continue
    pages = pages_of((raw/entry['text_path']).read_text(encoding='utf-8'))
    body,headers = clean_pages(pages)
    hits = list(pattern.finditer(body))
    assert len(hits)==totals[code,year]
    if not hits: continue
    # Index source pages after removing the very same running headers and pure page numbers.
    offsets,joined=[],[]
    for page in pages:
        lines = [unicodedata.normalize('NFKC',s).strip() for s in page.splitlines() if s.strip()]
        lines = [s for s in lines if s not in headers and not re.fullmatch(r'\d+(?:/\d+)?',s)]
        compact = re.sub(r'\s+','',''.join(lines))
        offsets.append((offsets[-1] if offsets else 0)+len(compact))
        joined.append(compact)
    assert ''.join(joined)==re.sub(r'\s+','',body)
    first = min(range(len(hits)),key=lambda j:sha256(f"{code}|{year}|{j+1}".encode('ascii')).digest())
    for j,hit in enumerate(hits):
        start,end = hit.span()
        window = body[max(0,start-115):start]+'【'+hit.group()+'】'+body[end:end+115]
        risk = re.search('风险|泄露|病毒|攻击|瘫痪|网络安全|故障|数据安全',window)
        if j!=first and not risk: continue
        pg = bisect_right(offsets,len(re.sub(r'\s+','',body[:start])))+1
        obj = dict(code=code,fiscal_year=year,matches=len(hits),ordinal=j+1,term=hit.group(),
                   page=pg,context_sha256=sha256(window.encode('utf-8')).hexdigest(),
                   report_url=entry['url'],report_sha256=entry['sha256'],context=re.sub(r'\s+',' ',window))
        if j==first: samples.append(obj)
        if risk: risks.append(obj)
assert len(samples)==121 and len(keep)==19
for name,items in [('contexts',samples),('risk_search',risks)]:
    (dest/(name+'.json')).write_text(json.dumps(items,ensure_ascii=False,indent=2),encoding='utf-8')
    print(name,len(items))
path=ROOT/'data/derived/context_readings.csv'
if path.exists():
    saved=read('data/derived/context_readings.csv')
    assert len(saved)==len(samples)
    for a,b in zip(saved,samples):
        assert all(a[k]==str(v) for k,v in b.items() if k!='context')
    print('All 121 context locators and source-window hashes agree.')
