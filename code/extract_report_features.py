"""Auditable disclosure counts and explicitly labelled partner concentration percentages."""
from pathlib import Path
from collections import Counter
import csv
import json
import re
import unicodedata

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'data/derived'
OUT.mkdir(parents=True, exist_ok=True)
dictionary = json.loads((ROOT / 'config/digital_dictionary.json').read_text(encoding='utf-8'))
chinese = dictionary['chinese_terms']
latin = dictionary['latin_terms']
tokens = sorted(chinese, key=len, reverse=True)
pattern = re.compile('|'.join(re.escape(x) for x in tokens) +
                     '|(?<![A-Za-z])(?:' + '|'.join(latin) + ')(?![A-Za-z])', re.I)


def pages_of(text):
    parts = re.split(r'(?m)^=== PAGE \d+ ===[^\S\n]*\n?', text)
    return parts[1:] if len(parts) > 1 else [text]


def clean_pages(pages):
    repeated = Counter()
    lines_by_page = []
    for page in pages:
        lines = [unicodedata.normalize('NFKC', x).strip() for x in page.splitlines() if x.strip()]
        lines_by_page.append(lines)
        repeated.update(set(lines[:2] + lines[-2:]))
    headers = {x for x, n in repeated.items() if n >= max(5, len(pages) * .5) and len(x) < 150}
    body = '\n'.join(line for lines in lines_by_page for line in lines
                     if line not in headers and not re.fullmatch(r'\d+(?:/\d+)?', line))
    body = re.sub(r'(?<=[\u4e00-\u9fff])\s+(?=[\u4e00-\u9fff])', '', body)
    return body, sorted(headers)


def concentration(pages, party):
    """Keep a percentage only when explicit labels agree; do not guess ambiguous cells."""
    candidates = []
    kind = '客户' if party == 'customer' else '供应商'
    anchor = re.compile(r'前[五5](?:名|大)(?:销售)?' + kind)
    for number, page in enumerate(pages, 1):
        compact = re.sub(r'\s+', '', unicodedata.normalize('NFKC', page)).replace('(%)', '')
        for start in anchor.finditer(compact):
            window = compact[start.start():start.start() + 180]
            match = re.search(r'占([^%]{0,100}?)(\d+(?:\.\d+)?)%', window)
            if match is None or '关联方' in window[:match.end()]:
                continue
            prefix = window[:match.start()]
            label = match.group(1)
            if re.search(r'超过|接近|不超过|大于|小于|半年度|上半年|下半年|序号|客户名称|供应商名称|第一名|第二名|资料', window[:match.end()]):
                continue
            expected = ('销售' in prefix and ('销售' in label or '营业' in label)) if party == 'customer' else ('采购' in prefix and ('采购' in label or '购货' in label))
            value = float(match.group(2))
            if expected and 0 <= value <= 100:
                candidates.append({'value': value, 'page': number, 'excerpt': window[:match.end()]})
    values = sorted({x['value'] for x in candidates})
    value = values[0] if len(values) == 1 else None
    return value, candidates, 'unique_labelled_value' if len(values) == 1 else ('ambiguous' if values else 'not_extracted')


def province_from_report(pages, province_names, city_lookup=()):
    aliases = {}
    for name in province_names:
        if not isinstance(name, str) or len(name.strip()) < 2:
            continue
        short = re.sub(r'省$|市$|壮族自治区$|回族自治区$|维吾尔自治区$|自治区$|特别行政区$', '', name)
        aliases[name] = short
        if len(short) >= 2:
            aliases[short] = short
    city_provinces = {}
    for city in city_lookup:
        for key in ['city_name', 'city_short']:
            if len(city[key]) >= 2:
                city_provinces.setdefault(city[key], set()).add(city['province'])
    for name, places in city_provinces.items():
        if len(places) == 1:
            aliases[name] = next(iter(places))
    candidates = []
    for number, page in enumerate(pages[:20], 1):
        compact = re.sub(r'\s+', '', unicodedata.normalize('NFKC', page))
        for anchor in re.finditer(r'(?:公司)?注册地址', compact):
            window = compact[anchor.end():anchor.end() + 160]
            window = re.split(r'办公地址|邮政编码|注册资本|历史变更|公司网址|电子信箱|统一社会信用', window)[0]
            if not window:
                continue
            matches = [(window.find(name), -len(name), short) for name, short in aliases.items()
                       if name in window and window.find(name) <= 10]
            if matches:
                first = sorted(matches)[0][2]
                candidates.append({'province': first, 'page': number, 'excerpt': '注册地址' + window[:100]})
    values = {x['province'] for x in candidates}
    return (next(iter(values)) if len(values) == 1 else None), candidates


