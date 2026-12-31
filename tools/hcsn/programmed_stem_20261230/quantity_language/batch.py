"""Single-pass evaluation. Feed raw JSON strings only. The answer file is a JSON list."""
from collections import Counter
from pathlib import Path
import sys,json
sys.path.insert(0,str(Path(__file__).resolve().parent))
from planner import Planner,Field,image,from_layers,EquationCell
from lex import sha
def freeze(v):
    return (json.dumps(v,ensure_ascii=False,sort_keys=True,separators=(',',':'))+'\n').encode()
def assess(work,requests,key,mode):
    assert key in ('05','10') and mode in ('primary','no_relations','no_scale','previous')
    matrix=image(work,key,old=mode=='previous')
    f=Field(matrix,mode)
    outputs=[];paths=Counter();states=Counter();proof=[]
    with EquationCell(work/'deps',*from_layers(matrix)) as h:
        for s in requests:
            plan=Planner(f)
            y=plan.answer(s,h)
            outputs.append(y);paths[plan.path]+=1;states[plan.status]+=1
            proof.append((plan.path,plan.status,plan.g.values,plan.g.dims,plan.g.facts))
        calls=h.stats()['calls']
    return outputs,dict(tier=key,mode=mode,image=sha(matrix.tobytes()),lexical=f.fingerprint,
                      answer=sha(freeze(outputs)),count=len(outputs),issued=sum(v is not None for v in outputs),
                      bindings=sha(freeze(proof)),calls=calls,states=dict(states),paths=dict(paths),
                      used_words=sorted(f.used))
def run(work,raw,dest):
    requests=json.loads(raw)
    if not isinstance(requests,list) or not all(type(s) is str for s in requests):raise ValueError('not raw strings')
    dest.mkdir(exist_ok=False)
    result={'source':sha(raw),'runs':{}}
    for key,mode in [('05','primary'),('10','primary'),('05','no_scale'),('05','no_relations'),('05','previous')]:
        outputs,summary=assess(work,requests,key,mode)
        name=key+'_'+mode
        (dest/(name+'.json')).write_bytes(freeze(outputs))
        result['runs'][name]=summary
        print(name,summary['issued'],file=sys.stderr,flush=True)
    a,b=map(lambda k:result['runs'][k+'_primary'],('05','10'))
    result['equal_outputs']=a['answer']==b['answer']
    result['equal_graphs']=a['bindings']==b['bindings']
    (dest/'SEALED.json').write_text(json.dumps(result,sort_keys=True,indent=1)+'\n')
    return result
if __name__=='__main__':
    if not __debug__:raise RuntimeError
    w,source,out=map(Path,sys.argv[1:])
    run(w,source.read_bytes(),out)
