"""Run offline and verify a finite explicit workload, without modifying the pinned corpus."""
from pathlib import Path
from tempfile import TemporaryDirectory
import sys,json
from contract import HERE,BASE,SRC,PRIOR,sha,need
import build,check

def freeze():
    return {str(p.relative_to(HERE.parent)):sha(p.read_bytes()) for p in (
        *(HERE/k for k in ('facts.rs','role.rs','contract.py','build.py','check.py','replay.py',
                           'reader.py','PROTOCOL_ZH.md')),
        *(BASE/k for k in ('SOURCE.json','Cargo.lock','build.py')),PRIOR)}

def body(s):
    # Checkpoints may differ with latency. File allocation depends on the filesystem.
    paths={'checkpoints','last','allocated','allocated_end'}
    if isinstance(s,list) or isinstance(s,tuple):return [body(v) for v in s]
    if isinstance(s,dict):return {str(k):body(v) for k,v in s.items() if k not in paths}
    return s

def examine(obj):
    report=check.verify(obj)
    report['derived_domain']=[check.finite_domain(t) for t in check.priors()]
    report['locks']=freeze()
    return report

def main(source):
    path=HERE/'LOCK.json'
    need(json.loads(path.read_bytes())==freeze())
    with TemporaryDirectory(dir=HERE) as folder:
        tmp=Path(folder)
        build.prepare(tmp,source)
        report=examine(build.run(tmp))
    need(json.loads(path.read_bytes())==freeze())
    target=HERE/'RESULTS.json'
    if target.exists():
        prior=json.loads(target.read_bytes())
        need(body(prior)==body(report))
        print('checked independent replay',report['paths'],report['native']['numeric_sha256'])
    else:
        with target.open('x') as f:json.dump(report,f,sort_keys=True,ensure_ascii=False,separators=(',',':'))
        print('recorded independent replay',report['paths'])
if __name__=='__main__':
    need(len(sys.argv)<=2)
    main(Path(sys.argv[1]).resolve() if len(sys.argv)==2 else None)
