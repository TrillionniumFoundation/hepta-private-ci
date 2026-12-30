"""Standalone parent-only text reader. No evaluation or edit files are required at inference."""
from bridge import *
import proof,front,compile_route as rust,tempfile,contextlib
def ask_batch(prompts,deps,folder,tmp):
    for name,key in read(HERE/'LOCK.json').items():
        if name!='fact_path/SEAL.json':need(sha((HERE.parent/name).read_bytes())==key)
    need(type(prompts) is list and 1<=len(prompts)<=24)
    need(all(type(q) is str and len(q.encode())<=2048 for q in prompts))
    d=lexicon()
    meta=read(FP/'NATIVE.json')
    with tempfile.TemporaryDirectory(dir=folder) as scratch:
        op=front.Native(deps,Path(scratch))
        need(op.meta['match']['obj']==meta['meta']['match']['obj'])
        parser=front.Programs(d,op,meta['temporal'])
        routes=[parser.parse(q) for q in prompts]
        need(op.calls['edge']==0)
    physical=[r.get('field',front.NULL) for reason,r,n in routes]
    physical.extend([front.NULL]*(24-len(physical)))
    exe,meta=rust.emit(tmp,proof.table(),1)
    _,receipt=rust.run(tmp,exe,[],physical)
    batch=receipt['formal'][0]
    need(batch['authority']=='DENY_ALL' and batch['steps']==98 and batch['role_replays']==98)
    out=[]
    for ((reason,r,n),(status,y,lo,hi)) in zip(routes,batch['formal']):
        if status==0:
            need(y==1+lo+28*hi and lo<28 and hi<28 and 1<=y<=775 and reason=='route')
        else:
            need(y==0 and lo==28 and hi==28)
        out.append({'parse':reason,'program':r.get('field'),'status':C.OUTCOMES[status],
                    'node':y or None,'label':d.labels.get(y)})
    return {'bank':receipt['bank'],'results':out,'authority':'DENY_ALL','actions':0}
if __name__=='__main__':
    need(len(sys.argv) in (2,3))
    deps=Path(sys.argv[1]).resolve()
    source=Path(sys.argv[2]).resolve() if len(sys.argv)>2 else None
    raw=sys.stdin.buffer.read(65537)
    need(len(raw)<=65536)
    with tempfile.TemporaryDirectory(dir=HERE) as td,contextlib.redirect_stdout(sys.stderr):
        folder=Path(td)
        tmp=rust.initialize(folder,source)
        result=ask_batch(json.loads(raw),deps,folder,tmp)
    print(json.dumps(result,ensure_ascii=False))
