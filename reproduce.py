"""Rebuild the analysis, tables and figures from the supplied observed source-derived data."""
from pathlib import Path
import json
import math
import os
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
os.environ.setdefault('OPENBLAS_NUM_THREADS','1')
os.environ.setdefault('OMP_NUM_THREADS','1')
os.environ.setdefault('MPLCONFIGDIR',str(ROOT/'work/mplconfig'))
(ROOT/'work').mkdir(exist_ok=True)
reference=json.loads((ROOT/'analysis/results.json').read_text(encoding='utf-8'))
v4_expected = {path: path.read_text(encoding='utf-8-sig') for path in
               (ROOT/'analysis/leave_one_firm_out.csv', ROOT/'analysis/sector_fits.csv',
                ROOT/'analysis/round3_checks.json')}
for script in ['build_panel.py','run_analysis.py','pandemic_check.py','export_results.py','round3.py']:
    subprocess.run([sys.executable,str(ROOT/'code'/script)],cwd=ROOT,check=True)
actual=json.loads((ROOT/'analysis/results.json').read_text(encoding='utf-8'))


def compare(a,b,path='results'):
    if isinstance(a,dict):
        assert a.keys()==b.keys(),path
        for key in a:
            if key=='environment':
                continue
            compare(a[key],b[key],path+'.'+key)
    elif isinstance(a,list):
        assert len(a)==len(b),path
        for i,(x,y) in enumerate(zip(a,b)):compare(x,y,path+f'[{i}]')
    elif isinstance(a,(int,float)) and not isinstance(a,bool):
        assert math.isclose(a,b,rel_tol=1e-8,abs_tol=1e-10),(path,a,b)
    else:
        assert a==b,(path,a,b)


compare(reference,actual)
for path, expected in v4_expected.items():
    if path.suffix=='.csv':
        from io import StringIO
        import pandas as pd
        pd.testing.assert_frame_equal(pd.read_csv(StringIO(expected)),pd.read_csv(path),
                                      rtol=1e-8,atol=1e-10)
    else:
        compare(json.loads(expected),json.loads(path.read_text(encoding='utf-8')),path.name)
(ROOT/'work/reproduction_check.json').write_text(json.dumps({'all_saved_results_reproduced':True,
    'main_beta':actual['main']['M5']['coefficients']['dtd_l2_z']['b'],
    'main_n':actual['main']['M5']['n'],'seed':4728493},indent=2),encoding='utf-8')
print('Saved models, bootstrap intervals and robustness checks reproduced.')
