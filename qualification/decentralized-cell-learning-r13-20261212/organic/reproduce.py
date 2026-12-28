"""Rebuild projections and all outcomes in a disposable directory. No network calls."""
from pathlib import Path
from tempfile import TemporaryDirectory
import shutil, os, subprocess, sys
source = Path(__file__).resolve().parent
if not __debug__:
    raise RuntimeError('enable assertions')

def run(tmp, *args):
    subprocess.run([sys.executable, '-B', *args], cwd=tmp, check=True)
with TemporaryDirectory() as td:
    tmp = Path(td)
    for name in [*source.glob('*.py'), *source.glob('acct?.npz'), *source.glob('*.json.gz'), source / 'features.json', source / 'projection.json', source / 'reference.npz']:
        shutil.copyfile(name, tmp / name.name)
    for q in ('train', 'projected', 'ceiling', 'closure'):
        run(tmp, q + '.py')
    for q in ('dynamic', 'corrected', 'cross', 'terminal'):
        run(tmp, q + '.py', '0', '1')
        run(tmp, q + '.py')
    for q in ('gate', 'summary', 'check'):
        run(tmp, q + '.py')
    import json
    a = json.loads((source / 'summary.json').read_text())
    b = json.loads((tmp / 'summary.json').read_text())
    if a != b:
        print('Discrepant model summaries:', [key for key, x in a['summary'].items() if b['summary'][key] != x])
        raise RuntimeError('Expected original archived summaries in this environment')
    print('All archived summaries reproduced')