def self_check():
    assert pattern.findall('人工智能与ERP系统以及ERPSUFFIX') == ['人工智能', 'ERP']
    assert concentration(['前五名客户合计销售金额占年度销售总额比例43.09%'], 'customer')[0] == 43.09
    assert concentration(['前五名客户销售额166.79亿元，占年度销售总额20.20%；其中前五名客户销售额中关联方销售额占年度销售总额2.74%'], 'customer')[0] == 20.20
    assert concentration(['前五名供应商采购额150亿元，占年度采购总额27.18%'], 'supplier')[0] == 27.18
    assert concentration(['前五名客户合计销售金额占年度销售总额比例43.09%\n前五名客户合计销售金额占年度销售总额比例45.00%'], 'customer')[0] is None
    assert province_from_report(['注册地址江苏省苏州市办公地址上海市'], ['江苏省', '上海市', ''])[0] == '江苏'
    assert province_from_report(['注册地址未列明'], ['江苏省', ''])[0] is None
    city_example = [{'city_name': '乌鲁木齐市', 'city_short': '乌鲁木齐', 'province': '新疆'}]
    assert province_from_report(['注册地址乌鲁木齐经济开发区上海路'], ['上海市', '新疆维吾尔自治区'], city_example)[0] == '新疆'
    assert concentration(['前五大客户销售额占年度销售总额的比例超过40%'], 'customer')[0] is None
    assert concentration(['前五名客户销售额占半年度销售总额的接近50%'], 'customer')[0] is None
    assert concentration(['前5名供应商资料序号供应商名称采购额(元)占年度采购总额比例1第一名59,660,509.039.70%'], 'supplier')[0] is None


if __name__ == '__main__':
    self_check()
    manifest = json.loads((ROOT / 'data/raw/report_manifest.json').read_text(encoding='utf-8'))
    assert manifest['selection_rule_version'] == 2 and manifest['state'] == 'complete', 'Wait for finalized earliest-disclosure selection'
    assert manifest['selection_settled'] and manifest['content_validation_version'] >= 1
    records = manifest['records']
    assert len(records) == 324 and all(r['status'] == 'ok' for r in records)
    provinces = [f['properties']['name'] for f in json.loads((ROOT / 'data/raw/china_province_boundaries.json').read_text(encoding='utf-8'))['features']]
    city_lookup = json.loads((ROOT / 'data/raw/province_city_lookup.json').read_text(encoding='utf-8'))
    features, evidence, term_rows = [], [], []
    for record in records:
        text_path = Path(record['text_path'])
        if not text_path.is_absolute():
            text_path = ROOT / text_path
        text = text_path.read_text(encoding='utf-8')
        pages = pages_of(text)
        assert len(pages) == record['pages'], (record['stock_code'], record['fiscal_year'], 'Page provenance mismatch')
        cover = re.sub(r'\s+', '', unicodedata.normalize('NFKC', pages[0]))
        assert not re.search(r'20\d{2}年?年度报告摘要', cover), (record['stock_code'], record['fiscal_year'], 'Summary is not a full report')
        body, removed = clean_pages(pages)
        n_chinese = len(re.findall(r'[\u4e00-\u9fff]', body))
        assert n_chinese >= 5000
        counts = Counter(m.group(0).upper() if m.group(0).upper() in latin else m.group(0) for m in pattern.finditer(body))
        total = sum(counts.values())
        narrow = total - sum(counts[x] for x in dictionary['broad_terms_excluded_in_robustness'])
        customer, ce, cs = concentration(pages, 'customer')
        supplier, se, ss = concentration(pages, 'supplier')
        province, pe = province_from_report(pages, provinces, city_lookup)
        row = {'code': record['stock_code'], 'year': record['fiscal_year'],
               'disclosure_date': record['disclosure_date'], 'later_cancelled': record['later_cancelled'],
               'report_url': record['url'], 'report_sha256': record['sha256'],
               'chinese_chars': n_chinese, 'digital_count': total, 'digital_narrow_count': narrow,
               'digital_per_10000': 10000 * total / n_chinese, 'digital_narrow_per_10000': 10000 * narrow / n_chinese,
               'customer_cr5': customer, 'supplier_cr5': supplier,
               'customer_status': cs, 'supplier_status': ss, 'province_report': province}
        features.append(row)
        evidence.append({'code': row['code'], 'year': row['year'], 'report_url': row['report_url'],
                         'customer_candidates': ce, 'supplier_candidates': se, 'province_candidates': pe,
                         'repeated_header_footer_lines_removed': removed})
        term_rows.extend({'code': row['code'], 'year': row['year'], 'term': term, 'count': counts[term]}
                         for term in chinese + latin)
    for name, rows in [('report_features.csv', features), ('digital_term_counts.csv', term_rows)]:
        with (OUT / name).open('w', encoding='utf-8-sig', newline='') as stream:
            writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
    (OUT / 'extraction_evidence.json').write_text(json.dumps(evidence, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({'reports': len(features), 'customer_extracted': sum(r['customer_cr5'] is not None for r in features),
                      'supplier_extracted': sum(r['supplier_cr5'] is not None for r in features),
                      'province_explicit': sum(r['province_report'] is not None for r in features),
                      'cancelled_historical_reports': sum(r['later_cancelled'] for r in features)}))
