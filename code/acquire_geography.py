"""Public province/city lookup for addresses explicitly stated in source reports."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'data/raw/geography'
OUT.mkdir(parents=True, exist_ok=True)
province_file = ROOT / 'data/raw/china_province_boundaries.json'
provinces = json.loads(province_file.read_text(encoding='utf-8'))['features']
provinces = [p['properties'] for p in provinces if p['properties'].get('name') and int(p['properties']['adcode']) < 710000]
assert len(provinces) == 31


def fetch(province):
    code = province['adcode']
    short = province['name'].replace('壮族自治区', '').replace('回族自治区', '').replace('维吾尔自治区', '').replace('自治区', '').removesuffix('省').removesuffix('市')
    url = f'https://geo.datav.aliyun.com/areas_v3/bound/{code}_full.json'
    path = OUT / f'{code}_cities.json'
    if not path.exists():
        with urllib.request.urlopen(url, timeout=30) as response:
            body = response.read()
            assert response.status == 200
        assert json.loads(body)['features']
        path.write_bytes(body)
    rows = []
    for feature in json.loads(path.read_text(encoding='utf-8'))['features']:
        properties = feature['properties']
        name = properties.get('name') or ''
        if len(name) >= 2:
            rows.append({'city_name': name, 'city_short': name.removesuffix('市'),
                         'province': short, 'source_url': url, 'adcode': properties['adcode']})
    return rows


with ThreadPoolExecutor(max_workers=4) as pool:
    cities = [row for part in pool.map(fetch, provinces) for row in part]
(ROOT / 'data/raw/province_city_lookup.json').write_text(json.dumps(cities, ensure_ascii=False, indent=2), encoding='utf-8')
assert any(r['city_name'] == '厦门市' and r['province'] == '福建' for r in cities)
assert any(r['city_name'] == '乌鲁木齐市' and r['province'] == '新疆' for r in cities)
print(json.dumps({'provinces': len(provinces), 'city_lookup_rows': len(cities)}))
