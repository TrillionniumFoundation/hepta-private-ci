"""Read grouped binary feedback only. Apply checked HIA weight patches after each block of queries."""
from pathlib import Path
import sys,json,random,tempfile
import numpy as np
from collections import Counter,defaultdict
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'fact_decision'))
from edit import Native,Store,raw,payload,infer,sha,pack,save,WORDS16
IDS=dict(dev='4b357104931cec69f1b2338f92aff81abd05093df84af4b1098bd6af9f2e4a4e',
         new='0fa176f501d3de4b41bcc3e621a22d429a11866133764cca4cabec00d49ecdc4')
def load_logs(src):
    out={}
    for name,h in IDS.items():
        b=(src/(name+'_ledger.json')).read_bytes()
        assert sha(b)==h
        out[name]=json.loads(b)
    return out
def words(table):
    assert table.shape==(16,128) and table.dtype==np.bool_
    return tuple(sum(int(x)<<i for i,x in enumerate(row)) for row in table.T)
def direct(w):
    return np.array([[(x>>i)&1 for x in w] for i in range(16)],bool)
def evaluate(ledger,table,parent):
    out=Counter(correct=0,wrong=0,quiet=0,lost=0,gained=0,new_wrong=0,avoided=0)
    for row in ledger:
        for i,j,right in row:
            emit=bool(table[i,j])
            ref=bool(parent[i,j])
            out['quiet' if not emit else 'correct' if right else 'wrong']+=1
            if emit!=ref:out[('gained' if emit else 'lost') if right else ('new_wrong' if emit else 'avoided')]+=1
    out['utility']=out['correct']-4*out['wrong']
    return dict(out)
def update(stats,ledger,active,observed_only):
    for row in ledger:
        seen=set()
        for i,j,right in row:
            if observed_only and not active[i,j]:continue
            stats[i,j][right]+=1
            seen.add((i,j))
        for addr in seen:stats[addr][2]+=1
def choose(stats,parent,method):
    # Rebuild from the frozen parent so contrary evidence reopens a provisional suppression.
    out=parent.copy()
    for (i,j),(b,g,n) in stats.items():
        if method=='value':
            if g!=4*b:out[i,j]=g>4*b
        elif method=='preserve':
            out[i,j]=bool(g)
        elif method=='confirmed':
            if n>=3 and min(g,b)==0:out[i,j]=g>0
        elif method=='live':
            if n>=3 and not g:out[i,j]=False
        elif method=='single':
            if min(g,b)==0:out[i,j]=g>0
        else:raise ValueError(method)
    return out
def train(k,seed,history,test,method,block):
    st=Store(k,seed,seed)
    parent=infer(st.snapshot(0))
    inactive=st.snapshot(1)
    original=words(parent)
    stats=defaultdict(lambda:[0,0,0])
    receipts=[]
    timeline=[]
    seen=[]
    before=Counter()
    for start in range(0,len(history),block):
        rows=history[start:start+block]
        old=st.snapshot(0)
        active=infer(old)
        before.update(evaluate(rows,active,parent))
        update(stats,rows,active,method=='live')
        goal=choose(stats,parent,method)
        prev,post=words(active),words(goal)
        diff=tuple(x^y for x,y in zip(prev,post))
        budget=sum(x.bit_count() for x in diff)
        if budget:
            ticket=st.edit(0,old,diff,budget)
            receipts.append(ticket)
            assert ticket.price==budget
        after=st.snapshot(0)
        fresh=infer(after)
        assert st.snapshot(1)==inactive and np.array_equal(goal,fresh) and k.read(after)==post
        seen.extend(rows)
        memory=evaluate(seen,fresh,parent)
        if method in ('single','confirmed'):
            assert memory['lost']==memory['new_wrong']==0
        prior=evaluate(seen,active,parent)
        timeline.append([len(seen),after.serial,budget,prior['utility'],memory['utility']])
    final=st.snapshot(0)
    finalmask=infer(final)
    how=evaluate(history,finalmask,parent)
    cross=evaluate(test,finalmask,parent)
    issued=payload(final.raw)
    for t in reversed(receipts):
        st.undo(0,st.snapshot(0),t)
        assert np.array_equal(infer(st.snapshot(0)),direct(k.read(st.snapshot(0))))
    end=st.snapshot(0)
    assert end.raw==seed and end.serial==len(receipts)*2 and st.snapshot(1)==inactive
    return dict(timeline=timeline,prequential=dict(before),recalled=how,transfer=cross,head=issued['sha256'],
        observed=sum(b+g for b,g,n in stats.values()),edits=len(receipts),flips=sum(t[2] for t in timeline),
        changed=sum((a^b).bit_count() for a,b in zip(original,words(finalmask))),restored=sha(end.raw)),issued
def run(deps,src,dst):
    logs=load_logs(src)
    pth=D.parent/'fact_decision'
    data=(pth/'WEIGHTS.json').read_bytes()
    assert sha(data)==json.loads((pth/'SEAL.json').read_bytes())['weights']
    seed=raw(json.loads(data)['heads']['either'])
    dst.mkdir(exist_ok=True)
    report={'parent':sha(seed),'streams':IDS}
    with tempfile.TemporaryDirectory() as t:
        k=Native(deps,Path(t))
        init=infer(Store(k,seed,seed).snapshot(0))
        for n,source,target in [('forward','dev','new'),('reverse','new','dev')]:
            a,b=logs[source],logs[target]
            record=dict(parent_train=evaluate(a,init,init),parent_test=evaluate(b,init,init))
            for method in ['confirmed','live','single','preserve','value']:
                record[method],w=train(k,seed,a,b,method,128)
                if n=='forward':save(dst/(method+'.json'),pack(w))
            report[n]=record
        a=logs['dev']+logs['new']
        allrows={}
        for method in ['confirmed','live','value']:
            paths={}
            for label,stream in [('forward',a),('backward',a[::-1]),('shuffle',random.Random(40909).sample(a,len(a)))]:
                paths[label],w=train(k,seed,stream,[],method,128)
                if label=='forward':save(dst/('all_'+method+'.json'),pack(w))
            if method!='live':assert len({v['head'] for v in paths.values()})==1
            allrows[method]=paths
        report['both']=allrows
    print(pack(report).decode(),end='')
if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    run(*[Path(x).resolve() for x in sys.argv[1:]])
