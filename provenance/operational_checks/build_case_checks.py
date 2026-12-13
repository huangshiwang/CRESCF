"""Bounded, source-checked physical case measures and eight independent CR5 checks."""
from pathlib import Path
from hashlib import sha256
from datetime import datetime, timezone
import csv
import json
import re

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'work/operational_checks'
MANIFEST = ROOT / 'data/raw/report_manifest.json'
manifest_hash = sha256(MANIFEST.read_bytes()).hexdigest()
sources = {(r['stock_code'], r['fiscal_year']): r for r in json.loads(MANIFEST.read_text(encoding='utf-8'))['records']}


def pages_of(source):
    return re.split(r'=== PAGE \d+ ===\n', Path(source['text_path']).read_text(encoding='utf-8'))[1:]


def compact(text):
    return re.sub(r'\s+', '', text)


longi = {
    2019: (7394.47, 18, 18, '', '', 23.43, '组件MW8,906.367,394.471,814.5124.1123.4399.28'),
    2020: (23956.71, 19, 19, 24.53, 16, 223.98, '单晶组件MW26,601.5523,956.714,586.02198.68223.9883.70'),
    2021: (37239.58, 21, 22, 38.52, 13, 55.45, '单晶组件MW38,939.5737,239.585,010.8146.3855.459.26'),
    2022: (46083.30, 21, 21, 46.76, 13, 23.75, '单晶组件MW48,191.6546,083.306,442.1923.7623.7528.57'),
}
goldwind = {
    2019: (8171.02, 16, 5861.00, 39.41),
    2020: (12931.66, 15, 8171.02, 58.26),
    2021: (10683.22, 14, 12931.66, -17.39),
    2022: (13870.64, 14, 10683.22, 29.84),
}
rows = []
for code in ['601012', '002202']:
    for year in range(2019, 2023):
        source = sources[code, year]
        pages = pages_of(source)
        row = dict(code=code, year=year, company='LONGi' if code == '601012' else 'Goldwind',
                   product='Monocrystalline photovoltaic modules' if code == '601012' else 'Wind turbine generators',
                   measure='Physical external sales capacity', reported_unit='MW',
                   module_total_shipments_reported_gw='', module_total_shipments_mw='', module_total_shipments_pdf_page='',
                   preceding_year_value_mw_from_same_report='', report_url=source['url'], report_sha256=source['sha256'],
                   disclosure_date=source['disclosure_date'], validation_scope='Two-company illustrative measurement check; not representative construct validation',
                   source_pages_are='PDF page positions', source_verification='Primary PDF text and definitions checked')
        if code == '601012':
            value, page, footnote_page, total_gw, shipment_page, yoy, quote = longi[year]
            assert quote in compact(pages[page - 1]), (code, year, quote)
            assert '不包括自用量' in compact(pages[footnote_page - 1]) or '不含自用量' in compact(pages[footnote_page - 1])
            row.update(reported_value=value, external_sales_capacity_mw=value, external_sales_pdf_page=page,
                       footnote_pdf_page=footnote_page, reported_external_sales_yoy_pct=yoy, source_excerpt=quote,
                       definition_note='External module sales exclude own use. Wafer and cell volumes are excluded; production is not substituted for sales.',
                       comparable_to_preceding_year='yes' if year in [2020, 2021] else 'qualified' if year == 2022 else 'not_assessed_2018')
            if total_gw != '':
                assert f'单晶组件出货量{total_gw:.2f}GW' in compact(pages[shipment_page - 1])
                row.update(module_total_shipments_reported_gw=total_gw, module_total_shipments_mw=total_gw * 1000,
                           module_total_shipments_pdf_page=shipment_page,
                           total_shipments_note='Separately reported rounded module shipments, including own use; not treated as external sales and not arithmetically reconstructed.')
            else:
                row['total_shipments_note'] = 'A total module-shipment quantity was not identified in the checked actual-result passages. It is left missing; the following-year target is excluded and external sales plus own use are not substituted.'
            if year == 2019:
                row['comparability_note'] = 'The 2018 primary report is outside this bounded check; the 2019 report states 23.43% year-on-year growth of external module sales.'
            elif year == 2022:
                row['comparability_note'] = 'Product, MW unit and external-sales/own-use distinction are consistent. The 2022 note says sales include entrusted processing, whereas the 2021 note specifically mentions wafer entrusted processing; module processing scope is not fully reconciled.'
            else:
                row['comparability_note'] = 'Same module product, MW unit and explicit exclusion of own use in consecutive primary reports.'
        else:
            value, page, prior, yoy = goldwind[year]
            quote = f'对外销售机组容量{value:,.2f}MW'
            assert quote in compact(pages[page - 1]), (code, year, quote)
            assert f'{prior:,.2f}' in pages[page - 1]
            row.update(reported_value=value, external_sales_capacity_mw=value, external_sales_pdf_page=page,
                       footnote_pdf_page=page, reported_external_sales_yoy_pct=yoy, source_excerpt=quote,
                       preceding_year_value_mw_from_same_report=prior,
                       definition_note='Explicit external turbine-generator sales capacity, summed across models. The internal-inclusive production/sales table, installations, order backlog and revenue are excluded.',
                       comparable_to_preceding_year='yes_same_report_prior_column',
                       comparability_note='The same external-sales table provides the preceding-year MW total; platform regrouping does not change the total-capacity unit.',
                       total_shipments_note='Not a photovoltaic-module measure; module shipment fields are not applicable.')
        rows.append(row)
