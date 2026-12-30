from pathlib import Path
import sys,json
sys.path.insert(0,str(Path(__file__).resolve().parent))
from film_span_collect import *

def summarize(data,truth):
    ids=data['ids'];n=data['lengths'];s=data['raw'];a=data['rawa'];b=data['rawb']
    same=ids==truth[:,None]
    all_lengths=data['gallery_lengths'][truth]
    def per(mask,value):
        return dict(n=int(mask.sum()),old=int((mask&(np.arange(598)<288)).sum()),
             in160=int((mask&same[:,:160].any(axis=1)).sum()),in480=int((mask&same[:,:480].any(axis=1)).sum()),
             in640=int((mask&same.any(axis=1)).sum()),first16=int((mask&value[:,1]).sum()),
             first1=int((mask&value[:,0]).sum()))
    def rank(score,k):
        s=score[:,:k]
        order=np.argsort(s,axis=1,kind='stable')
        ok=np.take_along_axis(same,order,axis=1)
        return np.column_stack((ok[:,0],ok[:,:16].any(axis=1),ok[:,:160].any(axis=1)))
    base=rank(s+2/np.sqrt(n),160)
    partitions={}
    old=np.arange(len(truth))<288
    for tag,mask in [('all',old|~old),('base',old),('extension',~old),
                  ('novel',~np.isin(truth,truth[:288]))]:
        out={'all':per(mask,base)}
        for lo,hi in ((0,16),(16,24),(24,32),(32,48),(48,9999)):
            out[str(hi)]=per(mask&(all_lengths>lo)&(all_lengths<=hi),base)
        partitions[tag]=out
    summary={}
    for scale in (0,.25,.5,.75,1.,1.25,1.5,2.,2.5):
        pred=rank(s+scale/np.sqrt(n),160)
        pred2=rank(s+scale/np.sqrt(n),640)
        summary[str(scale)]=[v.sum(0).tolist() for v in (pred,pred[:288],pred[288:],pred2)]
    return dict(entities=len(set(truth)),already_seen=int(np.isin(truth[288:],truth[:288]).sum()),
         old_subjects=len(set(truth[:288])),later_subjects=len(set(truth[288:])),groups=partitions,
         scales=summary)

if __name__=='__main__':
    training,voice,cache=map(Path,sys.argv[1:])
    truth,_=topics(training,voice)
    with np.load(cache,allow_pickle=False) as z:
        print(json.dumps(summarize(z,truth),sort_keys=True,indent=1))
