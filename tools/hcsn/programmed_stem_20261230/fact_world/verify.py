"""Check path supports by expanding left and right from each write, one transaction at a time."""
from pathlib import Path
import sys
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from worlds import *
def enumerate_edits(lex,groups,seeds):
    parent,_=lex.encode(manual())
    truth=defaultdict(set)
    touched=0
    for i,g in enumerate(groups):
        edits,_=lex.encode(g)
        edges={**parent,**edits}
        left,right=defaultdict(list),defaultdict(list)
        for (a,r),ys in edges.items():
            if len(ys)!=1:continue
            y=ys[0]
            e=(a,r,y)
            left[y].append(e)
            right[a].append(e)
        todo=[]
        for (a,r),ys in edits.items():
            if len(ys)==1 and a!=ys[0]:
                todo.append((((a,r,ys[0]),),{a,ys[0]},True))
                touched+=1
        while todo:
            path,nodes,allow_left=todo.pop()
            origin=path[0][0]
            if len(path)>=2 and origin in seeds:truth[path].add(i)
            if len(path)==4:continue
            if allow_left:
                for e in left[origin]:
                    if e[0] not in nodes:todo.append(((e,)+path,nodes|{e[0]},True))
            if origin in seeds:
                for e in right[path[-1][-1]]:
                    if e[-1] not in nodes:todo.append((path+(e,),nodes|{e[-1]},False))
    return truth,touched

def verify(op,seg,src,out,tag):
    batches=[tuple(map(tuple,x)) for x in json.loads((src/(tag+'_batch.json')).read_bytes())]
    prompts=json.loads((src/(tag+'_questions.json')).read_bytes())
    edges=sorted({e for g in batches for e in g})
    lex=Dictionary([*manual(),*edges])
    seeds={a for q in prompts for _,_,a in lex.locate(words(q))}
    answers=json.loads((out/(tag+'_answers.json')).read_bytes())
    seal=json.loads((D/(tag.upper()+'_SEAL.json')).read_bytes())
    assert seal['predictions']==sha(pack(answers)+b'\n') and len(answers)==len(prompts)
    assert seal['requests']==sha(pack(batches)) and seal['questions']==sha(pack(prompts))
    z={}
    for name,groups in [('bound',batches),('mixed',mix(batches)),('atoms',[(t,) for t in edges])]:
        truth,t=enumerate_edits(lex,groups,seeds)
        n=len(groups)
        # Physically change the bit position of every noncentral transaction.
        cell=Weights(lex,groups[::-1],op,seg)
        model=Blind(lex,cell,temporal())
        observed={p:v for a in seeds for p,v in cell.trace(a).items()}
        assert observed=={k:sum(1<<(n-1-j) for j in v) for k,v in truth.items()}
        for q,s in zip(prompts,answers,strict=True):assert pack(model.respond(q))==pack(s[name])
        z[name]=dict(groups=n,starts=len(seeds),writes=t,paths=len(truth),
               support_pairs=sum(map(len,truth.values())),reversed_questions=len(prompts),
               identity=sha(pack([(t,sorted(v)) for t,v in sorted(truth.items())])))
    return z
def check(deps,src,out):
    with tempfile.TemporaryDirectory() as t:
        op=Native(deps,Path(t))
        seg=Segment(deps,Path(t))
        assert seg.identity==json.loads((D/'NATIVE.json').read_bytes())['identity']
        print(json.dumps({n:verify(op,seg,src,out,n) for n in ['dev','new']},sort_keys=True,indent=1))
if __name__=='__main__':
    if not __debug__:raise RuntimeError('checks required')
    check(*[Path(x).resolve() for x in sys.argv[1:]])
