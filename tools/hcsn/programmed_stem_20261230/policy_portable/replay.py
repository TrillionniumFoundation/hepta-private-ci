"""A second runtime check: keep native bytes and decisions exact, expose floating diagnostics."""
import sys,json,contextlib,tempfile,io,hashlib,platform
from pathlib import Path
BASE=Path(__file__).resolve().parent.parent
PREV=BASE/'policy_head_v9'
sys.path.insert(0,str(PREV))
from head_trials import execute,packed
from runtime import Native,OLD
from sessions import experiment
import numpy as np
def sha(b):return hashlib.sha256(b).hexdigest()
def visit(key,a,b,drift):
    assert type(a)==type(b),key
    if isinstance(a,dict):
        assert a.keys()==b.keys(),key
        for k in a:visit(key+'/'+k,a[k],b[k],drift)
    elif isinstance(a,list):
        assert len(a)==len(b)
        for i,(x,y) in enumerate(zip(a,b)):visit(key+'/'+str(i),x,y,drift)
    elif a!=b:
        assert isinstance(a,float) and np.isfinite(a) and np.isfinite(b),key
        if key in {'/inverse_bound/margin/'+s for s in ['max_gate_row_error','gate_inverse_error',
                    'rounding','uniform_score_error','worst_margin','source_error']}:
            assert 0<=a<2 and 0<=b<2
        elif key=='/exhaustive/lowest_abs' or (key.startswith('/replay/events/') and key.endswith('/min_abs')):
            assert min(a,b)>.94
        else:raise AssertionError(key)
        drift.append(dict(path=key,baseline=a,observed=b,absolute=abs(a-b)))
def run(deps):
    for root in (PREV,OLD,OLD.parent/'policy_guard',OLD.parent/'policy_teacher'):
        for k,v in json.loads((root/'MANIFEST.json').read_bytes()).items():
            assert sha((root/k).read_bytes())==v
    with contextlib.redirect_stdout(io.StringIO()):
        other=execute(deps)
        with tempfile.TemporaryDirectory(dir=PREV) as t:other['SESSIONS.json']=experiment(Native(deps,t))
    identical={}
    changed=[]
    for f,r in other.items():
        b=(PREV/f).read_bytes()
        identical[f]=b==packed(r)
        if f!='RECORD.json':assert identical[f],f
        else:visit('',json.loads(b),json.loads(packed(r)),changed)
    a=other['RECORD.json']
    bound=a['inverse_bound']['margin']
    assert bound['worst_margin']>.94 and bound['uniform_score_error']<.06
    assert a['exhaustive']['lowest_abs']>=bound['worst_margin']
    assert all(item['min_abs']>.94 for item in a['replay']['events'].values())
    return dict(platform=platform.machine(),python=platform.python_version(),numpy=np.__version__,
            exact=identical,all_differences=changed,heads=sha(packed(other['HEADS.json'])),
            rebuild=sha(packed(a)),reference=sha((PREV/'RECORD.json').read_bytes()),
            bound=bound['worst_margin'],exhaustive=a['exhaustive'])
if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    print(json.dumps(run(Path(sys.argv[1]).resolve()),sort_keys=True,indent=1))
