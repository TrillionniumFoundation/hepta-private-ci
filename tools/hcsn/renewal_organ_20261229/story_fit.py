"""Guarded block-coordinate writing from a fixed English development set. No study labels."""
from pathlib import Path
from collections import Counter
import sys,json,time
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from story_organ import *
def evaluate(path,dst):
    b=path.read_bytes()
    require(digest(b)=='f606db42bdcc3673acb6b81e57b53472485075956433f8633bfcfe2dd00ac511')
    started=time.monotonic()
    data=list(map(json.loads,b.splitlines()))
    require(len(data)==20000)
    proposals=set_up(ROOT/'story_field.json',ROOT/'lexical_head.json',ROOT/'eventfield.b64')
    current=proposals['seed'].w
    old=None
    results={}
    trace=[]
    for tag in ['seed','visit','order','early','host','reverse','reset','current','static','single','ungrouped']:
        arm=proposals[tag]
        stats=Counter()
        pred=[]
        for z in data:
            y=arm.infer(z['story'],z['question'],tag in ('seed','visit','order','early'))
            if y==z['answer']:stats[z['task']]+=1
            pred.append(y)
        if old is None:old=pred
        losses=sum(p==z['answer'] and p!=q for p,q,z in zip(old,pred,data))
        added=sum(q==z['answer'] and p!=q for p,q,z in zip(old,pred,data))
        w=arm.w
        if tag in ('visit','order','early'):
            edits=[(i,j,new)for i,r in enumerate(w['weights'])for j,new in enumerate(r)if current['weights'][i][j]!=new]
            delta=sum((v-current['weights'][i][j])**2 for i,j,v in edits)
            price=1
            accept=losses==0 and added-losses>price*delta
            item=dict(candidate=tag,parent=seal(current),change=edits,delta2=delta,corrected=added,lost=losses,accept=accept)
            if accept:
                # Actual edit of a fresh child, one coordinate at a time.
                fresh=deepcopy(current)
                for i,j,v in edits:fresh['weights'][i][j]=v
                require(encode(fresh)==encode(w))
                rollback=deepcopy(fresh)
                for i,j,_ in edits:rollback['weights'][i][j]=current['weights'][i][j]
                require(encode(rollback)==encode(current))
                old=pred
                current=fresh
            item['after']=seal(current)
            trace.append(item)
        results[tag]=dict(n=len(pred),correct=sum(stats.values()),empty=pred.count(''),
                    tasks=[stats[k] for k in range(1,21)],weight=seal(w),predictions=digest(encode(pred)))
    require(results['order']['predictions']==results['host']['predictions'])
    require(seal(current)==seal(proposals['main'].w))
    with dst.open('xb')as f:f.write(encode(current))
    return dict(source=digest(Path(__file__).read_bytes()),input=digest(b),table=seal(current),
       stats=results,history=trace,elapsed=time.monotonic()-started,events=arm.eng.rows,calls=arm.eng.calls,gpu=False)
if __name__=='__main__':print(json.dumps(evaluate(*map(Path,sys.argv[1:])),sort_keys=True,indent=1))
