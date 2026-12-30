"""Edit the four-prototype child by querying only its own authored dictionary."""
from pathlib import Path
import sys,json,hashlib
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from knowledge_distill.compress import compress,MODES,need,sha
from hia_feedback.native import Native


def digest(x):
    return sha(x.astype('<i8').tobytes())


def scores(x,w,y):
    z=x@w.T
    return np.stack([z[:,y==j].max(1) for j in range(10)],1)


def leaders(s):
    return np.where((s==s.max(1,keepdims=True)).sum(1)==1,s.argmax(1),-1)


def table(full,ids,extra):
    x,y=full
    base=np.array(ids['gain']).T.ravel().tolist()
    selected=np.array(base+list(extra))
    need(len(set(selected))==len(selected) and selected.min()>=0 and selected.max()<len(x))
    return x[selected],y[selected]


def update(full,ids,protect,op):
    x,y=full
    ref=leaders(scores(x,x,y))
    active=ref>=0
    allowed=active&(ref==y)
    parent=table(full,ids,[])
    current=scores(x,*parent)
    before=int(np.sum((leaders(current)==ref)&active))
    gram=x@x.T
    trace=[]
    added=[]
    stop='budget'
    while len(added)<24:
        pred=leaders(current)
        kept=active&(pred==ref)
        pool=np.flatnonzero(allowed&~kept)
        if len(pool)==0:
            stop='no_eligible_case'
            break
        top=current.max(1)[:,None]
        matches=ref[:,None]==y[pool][None,:]
        candidate=gram[:,pool]
        gain=(matches&(candidate>top)&~kept[:,None]).sum(0)
        loss=(~matches&(candidate>=top)&kept[:,None]).sum(0)
        net=[op.gate(int(g),int(l)) if (not protect or l==0) else 0
             for g,l in zip(gain,loss,strict=True)]
        if not max(net):
            stop='no_positive_safe_move' if protect else 'no_positive_move'
            break
        pos=int(np.argmax(net))
        chosen=int(pool[pos])
        added.append(chosen)
        label=int(y[chosen])
        current[:,label]=np.maximum(current[:,label],gram[:,chosen])
        key,labels=table(full,ids,added)
        need(np.array_equal(current,scores(x,key,labels)))
        now=active&(leaders(current)==ref)
        g=int(np.sum(~kept&now))
        l=int(np.sum(kept&~now))
        need(g==gain[pos] and l==loss[pos] and g-l>0 and (not protect or not l))
        trace.append(dict(candidates=len(pool),positive=sum(z>0 for z in net),
                          row=chosen,owner=label,gain=g,loss=l,after=int(now.sum()),
                          keys=digest(key),classes=digest(labels),scores=digest(current)))
    # Re-open every stored prefix in reverse and compare the complete scored state.
    for i in range(len(added),-1,-1):
        got,c=table(full,ids,added[:i])
        got_scores=scores(x,got,c)
        if i:
            step=trace[i-1]
            need((digest(got),digest(c),digest(got_scores))==
                (step['keys'],step['classes'],step['scores']))
        else:
            need(np.array_equal(got,parent[0]) and np.array_equal(c,parent[1]))
            need(np.array_equal(got_scores,scores(x,*parent)))
    return dict(first=before,last=int(np.sum((leaders(current)==ref)&active)),
                n=len(x),eligible=int(allowed.sum()),active=int(active.sum()),
                self_disagree=int(np.sum(active&~allowed)),stop=stop,edits=trace,add=added,
                prefixes_checked=len(added)+1,rolled_back=True,parent_keys=digest(parent[0]))


def run(root):
    full,ids,_,_=compress(root)
    op=Native()
    report={}
    for name,protect in (('guarded',True),('net',False)):
        report[name]={m:update(full[m],ids[m],protect,op) for m in MODES}
    return dict(result=report,gate_calls=op.calls['gate'],source=sha(Path(__file__).read_bytes()),
                external_actions=0,authority='DENY_ALL')


if __name__=='__main__':
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,indent=1))
