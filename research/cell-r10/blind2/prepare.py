from pathlib import Path
import json,sys,hashlib,tempfile
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root.parent/'transfer'))
from data import Tool,key,load,check
from native import build,make
from sklearn.ensemble import HistGradientBoostingClassifier
import numpy as np
from training import extra
def model(d):
    docs,tasks,_=load(d,'wiki','train');tool=Tool(docs)
    x=[];y=[]
    for _,q,_,pool,truth in tasks:
        if len(pool)<4:continue
        _,ids=tool.cheap(q,pool);good={tool.idx[k]for k in truth}
        x.append(extra(tool,q,ids[:1])[0])
        y.append(int(ids[0]not in good and bool(set(ids[1:4])&good)))
    print('training',len(x),sum(y),flush=True)
    return HistGradientBoostingClassifier(max_iter=60,max_leaf_nodes=7,min_samples_leaf=25,learning_rate=.08,l2_regularization=2,early_stopping=False,random_state=194).fit(x,y)

def prepare(d,out):
    check(d);m=model(d);docs,rows,stat=load(d,'wiki','test');tool=Tool(docs)
    corpus=[docs[s] for s in tool.idx]
    pick=sorted([t for t in rows if len(t[3])>=4],key=lambda t:key('blind10/'+t[0]))[96:192]
    assert len(pick)==96
    preview=[];cards=[];ledger=[];xs=[]
    for i,(_,q,group,pool,truth) in enumerate(pick,1):
        x,order=tool.cheap(q,pool);choices=sorted(order[:4],key=lambda j:key(str(i)+'-'+str(j)))
        xs.append(extra(tool,q,order[:1])[0])
        preview.append([i,q,corpus[order[0]]])
        cards.append([i,q,*[corpus[c]for c in choices]])
        target={tool.idx[k]for k in truth}
        ledger.append([i,int(group[1:]),x[0],choices.index(order[0]),*[int(k in target)for k in choices]])
    for j,pack in enumerate([preview,cards]):
        with (out/('raw'+str(j))).open('w')as f:
            for r in pack:f.write(json.dumps(r,ensure_ascii=False)+'\n')
    with (out/'key.csv').open('w')as f:
        for r in ledger:f.write(','.join(map(str,r))+'\n')
    ids=[]
    with tempfile.TemporaryDirectory()as t:
        h,g=build(Path(t));values=make(h,g,m)(np.array(xs))
        assert np.max(abs(m.decision_function(xs)-values))<1e-10
        scores=[int(round(v*1e6)) for v in values]
        (out/'ranks.csv').write_text(''.join(f'{i+1},{x}\n' for i,x in enumerate(scores)))
        for s in range(0,len(ledger),12):
            seq=range(s,s+12);cut=sorted(scores[i]for i in seq)[-4]
            chosen=[i+1 for i in seq if not g['compareedge'](scores[i],cut)]
            chosen.extend([i+1 for i in seq if scores[i]==cut][:4-len(chosen)])
            assert sorted(chosen)==sorted(i+1 for i in sorted(seq,key=lambda i:-scores[i])[:4])
            ids+=sorted(chosen)
    (out/'hia.ids').write_text(' '.join(map(str,ids))+'\n')
if __name__=='__main__':prepare(Path(sys.argv[1]),Path(sys.argv[2]))