assert len(rows) == len({(r['code'], r['year']) for r in rows}) == 8
target = ROOT / 'data/derived/operational_case_checks.csv'
fields = list(dict.fromkeys(k for row in rows for k in row))
with target.open('w', encoding='utf-8-sig', newline='') as file:
    writer = csv.DictWriter(file, fieldnames=fields)
    writer.writeheader(); writer.writerows(rows)
(OUT / 'operational_case_provenance.json').write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding='utf-8')

# Source values were read from the primary pages independently of the parser output.
spot_sources = [
    ('002056', 2018, 11.86, 20.79, 22, 23),
    ('300118', 2022, 12.43, 34.94, 21, 22),
    ('600438', 2021, 26.94, 39.53, 21, 21),
    ('601012', 2019, 22.11, 34.58, 19, 19),
    ('002202', 2020, 38.17, 39.11, 24, 24),
    ('300443', 2019, 65.05, 60.39, 18, 18),
    ('601218', 2017, 77.32, 21.41, 15, 15),
    ('603218', 2024, 53.16, 32.94, 18, 18),
]
selection = json.loads((OUT / 'cr5_spotcheck_selection.json').read_text(encoding='utf-8'))
assert [[r[0], r[1]] for r in spot_sources] == selection['pairs']
features_path = ROOT / 'data/derived/report_features.csv'
feature_hash = sha256(features_path.read_bytes()).hexdigest()
with features_path.open(encoding='utf-8-sig', newline='') as file:
    features = {(r['code'].zfill(6), int(r['year'])): r for r in csv.DictReader(file)}
assert len(features) == 324
spots = []
for code, year, customer, supplier, cp, sp in spot_sources:
    source = sources[code, year]; pages = pages_of(source); feature = features[code, year]
    assert feature['report_sha256'] == source['sha256'] and feature['report_url'] == source['url']
    row = {'code': code, 'year': year, 'source_customer_cr5_pct': customer, 'source_supplier_cr5_pct': supplier,
           'customer_pdf_page': cp, 'supplier_pdf_page': sp, 'report_url': source['url'], 'report_sha256': source['sha256']}
    for side, value, page in [('customer', customer, cp), ('supplier', supplier, sp)]:
        text = compact(pages[page - 1])
        assert f'{value:.2f}%' in text
        label = '客户' if side == 'customer' else '供应商'
        matches = list(re.finditer(r'前[五5][名大]?' + label, text))
        match = next(m for m in matches if f'{value:.2f}%' in text[m.start():m.start() + 120])
        row[side + '_source_excerpt'] = text[match.start():match.start() + 120]
        actual = feature[side + '_cr5']
        row['parser_' + side + '_cr5_pct'] = actual
        row['parser_' + side + '_status'] = feature[side + '_status']
        row[side + '_comparison'] = 'match' if actual and abs(float(actual) - value) < 1e-9 else 'missing_but_source_resolvable' if not actual else 'mismatch'
    row['note'] = ('Initial parser snapshot had customer CR5 missing as ambiguous. The annual CR5 is explicitly 53.16% on p18; the p27 approximate half-year share near 50% and the single-customer 50% threshold are different quantities.' if code == '603218' else '')
    spots.append(row)
with (OUT / 'cr5_spotcheck.csv').open('w', encoding='utf-8-sig', newline='') as file:
    writer = csv.DictWriter(file, fieldnames=list(dict.fromkeys(k for row in spots for k in row)))
    writer.writeheader(); writer.writerows(spots)
assert feature_hash == sha256(features_path.read_bytes()).hexdigest(), 'Parser output changed during the check; rerun against one stable version'
assert manifest_hash == sha256(MANIFEST.read_bytes()).hexdigest()
summary = {'checked_utc': datetime.now(timezone.utc).isoformat(), 'operational_rows': len(rows),
           'operational_csv': str(target), 'cr5_pairs': len(spots), 'parser_snapshot_sha256': feature_hash,
           'cr5_matches': sum(row[side + '_comparison'] == 'match' for row in spots for side in ['customer', 'supplier']),
           'cr5_discrepancies': [{k: v for k, v in row.items()} for row in spots if any(row[s + '_comparison'] != 'match' for s in ['customer', 'supplier'])],
           'raw_source_manifest_unchanged': True, 'root_parser_outputs_unchanged': True,
           'scope': 'Two-company illustrative measurement check and eight fixed CR5 source checks; no regressions or representative validation.'}
(OUT / 'checks_summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps(summary, ensure_ascii=True, indent=2))
