"""Offline replay. Timings are validated structurally, never used as thresholds."""
from pathlib import Path
import hashlib,json,sys,subprocess,statistics,math
D=Path(__file__).resolve().parent
def require(b):
    if not b:raise ValueError('evidence mismatch')
def verify():
    manifest=(D/'SHA256SUMS').read_text().splitlines()
    names=set()
    for entry in manifest:
        h,name=entry.split('  ')
        require(Path(name).name==name and name not in names)
        require(hashlib.sha256((D/name).read_bytes()).hexdigest()==h)
        names.add(name)
    require(names=={p.name for p in D.iterdir() if p.suffix in ('.py','.json','.md')})
    require(hashlib.sha256((D/'PLAN_ZH.md').read_bytes()).hexdigest()=='edc94e884384335186b47807d70fca5b741d491f73b6a8768baf97d861f1e557')
    return len(names)
def main():
    require(__debug__)
    n=verify()
    cases={'proof':'PROOF','experiment':'RESULTS','latest':'LATEST','pulse':'PULSE','controls_extra':'FAULTS'}
    for script,result in cases.items():
        x=subprocess.check_output([sys.executable,'-IB',str(D/(script+'.py'))])
        require(json.loads(x)==json.loads((D/(result+'.json')).read_bytes()))
    t=json.loads((D/'TIMING.json').read_bytes())
    require(t['threads']==1 and t['single_checks']['pass'])
    for name in ('single','batch'):
        for record in t[name]['records'].values():
            for key in ('hold','read'):
                v=record[key]
                times=v['wall_us']
                require(len(times)==9 and all(math.isfinite(x) and x>0 for x in times))
                require([min(times),statistics.median(times),max(times)]==[v[x] for x in ('min','median','max')])
    print(json.dumps(dict(files=n,recomputed=sorted(cases.values()),timings='checked only'),sort_keys=True))
if __name__=='__main__':main()
