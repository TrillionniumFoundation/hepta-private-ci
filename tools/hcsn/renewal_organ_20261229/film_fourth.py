"""Locked fourth acoustic panel: entity retrieval, graph support and local penalties."""
from pathlib import Path
import json,sys,time
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from film_span_guard import apply_extra,geometry,CACHE
from film_span_enroll import proposals
from film_third import tables,exact_domain,TRAIN,EDIT
from film_enroll import roles,views,raw,arrays,BASE,N,PINS,MODES
from film_guard598 import pick,first,setup,assignment,CUTS,tagof
from film_gallery import candidates,prepare,gallery,Search
from film_role_audio import short
from film_ear import mm,Cinema,read,check,encode,dump,file
from ctx598_native import Min,weight
from theta20_native import Native
TEST='1f1dc2f738135b36d6b5cb8e256959cef003e3a7b978692f2c15d42365b18a4a'
SNAPSHOT='2d37828193626ebae7174bd6169f76d1aaee7ad1c2f1eea1fe3fb136c8deed36'
COUNT=768
def trials(path):
    check(file(path)==TEST,'locked')
    with np.load(path,allow_pickle=False)as z:
        check(len(z.files)==COUNT,'panel')
        rows=[z['row_%06d'%i] for i in range(COUNT)]
    check(all(x.dtype.kind=='f'and x.ndim==2 and x.shape[1]==20 and
              4<=len(x)<=4096 and np.isfinite(x).all()for x in rows),'acoustics')
    return rows
def oldshort(engine,x,bank):
    pieces=[short(candidates(engine,x[j:j+256],bank)) for j in range(0,len(x),256)]
    return {k:np.concatenate([p[k]for p in pieces])for k in pieces[0]}
def submit(answers,name,data,p,graph,names,labels,seq,out):
    table=np.take_along_axis(data['ids'],p['rank'],axis=1)[:,:10]
    ids=table[:,0].tolist()
    programs=[labels[t] for t in seq[p['role']]]
    reply=[graph.read(names[i],r)for i,r in zip(ids,programs,strict=True)]
    check(all(len(set(row))==10 for row in table),'duplicates')
    values=dict(subjects=ids,top10=table.tolist(),relations=programs,answers=reply)
    check(name not in answers,'repeat')
    answers[name]={}
    for k,v in values.items():
        target=out/(name+'_'+k+'.jsonl')
        check(len(v)==COUNT,'n')
        answers[name][k]=dict(name=target.name,sha256=encode(v,target))
    return dict(rows=len(ids),fallback=p['fallback'],empty=sum(not t for t in reply))
def newmodels(op,data,types,seq,labels,bits,links,weights):
    for arm in ['spanroot','span1','span2','span3','spanlocal','spanguard','spanraw','spanopen','spanfull']:
        n={'spanroot':BASE,'span1':CUTS[1],'span2':CUTS[2],'span3':CUTS[3]}.get(arm,N)
        key=arm if arm in ('spanguard','spanraw') else 'spanlocal'
        bank=weights[key]
        bias=np.zeros(N,dtype='<i8')
        E,D=geometry(data,'raw'if key=='spanraw'else'mixed',seq,False)
        if arm not in ('spanfull','spanopen'):
            bias[:n]=bank['bias'][:n]
            apply_extra(D,data['ids'],[line for line in bank['extra'] if line[1]<n])
        mask=bits
        live=links
        if arm=='spanopen':
            mask=tagof(labels)[seq]
            live=types
        W=weight(mask,bias,np.arange(N)<n)
        p=pick(op,E,D,live,W,True,True)
        yield arm,p
def run(folder,proj,dictionary,archive,theta,ctx,train,oldw,patch,test,out):
    start=time.monotonic()
    check(not out.exists() and file(patch)==SNAPSHOT and file(train)==TRAIN,'artifacts')
    snap=json.loads(patch.read_bytes())
    names,labels,_,_,allowed,tag=roles(folder,proj,dictionary)
    seq=assignment()
    old=tables(oldw,tag,labels)
    graph=Cinema(read(proj,'kb.txt'),mm.CarryNative())
    check(snap['train']==CACHE and snap['table']==tag and snap['graph']==graph.start,'binding')
    with np.load(train,allow_pickle=False)as z:loc={m:z['loc_'+m]for m in MODES}
    words,voice=gallery((archive,dictionary))
    check(words==names,'gallery')
    anchors=[prepare(r)for r in voice]
    del voice
    native=Native(theta)
    source=views(native,raw(folder))
    questions=views(native,trials(test))
    engine=Search(5)
    op=Min(ctx)
    out.mkdir(mode=0o700)
    seals={};controls={};timing={}
    for version,find in [('base',oldshort),('span',proposals)]:
        tic=time.monotonic()
        data=find(engine,questions['raw'],anchors)
        data.update(arrays(questions,source,data,loc))
        bits,links=exact_domain(graph,labels,names,data['ids'],allowed)
        if version=='base':
            E,D,live=setup(data,first(allowed),'mixed',seq,False)
            for arm in ('baseguard','baseopen','basefull'):
                W=old['mixed','guard4'if arm=='baseguard'else'open4'].copy()
                if arm=='basefull':W[:,0]=bits
                p=pick(op,E,D,links if arm=='basefull'else live,W,True,True)
                controls[arm]=submit(seals,arm,data,p,graph,names,labels,seq,out)
        else:
            for arm,p in newmodels(op,data,first(allowed)[data['ids']],seq,labels,bits,links,snap['patches']):
                controls[arm]=submit(seals,arm,data,p,graph,names,labels,seq,out)
        timing[version]=time.monotonic()-tic
    check(graph.bank.fingerprint()==graph.start and len(seals)==12,'graph/arms')
    import film_span_direct,film_span_collect,film_span_budget,film_span_rank
    extra={Path(m.__file__).name:file(Path(m.__file__))for m in
        (film_span_direct,film_span_collect,film_span_budget,film_span_rank)}
    deps='film_enroll.py film_span_guard.py film_guard598.py film_span_enroll.py film_third.py film_seek.c film_seek.py film_context.py film_context.c film_role_audio.py film_ear.py theta20_native.py theta20.hepta weights/film_theta.json ctx598.hepta ctx598_native.py film_gallery.py'.split()
    m=dict(program=file(Path(__file__)),files=seals,controls=controls,test=TEST,training=PINS,weights=EDIT,
        patches=SNAPSHOT,train_costs=CACHE,original=TRAIN,graph=graph.info,gpu=False,timing=timing,
        theta_calls=native.invocations,hia_calls=op.calls,hia_rows=op.rows,hypotheses=op.rows*N,
        elapsed=time.monotonic()-start,physical={**extra,**{k:file(HERE/k)for k in deps}})
    return dict(seal=dump(out/'seal.json',m),capture=m)
if __name__=='__main__':print(json.dumps(run(*map(Path,sys.argv[1:])),indent=1,sort_keys=True))
