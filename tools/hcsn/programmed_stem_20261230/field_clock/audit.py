"""Rebuild each delivered evidence object in memory, validating the pinned plan and package."""
from pathlib import Path
from hashlib import sha256
import json
import sys
import math
from kernel import need

D=Path(__file__).resolve().parent
def digest(name):
    return sha256((D/name).read_bytes()).hexdigest()
def integrity():
    for name,h in [('PLAN_ZH.md','cdb6a793201f947d9c6b7f37c356098dda839528daf0b88280bcb0659c51290b'),
                   ('SOURCES.json','5650a5bc38741e2e601a23cd08484bd0d1e464afe4d32e9b950e718ff0401ab0')]:
        need(digest(name)==h)
    manifest=(D/'SHA256SUMS').read_text().splitlines()
    seen=set()
    for line in manifest:
        h,name=line.split('  ')
        need(Path(name).name==name and name not in seen and digest(name)==h)
        seen.add(name)
    need(seen=={x.name for x in D.iterdir() if x.suffix in ('.py','.md','.json')})
    return len(seen)

def near(x,y,key=''):
    if isinstance(x,list):
        return isinstance(y,list) and len(x)==len(y) and all(near(a,b,key) for a,b in zip(x,y))
    if isinstance(x,dict):
        return isinstance(y,dict) and x.keys()==y.keys() and all(near(v,y[k],k) for k,v in x.items())
    if key in ('scipy_tv','frechet_discrepancy','f64_difference','max_f64_discrepancy'):
        return max(abs(x),abs(y))<=1e-12 and math.isfinite(x) and math.isfinite(y)
    return type(x)==type(y) and x==y

def replay(stem):
    n=integrity()
    import experiment, qualify, independent, boundaries, migration
    main=experiment.experiment()
    generated={'RESULTS':main,
               'NUMERIC':qualify.tests(stem),
               'INDEPENDENT':independent.verify(),
               'BOUNDARIES':dict(root_fee_witnesses=boundaries.posthoc(),
                                 refused=boundaries.reject(),zero_rate=boundaries.derivative()),
               'MIGRATION':dict(stress=migration.check(),hidden_status=migration.masks())}
    for key,obj in generated.items():
        source=json.loads((D/(key+'.json')).read_bytes())
        need(near(source,json.loads(json.dumps(obj))))
    need(main['decisions']=={'gain':16,'loss':14} and len(main['flips']['no_rollback'])==3)
    need(len(main['flips']['split_channels'])==6 and all(not d['unclear'] for d in main['grid']))
    return dict(files=n,objects=sorted(generated),gate=main['decisions'],
                policies=generated['INDEPENDENT']['checked'],checks=generated['NUMERIC']['comparisons'],
                stress_flips=[len(v['sign_flips']) for v in generated['MIGRATION']['stress']])
if __name__=='__main__':
    need(len(sys.argv)<=2)
    print(json.dumps(replay(Path(sys.argv[1]) if len(sys.argv)==2 else D.parent/'stem.py'),sort_keys=True))
