"""Assemble the single editable Overleaf main file; no estimates are changed."""
from pathlib import Path
import json
import re
import shutil

ROOT = Path(__file__).resolve().parents[1]
release = ROOT / 'release'
release.mkdir(exist_ok=True)
text = (ROOT / 'code/manuscript_template.tex').read_text(encoding='utf-8')
tables = json.loads((ROOT / 'analysis/tables/table_fragments.json').read_text())
for name, fragment in tables.items():
    placeholder = '@@TABLE_' + name + '@@'
    assert text.count(placeholder) == 1
    text = text.replace(placeholder, fragment)
verified = (ROOT / 'provenance/reference_verification/verified_bibitems.tex').read_text(encoding='utf-8')
entries = {}
for part in re.split(r'(?=\\bibitem\{)', verified)[1:]:
    key = re.match(r'\\bibitem\{([^}]+)\}', part).group(1)
    assert key not in entries
    entries[key] = part.strip()
keys = []
for group in re.findall(r'\\cite\{([^}]+)\}', text):
    for key in group.split(','):
        assert key in entries, 'Unverified reference: ' + key
        if key not in keys:
            keys.append(key)
assert len(keys) == 35
text = text.replace('@@BIBLIOGRAPHY@@', '\n\n'.join(entries[key] for key in keys))
assert '@@' not in text and '\\added' not in text and '\\deleted' not in text
assert text.count('\\begin{figure}') == 8 and text.count('\\begin{table}') == 9
for asset in re.findall(r'\\includegraphics(?:\[[^]]*\])?\{([^}]+)\}', text):
    assert (release / asset).is_file(), asset
for name in ['main-v3-revised.tex', 'sustainability_4728493_v2_revised.zip']:
    assert name not in text
(release / 'main.tex').write_text(text, encoding='utf-8', newline='\n')
shutil.copytree(ROOT / 'templates/Definitions', release / 'Definitions', dirs_exist_ok=True)
shutil.copy2(ROOT / 'provenance/reference_verification/verified_references.bib', release / 'references.bib')
print(json.dumps({'main': str(release / 'main.tex'), 'references': len(keys), 'tables': 9, 'figures': 8,
                  'words_approx': len(re.sub(r'\\[A-Za-z]+', '', text).split())}))
