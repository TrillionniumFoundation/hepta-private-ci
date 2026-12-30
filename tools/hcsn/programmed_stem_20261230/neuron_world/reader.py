"""Read 1..24 custom English strings using the fixed global development registry."""
from registry import *
from build_world import emit,run
import contextlib
from graph import Dictionary,manual
def ask(prompts,folder,deps,tmp):
    locked()
    need(type(prompts) is list and 1<=len(prompts)<=24 and all(type(q) is str and len(q.encode())<=2048 for q in prompts))
    groups=[tuple(map(tuple,grp)) for grp in read(folder/'dev_batch.json')]
    need(sig(groups)==read(FW/'DEV_SEAL.json')['requests'])
    edges=sorted({v for g in groups for v in g})
    base=list(manual())
    d=Dictionary(base+edges)
    p,b=d.encode(base)
    u,c=d.encode(edges)
    need(not b and not c and len(u)==2764 and len(d.ids)==3775 and all(len(v)==1 for v in u.values()))
    with tempfile.TemporaryDirectory(dir=tmp) as td:
        op=front.Native(deps,Path(td))
        parser=front.Programs(d,op,read(FP/'NATIVE.json')['temporal'])
        paths=[parser.parse(q) for q in prompts]
        need(op.calls['edge']==0)
    physical=[v.get('field',NULL) for _,v,_ in paths]+[NULL]*(24-len(paths))
    ordered=sorted(set(physical))
    exe,meta=emit(tmp,p,u,views(d,u,groups))
    raw,receipt=run(tmp,exe,ordered,physical)
    from checks import verify
    verify(ordered,physical,raw,receipt,meta,d,p,u,groups,deps,tmp)
    status=('answer','invalid','no_path','no_evidence','conflict','empty')
    out=[]
    for i,(why,_,_) in enumerate(paths):
        item={'parse':why}
        for key,stage in [('merged',1),('complete',3),('invalidated',4),('restored',5),('filter',8),('chain',9)]:
            s,y=receipt['stages'][stage-1]['formal'][0]['formal'][i][:2]
            item[key]={'reason':status[s],'node':y or None,'name':d.labels.get(y)}
        out.append(item)
    return dict(authority='DENY_ALL',actions=0,results=out)
if __name__=='__main__':
    need(len(sys.argv) in (3,4))
    a=[Path(v).resolve() for v in sys.argv[1:]]
    data=sys.stdin.buffer.read(65537)
    need(len(data)<=65536)
    with tempfile.TemporaryDirectory(dir=HERE) as td,contextlib.redirect_stdout(sys.stderr):
        path=Path(td)
        prepare(path,a[2] if len(a)==3 else None)
        result=ask(json.loads(data),a[0],a[1],path)
    print(json.dumps(result,ensure_ascii=False))
