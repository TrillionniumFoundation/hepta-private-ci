"""Gaussian SDE observations on shared nested grids. Uses local validated coefficients."""
from pathlib import Path
import json,subprocess,tempfile

HERE=Path(__file__).resolve().parent
def simulate(paths=4096):
    d=json.loads((HERE/'drift.json').read_text())
    mid=lambda x:sum(x)*.5e-15
    params=[mid(d['scale'])]+[mid(v) for row in d['series'][:-1] for v in row]
    with tempfile.TemporaryDirectory() as tmp:
        exe=Path(tmp)/'sim'
        subprocess.run(['g++','-O3','-std=c++17','-ffp-contract=off',str(HERE/'simulate.cpp'),'-o',str(exe)],check=True)
        subprocess.run([str(exe),str(paths)],input=' '.join(map(str,params)),text=True,check=True)

if __name__=='__main__':simulate()
