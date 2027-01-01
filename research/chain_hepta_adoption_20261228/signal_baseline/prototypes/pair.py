"""Same process boundary, same input folds. Score only after selection and staging."""
import sys
from pathlib import Path
import numpy as np
import resource
d=Path(sys.argv[1])
folder=Path(sys.argv[3])
out=Path(sys.argv[4])
index=int(sys.argv[5])
sys.path.insert(0,str(folder))
import active as a
import members
from active import t,torch,metrics,required
pin='54eab866d257e4938227fb97384d35bd9e966f1d314e990bf58265c949c1f5ce'

def signal():
    torch.set_num_threads(2)
    raw=t.preload()
    inputs=[t.fold(raw,i,'test') for i in range(4)]
    start=metrics()
    heads=members.load(folder/'sports',pin)
    loaded=metrics()
    pred=[]
    for (x,*_),(_,_,head) in zip(inputs,heads,strict=True):
        z=members.signal.descriptors(x.numpy())
        scores=members.signal.scores(z,head)
        pred.append(scores.argmax(1).astype('<i8'))
    span=metrics()-start
    records=[]
    for i,((x,y,g,_,_),p)in enumerate(zip(inputs,pred)):
        correct=p==y
        records.append(dict(fold=i,inputs=t.digest(x.numpy().tobytes()),predictions=t.digest(p.tobytes()),
                n=len(y),hits=int(correct.sum()),
                by_subject=[int(correct[g==n].sum())for n in sorted(set(g))],
                by_class=[int(correct[y==k].sum())for k in range(19)]))
    return dict(arm='signal',span=span.tolist(),load=(loaded-start).tolist(),calls=0,body_rows=0,
                records=records,hits=sum(s['hits']for s in records),rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                manifest=pin)

if __name__=='__main__':
    required(t.sha(folder/'active.py')=='4c83380cf1d12aa6f7e9fdea6c35e1d23119941de6f1d5a4f7fbf871f1df6e22','baseline')
    data=a.run('gru_initial') if index in (0,3,5,6) else signal()
    data.update(driver=t.sha(folder/'pair.py'),member_code=t.sha(folder/'members.py'),trial=index)
    t.emit(out/(str(index)+'.json'),data)
    print('done',index,data['arm'],data['hits'],data['span'],flush=True)
