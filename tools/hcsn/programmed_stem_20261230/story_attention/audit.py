"""Offline bundle verification and deterministic recomputation. Timing records checked, never overwritten."""
import hashlib,json,math,sys,subprocess
from pathlib import Path
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))

def need(x):
    if not x:raise ValueError('evidence mismatch')
def verify():
    names=set()
    for entry in (D/'SHA256SUMS').read_text().splitlines():
        expected,name=entry.split('  ')
        need(Path(name).name==name and name not in names)
        need(hashlib.sha256((D/name).read_bytes()).hexdigest()==expected)
        names.add(name)
    need(names=={p.name for p in D.iterdir() if p.suffix in ('.md','.json','.py','.base64')})
    need(hashlib.sha256((D/'PLAN_ZH.md').read_bytes()).hexdigest()=='2b1ea0050558c02176dca3bd510a95379eb776a61d491cac51a949538ab4ca6e')
    need(hashlib.sha256((D/'PINS.json').read_bytes()).hexdigest()=='7021aa9744d736f7db66c33f858202be3ab0604a169e4ee0463ba550083f405d')
    return len(names)

def check_timing():
    for filename in ('TIMING.json','ALGEBRA.json'):
        data=json.loads((D/filename).read_bytes())
        for k,n in [('single',1),('batch',1408)]:
            s=data[k]
            need(s['records']==n and s['streams']==1408 and s['rounds']==9)
            for row in s['times'].values():
                for v in row.values():
                    us=sorted(v['us_per_pair'])
                    need(len(us)==9 and all(math.isfinite(x) and x>0 for x in us))
                    need((us[0],us[4],us[-1])==(v['min'],v['median'],v['max']))
def main():
    need(__debug__ and len(sys.argv) in (1,3))
    args=sys.argv[1:]
    count=verify()
    check_timing()
    scripts={'qualify.py':'RESULTS.json','collapse.py':'COLLISION.json',
             'order.py':'ORDER.json','crossing.py':'CROSSING.json'}
    if args:scripts['replay.py']='TASK.json'
    for file,report in scripts.items():
        out=subprocess.check_output([sys.executable,'-IB',str(D/file),*(args if file=='replay.py' else [])])
        need(json.loads(out)==json.loads((D/report).read_bytes()))
    from model import compile_plane,load
    from controls import tier
    need(compile_plane(tier.oracle()).payload()==load().payload())
    print(json.dumps(dict(files=count,recomputed=sorted(scripts.values()),timings='checked only',
                          sealed_comparison=bool(args)),sort_keys=True))
if __name__=='__main__':main()
