"""Rebuild the integer DP in an isolated directory and compare deterministic results."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

here=Path(__file__).resolve().parent
prior=here.parent/'cell_optional_stop_editor_20261209'
with tempfile.TemporaryDirectory() as dirname:
    work=Path(dirname)
    for name in ('frontier.py','masses.cpp','PLAN.json'):
        shutil.copyfile(here/name,work/name)
    for name in ('stop-development.json.gz','stop-confirmation.json.gz'):
        shutil.copyfile(prior/'originals'/name,work/name)
    shutil.copyfile(prior/'INDEPENDENT_RESULT.json',work/'origin_review.json')
    subprocess.run(['g++','-O2','-fPIC','-shared','-std=c++17','-Wall','-Wextra','-Werror','masses.cpp','-o','masses.so'],cwd=work,check=True)
    subprocess.run([sys.executable,'frontier.py'],cwd=work,check=True)
    old,new=(json.loads((p/'RESULT.json').read_bytes()) for p in (here,work))
    for doc in (old,new):
        for name in ('wall_s','cpu_s'):del doc['validation'][name]
    assert old==new
    print('All archived deterministic fields reproduced.')
