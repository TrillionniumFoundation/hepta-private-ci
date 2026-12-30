"""Blind proposal pass. No calibration draw, no reference answer, no external write."""
from pathlib import Path
import json,sys,time
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from film_confidence import paired,partition,assert_bank,exact_domain,assignment,TRAIN,Min
from film_ear import mm,Cinema,read,check,file,encode,dump
from film_enroll import roles,views,raw,arrays,MODES
from film_fourth import gallery,prepare,Search,Native,proposals,SNAPSHOT
TEST='d92fdf04e7452c5b39b4c0710323b48de37b20a3236686914cdda32ff34eb2d8'
NQUERY=1536
def read_input(path):
    check(file(path)==TEST,'input')
    with np.load(path,allow_pickle=False)as z:
        check(len(z.files)==NQUERY,'panel')
        rows=[z['row_%06d'%i]for i in range(NQUERY)]
    check(all(x.dtype.kind=='f' and x.ndim==2 and x.shape[1]==20 and
           4<=len(x)<=4096 and np.isfinite(x).all()for x in rows),'format')
    return rows
def run(folder,proj,dictionary,archive,theta,ctx,train,test,out):
    t=time.monotonic()
    check(not out.exists() and file(train)==TRAIN,'fresh')
    names,labels,_,_,allowed,tag=roles(folder,proj,dictionary)
    graph=Cinema(read(proj,'kb.txt'),mm.CarryNative())
    bank=assert_bank(HERE/'weights'/'film_span_local.json',graph,tag)
    with np.load(train,allow_pickle=False)as z:loc={m:z['loc_'+m]for m in MODES}
    words,voice=gallery((archive,dictionary))
    check(words==names,'gallery')
    anchors=[prepare(v)for v in voice]
    del voice
    op=Min(ctx)
    seq=assignment()
    native=Native(theta)
    source=views(native,raw(folder))
    sounds=views(native,read_input(test))
    engine=Search(5)
    out.mkdir(mode=0o700)
    acoustic=proposals(engine,sounds['raw'],anchors)
    bits,links=exact_domain(graph,labels,names,acoustic['ids'],allowed)
    scores=[]
    choices=[]
    positions=[]
    fallback=0
    for i in range(0,NQUERY,256):
        s=slice(i,i+256)
        data={k:v[s]for k,v in acoustic.items()}
        data.update(arrays({k:v[s]for k,v in sounds.items()},source,data,loc))
        p,q=paired(op,data,bits,links[s],seq,bank)
        choices.extend(seq[p['role']].tolist())
        positions.extend(p['who'].tolist())
        scores.extend(q)
        fallback+=p['fallback']
    bins=partition(scores)
    check(np.bincount(bins).tolist()==[768,384,192,192],'partition')
    take=np.arange(NQUERY),np.array(positions)
    topics=acoustic['ids'][take].tolist()
    routes=[labels[j]for j in choices]
    reply=[graph.read(names[x],r)for x,r in zip(topics,routes,strict=True)]
    # Before any sampling, freeze the proposed span for every future eligible key.
    span={'start':acoustic['start'][take].tolist(),'end':acoustic['end'][take].tolist()}
    extra=dump(out/'locations.json',span)
    check(graph.bank.fingerprint()==graph.start,'immutable graph')
    meta={}
    for k,v in dict(segments=bins.tolist(),subjects=topics,relations=routes,answers=reply).items():
        p=out/(k+'.jsonl')
        check(len(v)==NQUERY,'length')
        meta[k]=dict(name=p.name,sha256=encode(v,p))
    import film_span_direct,film_span_collect,film_span_budget,film_span_rank
    physical={Path(m.__file__).name:file(Path(m.__file__))for m in
        (film_span_direct,film_span_collect,film_span_budget,film_span_rank)}
    deps='film_confidence.py film_fourth.py film_enroll.py film_span_guard.py film_guard598.py film_span_enroll.py film_third.py film_seek.c film_seek.py film_context.py film_context.c film_role_audio.py film_ear.py theta20_native.py theta20.hepta weights/film_theta.json ctx598.hepta ctx598_native.py film_gallery.py'.split()
    physical.update({k:file(HERE/k)for k in deps})
    capture=dict(test=TEST,program=file(Path(__file__)),files=meta)
    return dict(seal=dump(out/'seal.json',capture),capture=capture,locations=extra,
                training=TRAIN,weights=SNAPSHOT,cells=np.bincount(bins).tolist(),fallback=fallback,
                physical=physical,theta_calls=native.invocations,hia_rows=op.rows,gpu=False,
                hia_calls=op.calls,elapsed=time.monotonic()-t)
if __name__=='__main__':print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=1))
