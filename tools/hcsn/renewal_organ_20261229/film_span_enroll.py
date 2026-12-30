"""Re-evaluate the short-entity acoustic front end only on the 598 training rows."""
from pathlib import Path
import sys,time,json
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
sys.path.insert(1,str(HERE/'results/filmspan'))
from film_enroll import views,arrays,roles,raw,MODES,N,BASE
from film_seek import frames,prepare,Search
from film_gallery import gallery
from film_predict import file,check
from theta20_native import Native
from film_span_direct import forward
PARENT='8c33f82dce5a018bdc6da6cb9ba698f655afed4fde397cc20014a45199aacf59'
def proposals(engine,clips,bank):
    rows=[]
    for i in range(0,len(clips),256):
        rows.append(forward(engine,clips[i:i+256],bank,frames))
    return {k:np.concatenate([v[k]for v in rows])for k in rows[0]}
def acquire(folder,proj,dictionary,archive,theta,old,dest):
    start=time.monotonic()
    names,labels,forms,truth,allowed,tag=roles(folder,proj,dictionary)
    check(file(old)==PARENT,'train')
    with np.load(old,allow_pickle=False)as z:
        loc={m:z['loc_'+m] for m in MODES}
        prior=z['ids']
    inputs=views(Native(theta),raw(folder))
    names0,voice=gallery((archive,dictionary))
    check(names0==names,'IDs')
    bank=[prepare(v)for v in voice]
    new=proposals(Search(4),inputs['raw'],bank)
    hit=(new['ids']==truth[:,None]).any(axis=1)
    old_hit=(prior==truth[:,None]).any(axis=1)
    check(new['ids'].shape==(N,16) and hit.sum()==519,'independent span check')
    costs=arrays(inputs,inputs,new,loc)
    with dest.open('xb')as f:np.savez(f,**new,**costs)
    def flow(k):
        a,b=old_hit[k],hit[k]
        return [len(a),int(a.sum()),int(b.sum()),int((~a&b).sum()),int((a&~b).sum())]
    return dict(source=file(Path(__file__)),cache=file(dest),previous=PARENT,n=N,
          changed=[flow(slice(0,BASE)),flow(slice(BASE,None)),flow(slice(None))],
          first=int((new['ids'][:,0]==truth).sum()),seconds=time.monotonic()-start)
if __name__=='__main__':print(json.dumps(acquire(*map(Path,sys.argv[1:])),indent=1,sort_keys=True))
