"""Recompute all deterministic bounds. Optional --simulate replays Gaussian observations."""
from pathlib import Path
import argparse
import csv
import subprocess
import tempfile
import sys

HERE=Path(__file__).resolve().parent


def checked(cmd,expected):
    actual=subprocess.check_output(cmd,cwd=HERE)
    if actual!=(HERE/expected).read_bytes():
        raise ValueError(f'Changed {expected}')
    print(expected,'matched',flush=True)


def check(simulate=False):
    if not __debug__:
        raise RuntimeError('Run without -O to preserve rational verification assertions.')
    with tempfile.TemporaryDirectory() as tmp:
        exe=Path(tmp)/'drift'
        subprocess.run(['g++','-std=c++17','-O3',str(HERE/'drift.cpp'),'-lgmpxx','-lgmp','-o',str(exe)],check=True)
        checked([str(exe)],'drift.json')
    checked([sys.executable,'-B','bounds.py'],'bounds.json')
    with (HERE/'mc.csv').open() as f:
        table=list(csv.DictReader(f))
    assert len(table)==52
    for j in range(0,len(table),4):
        block=table[j:j+4]
        exact_grid=int(block[0]['endpoint_exits'])
        assert [float(row['step']) for row in block]==[.025,.05,.1,.2]
        for row in block:
            assert row['sigma']==block[0]['sigma'] and row['cell']==block[0]['cell']
            assert int(row['paths'])==4096
            assert int(row['endpoint_exits'])==exact_grid+int(row['coarse_only_vs_finest'])-int(row['fine_only_vs_finest'])
    print('paired-grid counts consistent',flush=True)
    if simulate:
        checked([sys.executable,'-B','simulate.py'],'mc.csv')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--simulate',action='store_true')
    check(parser.parse_args().simulate)
