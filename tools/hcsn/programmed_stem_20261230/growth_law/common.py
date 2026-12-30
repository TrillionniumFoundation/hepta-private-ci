"""Local synthetic checks of the frozen three-stage generator."""
from pathlib import Path
import hashlib,json,os,sys,tempfile
HERE=Path(__file__).resolve().parent
PRIOR=HERE.parent/'role_growth'
sys.path.insert(0,str(PRIOR))
import grow as g
import hia_theta as ht
import numpy as np


def check_lock():
    path=HERE/'LOCK.json'
    b=path.read_bytes()
    for n,h in json.loads(b).items():assert hashlib.sha256((HERE/n).read_bytes()).hexdigest()==h
    return hashlib.sha256(b).hexdigest()


def output(fn):
    assert __debug__
    tempfile.tempdir=str(HERE)
    h=check_lock()
    data=dict(lock=h,**fn())
    assert check_lock()==h
    with Path(sys.argv[1]).open('x') as f:f.write(json.dumps(data,indent=1,sort_keys=True)+'\n')
