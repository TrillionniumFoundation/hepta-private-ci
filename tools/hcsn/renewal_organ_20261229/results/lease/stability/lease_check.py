"""Rebuild and run the independent check into stdout only."""
import sys,json,tempfile,platform
from pathlib import Path
import scipy
sys.path.insert(0,str(Path(__file__).resolve().parent))
from lease_setup import load,HERE,sha
from lease_transactions import lifecycle,elapsed_fixtures
from lease_theta import drive
from lease_contraction import pairscan

def main(source,compiler):
    scripts=['lease_setup','lease_elapsed','lease_transactions','lease_theta','lease_contraction','lease_check']
    result=dict(protocol='hepta-lease-triangular-certificate-v1',
        release='6d341283fb8c4eda5b147f77b4c8fb09c7e305ef',
        environment=dict(machine=platform.machine(),python=platform.python_version(),scipy=scipy.__version__),
        scripts={p+'.py':sha((HERE/(p+'.py')).read_bytes()) for p in scripts})
    with tempfile.TemporaryDirectory(dir=HERE) as tmp:
        m,native,identity=load(source,compiler,tmp)
        result['model']=identity
        calls={}
        for key,fn,tails in [('elapsed',elapsed_fixtures,[tmp]),('owner',lifecycle,[tmp]),
                             ('propagation',pairscan,[]),('lowpass',drive,[])]:
            base=native.calls
            result[key]=fn(m,native,*tails)
            calls[key]=native.calls-base
        calls['total']=native.calls
        result['hia_scalar_functions']=calls
    return result

if __name__=='__main__':
    if len(sys.argv)!=3:raise SystemExit('python3 -IB lease_check.py SOURCE_TREE HEPTA_ROOT')
    print(json.dumps(main(*sys.argv[1:]),sort_keys=True,indent=2,allow_nan=False))
