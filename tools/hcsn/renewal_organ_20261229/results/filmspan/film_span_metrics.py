"""Disjoint decomposition of the sealed training projection and exact cost control."""
from pathlib import Path
import sys,json
sys.path.insert(0,str(Path(__file__).resolve().parent))
from film_span_budget import *


def membership(ids,truth):
    return np.stack([ids[:,0]==truth,(ids[:,:16]==truth[:,None]).any(axis=1),
                     (ids==truth[:,None]).any(axis=1)],axis=1)


def report(training,voice,cache):
    truth,_=topics(training,voice)
    with np.load(cache,allow_pickle=False) as z:data={k:z[k] for k in z.files}
    columns=coarse(data)['short']
    old=order(measure(data,160,False)['original'])
    selected=choose(data,columns,'guard_half')
    ids=data['ids']
    full=[]
    for row,cut in zip(columns,selected):
        full.append(np.r_[cut,row[~np.isin(row,cut)]])
    full=np.stack(full)
    base=membership(np.take_along_axis(ids,old,axis=1),truth)
    current=membership(np.take_along_axis(ids,full,axis=1),truth)
    require(base.sum(axis=0).tolist()==[328,451,527] and
            current.sum(axis=0).tolist()==[366,519,547],'writeback')
    masks=segments(truth,data['gallery_lengths'])
    lengths=data['gallery_lengths'][truth]
    for start,end in [(0,16),(16,24),(24,32),(32,48),(48,9999)]:
        masks['length_to_'+str(end)]=(lengths>start)&(lengths<=end)
    # Source duplicates are scored as a single entity in macro rates.
    groups={}
    for key,mask in masks.items():
        topics_,ix,count=np.unique(truth[mask],return_inverse=True,return_counts=True)
        result=dict(n=int(mask.sum()),subjects=len(topics_))
        for col,tag in enumerate(['top1','top16','top160']):
            oldhits=base[mask,col];hits=current[mask,col]
            a=np.bincount(ix,weights=oldhits)/count
            b=np.bincount(ix,weights=hits)/count
            result[tag]=dict(before=int(oldhits.sum()),after=int(hits.sum()),
                    gain=int((~oldhits&hits).sum()),loss=int((oldhits&~hits).sum()),
                    macro_before_ppm=round(a.mean()*1e6),macro_after_ppm=round(b.mean()*1e6),
                    subjects_gain=int((b>a).sum()),subjects_loss=int((b<a).sum()),
                    subjects_tied=int((a==b).sum()),all_correct_before=int((a==1).sum()),
                    all_correct_after=int((b==1).sum()))
        groups[key]=result
    raw=data['lengths'].astype('i8');q=data['question_length'].astype('i8');g=data['gallery_lengths'].astype('i8')
    start=int(((q+3)//4).sum()*((g+3)//4).sum())
    spent0=int((q[:,None]*raw[:,:160]).sum())
    spent1=int((q[:,None]*np.take_along_axis(raw,columns,axis=1)).sum())
    # Count query-level changes in response sets, not just label-level hits.
    oldset=np.take_along_axis(ids,old,axis=1)
    newset=np.take_along_axis(ids,full,axis=1)
    transfers={}
    for k in (1,16,160):
        displaced=[len(set(a[:k])-set(b[:k])) for a,b in zip(oldset,newset)]
        transfers[k]=dict(changed_queries=sum(n>0 for n in displaced),changed_slots=sum(displaced),
                    max_displaced=max(displaced))
    return dict(views=groups,changed_sets=transfers,
        cells=dict(coarse_both=start,refine_original=spent0,refine_new=spent1,
        overall_original=start+spent0,overall_new=start+spent1,
        coarse_alignments=len(q)*len(g),fine_alignments=len(q)*160))


if __name__=='__main__':
    print(json.dumps(report(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
