"""Retrieve the frozen source PDFs and re-extract editable text, checking every hash."""
from pathlib import Path
from urllib.request import Request, urlopen
from hashlib import sha256
import argparse
import json
import re
import time
import pypdfium2 as pdfium
from extract_report_features import clean_pages, pages_of

ROOT = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--limit', type=int, help='Bound a source-access smoke check; omit for the complete frozen corpus')
args = parser.parse_args()
records = json.loads((ROOT / 'data/raw/report_manifest.json').read_text(encoding='utf-8'))['records']
if args.limit is not None:
    assert args.limit > 0
    records = records[:args.limit]
for row in records:
    stem = row['stock_code'] + '_' + str(row['fiscal_year'])
    path = ROOT / 'data/raw/reports' / (stem + '.pdf')
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        request = Request(row['url'], headers={'User-Agent': 'Public corporate research reproducibility'})
        with urlopen(request, timeout=60) as response:
            body = response.read()
        assert body.startswith(b'%PDF') and sha256(body).hexdigest() == row['sha256'], 'Source vintage changed: '+stem
        path.write_bytes(body)
        time.sleep(.4)
    assert sha256(path.read_bytes()).hexdigest() == row['sha256'], 'Cached source hash mismatch: '+stem
    doc = pdfium.PdfDocument(str(path))
    assert len(doc) == row['pages']
    pages = []
    for index in range(len(doc)):
        page = doc[index]
        textpage = page.get_textpage()
        pages.append(textpage.get_text_range())
        textpage.close(); page.close()
    doc.close()
    text = '\n\n'.join('=== PAGE '+str(i+1)+' ===\n'+value for i,value in enumerate(pages))
    assert len(re.findall(r'[\u4e00-\u9fff]', text)) >= 5000
    target = path.with_suffix('.txt')
    if target.exists():
        # Windows write/read can add blank lines to PDFium CRLF text. Compare the
        # exact analytical body and removed headers; preserve the original file.
        old = pages_of(target.read_text(encoding='utf-8'))
        assert len(old) == len(pages) and clean_pages(old) == clean_pages(pages), 'Analytical text changed; review PDFium version: '+stem
    else:
        target.write_text(text.replace('\r\n','\n'), encoding='utf-8', newline='\n')
    print(json.dumps({'code':row['stock_code'],'year':row['fiscal_year'],'pages':row['pages'],'hash_verified':True}),flush=True)
