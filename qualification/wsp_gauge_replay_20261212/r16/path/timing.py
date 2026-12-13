"""Post-lock, B-only timing of the three matched estimators. No forecast writes."""
from stage import *
def timing(file):
    check();q=locked();assert q['source']==sha(file)
    x=load('B');y=released(x,file)
    stored=np.load(O/'weights.npz',allow_pickle=False)
    schedules=['direct_full','adam_head','bp_104729'];log=[]
    for rnd in range(7):
        for j in range(3):
            arm=schedules[(j+rnd)%3];start=time.perf_counter()
            m=fitting(x,y,**CONFIG[arm]);elapsed=time.perf_counter()-start
            p={};dump(m,arm,p)
            assert all(np.array_equal(v,stored[n])for n,v in p.items())
            log.append(dict(round=rnd,arm=arm,fit_seconds=elapsed,stored_arrays=len(p)))
    save('timing.csv',log)
    doc={}
    for n in schedules:
        v=[a['fit_seconds']for a in log if a['round']>0 and a['arm']==n]
        doc[n]=dict(median=float(np.median(v)),minimum=min(v),maximum=max(v),n=len(v))
    z=np.load(O/'predictions.npz',allow_pickle=False)
    diff={}
    for k in 'BCF':
        arrays=[n for n in z if n.startswith(k+'__direct_full__')]
        err=max(abs(z[n]-z[n.replace('direct_full','adam_head')]).max()for n in arrays)
        diff[k]=dict(max_entry=err,table=int((z[k+'__direct_full__table']!=z[k+'__adam_head__table']).sum()),
                     actions=int((z[k+'__direct_full__actions']!=z[k+'__adam_head__actions']).sum()))
    js('timing.json',dict(inputs=sha(file),predictions=sha(O/'predictions.npz'),fit_seconds=doc,direct_vs_head=diff))
    print(doc,diff)
if __name__=='__main__':
    p=ArgumentParser();p.add_argument('B',type=Path)
    timing(p.parse_args().B)
