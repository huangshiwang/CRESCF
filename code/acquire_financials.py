"""Retrieve public annual financial statements for the fixed, outcome-blind cohort."""
from pathlib import Path
from datetime import datetime, timezone
from hashlib import sha256
import csv
import json
import time
import urllib.parse
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'data/raw/financials'
OUT.mkdir(parents=True, exist_ok=True)
BASE = 'https://datacenter-web.eastmoney.com/api/data/v1/get'
with (ROOT / 'data/cohort.csv').open(encoding='utf-8-sig', newline='') as stream:
    codes = [row['code'] for row in csv.DictReader(stream)]
assert len(codes) == len(set(codes)) == 36
dates = [f'{year}-12-31' for year in range(2015, 2025)]
filter_text = '(SECURITY_CODE in (' + ','.join('"' + c + '"' for c in codes) + '))'
filter_text += '(REPORT_DATE in (' + ','.join("'" + d + "'" for d in dates) + '))'
manifest = []
for short, report in [('balance', 'RPT_DMSK_FN_BALANCE'),
                      ('income', 'RPT_DMSK_FN_INCOME'),
                      ('cashflow', 'RPT_DMSK_FN_CASHFLOW')]:
    rows = []
    page = 1
    while True:
        params = {'reportName': report, 'columns': 'ALL', 'filter': filter_text,
                  'pageSize': '500', 'pageNumber': str(page),
                  'sortColumns': 'SECURITY_CODE,REPORT_DATE', 'sortTypes': '1,1',
                  'source': 'WEB', 'client': 'WEB'}
        url = BASE + '?' + urllib.parse.urlencode(params)
        cache = OUT / f'{short}_page_{page}.json'
        if not cache.exists():
            for attempt in range(3):
                try:
                    request = urllib.request.Request(url, headers={'User-Agent': 'Public financial research'})
                    with urllib.request.urlopen(request, timeout=30) as response:
                        body = response.read()
                        assert response.status == 200
                    payload = json.loads(body)
                    assert payload['success'] and payload['result']['data'], payload.get('message')
                    cache.write_bytes(body)
                    break
                except Exception:
                    if attempt == 2:
                        raise
                    time.sleep(2 * (attempt + 1))
        payload = json.loads(cache.read_bytes())
        assert payload['success']
        part = payload['result']['data']
        assert all(row['SECURITY_CODE'] in codes and row['REPORT_DATE'][:10] in dates for row in part)
        rows.extend(part)
        manifest.append({'file': str(cache.relative_to(ROOT)), 'url': url,
                         'report': report, 'page': page, 'rows': len(part),
                         'sha256': sha256(cache.read_bytes()).hexdigest(),
                         'retrieved_utc': datetime.now(timezone.utc).isoformat()})
        if page >= payload['result']['pages']:
            break
        page += 1
        time.sleep(.5)
    keys = sorted({key for row in rows for key in row})
    with (OUT / (short + '.csv')).open('w', encoding='utf-8-sig', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=keys)
        writer.writeheader()
        writer.writerows(rows)
    unique = {(row['SECURITY_CODE'], row['REPORT_DATE'][:10]) for row in rows}
    assert len(unique) == len(rows), 'Inspect duplicate financial statements instead of silently selecting one'
    print(json.dumps({'report': short, 'rows': len(rows), 'firms': len({x[0] for x in unique}),
                      'years': sorted({x[1][:4] for x in unique})}), flush=True)
(OUT / 'source_manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
