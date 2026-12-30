"""Candidate proposal only, no labelled template or subject data required."""
from pathlib import Path
from collections import Counter
import sys,json,os,time,tempfile
sys.path.insert(0,str(Path(__file__).resolve().parent))
from film_span_budget import *
from film_span_collect import pin


def pick_bank(kernel,questions,bank,frames,proposal,champion='original_with_span'):
    # This function never sees any query transcript, label or fitted cohort.
    n=np.asarray(list(map(len,bank)),dtype='f4')
    qlength=np.asarray(list(map(len,questions)),dtype='i4')
    d,a,b=kernel.score(frames(questions,4),frames(bank,4),.14)
    original=d+np.float32(.56)/np.sqrt(n)
    official=np.stack([np.argsort(r,kind='stable')[:480].copy() for r in original])
    extras=np.stack([np.argsort(r,kind='stable')[:640].copy() for r in d])
    alt=np.stack([u[~np.isin(u,v)][:160] for v,u in zip(official,extras)])
    ids=np.column_stack((official,alt)).astype('i4')
    subset=dict(ids=ids,lengths=n[ids],question_length=qlength,
        coarse=np.take_along_axis(d,ids,axis=1),
        ca=4*np.take_along_axis(a,ids,axis=1),cb=4*np.take_along_axis(b,ids,axis=1))
    del d,a,b,original
    cols=coarse(subset)[proposal]
    chosen={k:(np.take_along_axis(v,cols,axis=1) if v.ndim==2 else v)
               for k,v in subset.items()}
    x=chosen['ids']
    require(x.shape==(len(questions),160),'preselection')
    raw,start,end=kernel.score(frames(questions,1),frames(bank,1),.16,x)
    chosen.update(raw=raw,rawa=start,rawb=end)
    keep=choose(chosen,np.tile(np.arange(160),(len(raw),1)),champion)
    mapping={'ids':'ids','lengths':'lengths','score':'raw','start':'rawa','end':'rawb'}
    short={k:np.take_along_axis(chosen[v],keep,axis=1) for k,v in mapping.items()}
    return short,cols,keep


def forward(kernel,questions,bank,frames,proposal='short',champion='guard_half'):
    return pick_bank(kernel,questions,bank,frames,proposal,champion)[0]


def validate(home,training,voice,cache):
    sys.path.insert(0,str(home.resolve()))
    for k in ('film_enroll.py','film_gallery.py','film_seek.py','film_seek.c'):pin(home/k)
    import film_enroll as en
    from film_seek import frames
    pin(training/'train.npz')
    query=[en.prepare(x) for x in en.raw(training)]
    _,clips=en.gallery((voice/'kb_entity.npz',voice/'kb_entity_dict.txt'))
    bank=[en.prepare(x) for x in clips]
    del clips
    tempfile.tempdir=str(cache.parent.resolve())
    actual,cols,keep=pick_bank(en.Search(3),query,bank,frames,'short','guard_half')
    with np.load(cache,allow_pickle=False) as z:data={k:z[k] for k in z.files}
    ref=coarse(data)['short']
    require(np.array_equal(cols,ref),'selection')
    gold=choose(data,cols,'guard_half')
    require(np.array_equal(np.take_along_axis(cols,keep,axis=1),gold),'ordering')
    for k,v in {'ids':'ids','lengths':'lengths','score':'raw','start':'rawa','end':'rawb'}.items():
        require(np.array_equal(actual[k],np.take_along_axis(data[v],gold,axis=1)),'readout')
    return dict(questions=len(query),gallery=len(bank),proposal='short',champion='guard_half',
           refined_per_query=160,returned=16,checked_fields=5,
           aggregate_compare_items=5*len(query)*16)


if __name__=='__main__':
    print(json.dumps(validate(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
