"""Offline text-to-role entry point, one fixed bank per batch. No labels or evaluation questions."""
from bridge import *
import proof,front,compile_route as rust,tempfile,contextlib

def ask(prompts,view,corpus,deps,tmp):
    locked()
    need(view in ('prior','edited','external'))
    need(type(prompts) is list and 1<=len(prompts)<=24)
    need(all(type(s) is str and len(s.encode())<=2048 for s in prompts))
    lex,p,u=cut(corpus)
    t,g={'prior':(p,1),'edited':({**p,**u},3),'external':(u,6)}[view]
    with tempfile.TemporaryDirectory(dir=tmp) as scratch:
        meta=read(FP/'NATIVE.json')
        op=front.Native(deps,Path(scratch))
        need(op.meta['match']['obj']==meta['meta']['match']['obj'])
        parser=front.Programs(lex,op,meta['temporal'])
        routes=[parser.parse(q) for q in prompts]
        need(op.calls['edge']==0)
    batch=[v.get('field',NULL) for reason,v,n in routes]+[NULL]*(24-len(prompts))
    ordered=sorted(set(batch))
    exe,meta=rust.emit(tmp,t,g)
    data,receipt=rust.run(tmp,exe,ordered,batch)
    verified=proof.verify(t,ordered,batch,(data,receipt,meta))
    need(verified['authority']=='DENY_ALL')
    results=[]
    for (reason,route,n),(status,y,lo,mid,hi) in zip(routes,receipt['formal'][0]['formal']):
        if y:
            need(reason=='route' and status==0 and y==lo+16*mid+256*hi+1 and max(lo,mid,hi)<16)
        else:need(status!=0 and lo==mid==hi==16)
        results.append(dict(parse=reason,program=route.get('field'),status=C.OUTCOMES[status],
                            node=y or None,label=lex.labels.get(y)))
    return dict(view=view,authority='DENY_ALL',actions=0,weight_bank=verified['bank'],results=results)
if __name__=='__main__':
    need(len(sys.argv) in (4,5))
    raw=sys.stdin.buffer.read(65537)
    need(len(raw)<=65536)
    paths=[Path(p).resolve() for p in sys.argv[2:]]
    with tempfile.TemporaryDirectory(dir=HERE) as td,contextlib.redirect_stdout(sys.stderr):
        tmp=Path(td)
        rust.prepare(tmp,paths[2] if len(paths)>2 else None)
        result=ask(json.loads(raw),sys.argv[1],paths[0],paths[1],tmp)
    print(json.dumps(result,ensure_ascii=False))
