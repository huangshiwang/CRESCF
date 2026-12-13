"""Read the fixed official PKU digital-financial-inclusion vintage; never extrapolate."""
from pathlib import Path
from urllib.request import Request, urlopen
from hashlib import sha256
import csv
import openpyxl

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'data/raw'
OUT.mkdir(parents=True, exist_ok=True)
URL = 'https://idf.pku.edu.cn/docs/2026-03/ce4f653335c84e0daa4f266ea6f13234.xlsx'
EXPECTED = '8b917b63dfcf90b40373e0408bd29c6067d0db53ccb932f5662f0c0c8c70a033'
path = OUT / 'PKU_DFIIC_2011_2023_official.xlsx'
if not path.exists():
    with urlopen(Request(URL, headers={'User-Agent':'Public research reproducibility'}), timeout=45) as response:
        body = response.read()
    assert body.startswith(b'PK') and sha256(body).hexdigest() == EXPECTED
    path.write_bytes(body)
assert sha256(path.read_bytes()).hexdigest() == EXPECTED, 'Official vintage changed; review before replacing'
book = openpyxl.load_workbook(path, read_only=True, data_only=True)
rows = list(book['Provinces'].iter_rows(values_only=True))
columns = list(rows[0])
observed = [dict(zip(columns, row)) for row in rows[1:] if row[0] is not None]
assert len(observed) == len({(r['year'], r['prov_code']) for r in observed}) == 403
assert {r['year'] for r in observed} == set(range(2011,2024))
assert all(sum(r['year']==year for r in observed)==31 for year in range(2011,2024))
assert all(r[k] is not None for r in observed for k in ['index_aggregate','coverage_breadth','usage_depth','digitization_level'])
with (OUT/'pku_dfiic_province_2011_2023.csv').open('w',encoding='utf-8-sig',newline='') as handle:
    writer=csv.DictWriter(handle,fieldnames=columns);writer.writeheader();writer.writerows(observed)
book.close()
print('403 observed province-year records verified; no imputation.')
