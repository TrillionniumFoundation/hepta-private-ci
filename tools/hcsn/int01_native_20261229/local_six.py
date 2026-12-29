"""Evaluate the first six synthetic probes with a PRED change after step three."""
from pathlib import Path
from unittest.mock import patch
import argparse
import json
from native_job import STEPS,need,job
from long_inputs import inputs
import long_local


def scan(repo,assets,size):
    need(STEPS[size]==3,'six events only')
    with patch.object(long_local,'LENGTH',6),patch.object(long_local,'inputs',return_value=inputs()[:6]):
        rows=long_local.local(repo,assets,size,tile=32)
    need(len(rows['records'])==6 and rows['peak_bytes']<1<<30,'single-thread local CPU')
    return rows


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('repo',type=Path)
    p.add_argument('assets',type=Path)
    p.add_argument('size',choices=['0.5B','1B'])
    a=p.parse_args()
    print(job.canonical(scan(a.repo,a.assets,a.size)).decode())
