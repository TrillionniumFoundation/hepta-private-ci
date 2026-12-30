"""Third, sealed acoustic panel. Test file has only MFCC arrays."""
from pathlib import Path
import sys,time,json,base64
import numpy as np
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from film_guard598 import Min,assignment,pick,setup,first,EVERY,CUTS,tagof
from film_enroll import roles,raw,views,arrays,PINS,MODES,BASE,N
from film_gallery import gallery,candidates,prepare,Search
from film_ear import mm,Cinema,read,check,encode,dump,file
from film_role_audio import short
from theta20_native import Native
from ctx598_native import sha,S
LOCK='8e687e59d61cea53e6b4360bc8b255a979b749e73474fcc02ae81809f5ad5029'
TRAIN='8c33f82dce5a018bdc6da6cb9ba698f655afed4fde397cc20014a45199aacf59'
EDIT='58e2888f2a32faea1e1c0b34f59d2631d49cf3c578587127c5b1247c54583148'
def trials(path):
    check(file(path)==LOCK,'test identity')
    with np.load(path,allow_pickle=False) as z:
        check(len(z.files)==384,'rows')
        rows=[z['row_%06d'%i]for i in range(384)]
    check(all(x.ndim==2 and x.shape[1]==20 and 4<=len(x)<=4096 and np.isfinite(x).all()
              and x.dtype.kind=='f'for x in rows),'MFCC')
    return rows
def retrieve(folder,archive,dictionary,theta,train,test,names):
    check(file(train)==TRAIN,'alignment')
    with np.load(train,allow_pickle=False) as q:
        loc={m:q['loc_'+m]for m in MODES}
    known,voice=gallery((archive,dictionary))
    check(known==names,'dictionary')
    engine=Native(theta)
    source=views(engine,raw(folder))
    observed=views(engine,trials(test))
    cand=short(candidates(Search(),observed['raw'],[prepare(v)for v in voice]))
    return {**cand,**arrays(observed,source,cand,loc)},engine.invocations
def tables(weights,tag,labels):
    check(file(weights)==EDIT,'weight identity')
    data=json.loads(weights.read_bytes())
    check(data['order']==assignment().tolist() and tuple(data['cuts'])==CUTS
          and data['source']==PINS and data['scale']==S and data['route_map']==tag,'mapping')
    bank={}
    masks=tagof(labels)[assignment()]
    for mode,b in data['banks'].items():
        for key,entry in b.items():
            value=base64.b64decode(entry['data'],validate=True)
            check(sha(value)==entry['sha'],'table')
            w=np.frombuffer(value,dtype='<u8').reshape(N,2)
            stop=CUTS[0 if key=='parent' else int(key[-1])]
            check(np.array_equal(w[:stop,0],masks[:stop])and (w[stop:]==0).all(),'masks')
            bank[mode,key]=w
    return bank
def exact_domain(graph,labels,names,subset,allowed):
    paths=sorted(set(labels))
    check(len(paths)==49,'programs')
    bit={p:1<<i for i,p in enumerate(paths)}
    tags=np.array([bit[labels[t]]for t in assignment()],dtype='<u8')
    mask=np.zeros(len(names),dtype='<i8')
    for i in np.unique(subset):
        mask[i]=sum(bit[p]for p in paths if p[0]in allowed[i] and graph.read(names[i],p))
    return tags,mask[subset]
def predict(folder,proj,dictionary,archive,theta,ctx,train,weights,test,out):
    tic=time.monotonic()
    check(not out.exists(),'fresh directory')
    names,labels,_,_,allowed,tag=roles(folder,proj,dictionary)
    seq=assignment()
    bank=tables(weights,tag,labels)
    data,theta_calls=retrieve(folder,archive,dictionary,theta,train,test,names)
    graph=Cinema(read(proj,'kb.txt'),mm.CarryNative())
    op=Min(ctx)
    graph_tags,valid=exact_domain(graph,labels,names,data['ids'],allowed)
    seal={}
    controls={}
    def submit(name,q):
        sid=np.take_along_axis(data['ids'],q['rank'],axis=1)[:,:10]
        ids=sid[:,0].tolist()
        program=[labels[j]for j in seq[q['role']]]
        sets=[graph.read(names[i],p) for i,p in zip(ids,program,strict=True)]
        check(all(len(set(s))==10 for s in sid),'distinct subjects')
        values=dict(subjects=ids,top10=sid.tolist(),relations=program,answers=sets)
        controls[name]=dict(fallback=q['fallback'],empty=sum(not s for s in sets),count=len(ids))
        seal[name]={}
        for key,value in values.items():
            dest=out/(name+'_'+key+'.jsonl')
            check(len(value)==384,'n')
            seal[name][key]=dict(name=dest.name,sha256=encode(value,dest))
    out.mkdir(mode=0o700)
    for mode in ('mixed','raw'):
        edge,d,permitted=setup(data,first(allowed),mode,seq,False)
        if mode=='raw':
            jobs={'raw4':'guard4','rawopen':'open4','rawparent':'parent'}
        else:
            jobs={p:p for p in ['parent']+[k+str(i)for k in ('guard','open')for i in range(1,5)]}
            jobs.update({k:'open4'for k in ('typeonly','jointonly','free','fullpath')})
        for name,source in jobs.items():
            live=permitted
            w=bank[mode,source]
            if name in ('jointonly','free'):live=np.full_like(live,EVERY)
            if name=='fullpath':
                w=w.copy()
                w[:,0]=graph_tags
                live=valid
            result=pick(op,edge,d,live,w,name not in ('typeonly','free'),True)
            submit(name,result)
    check(graph.start==graph.bank.fingerprint(),'graph changed')
    deps='film_seek.py film_seek.c film_context.py film_context.c film_role_audio.py film_gallery.py film_ear.py film_theta.py theta20_native.py theta20_build.py theta20.hepta weights/film_theta.json film_enroll.py film_guard598.py ctx598_build.py ctx598_native.py ctx598.hepta'.split()
    metadata=dict(program=file(Path(__file__)),files=seal,controls=controls,test=LOCK,training=PINS,weights=EDIT,
        elapsed=time.monotonic()-tic,alignments=TRAIN,graph=graph.info,gpu=False,theta_calls=theta_calls,
        hia_rows=op.rows,hia_calls=op.calls,hypotheses=op.rows*N,
        physical={k:file(ROOT/k)for k in deps})
    return dict(seal=dump(out/'seal.json',metadata),capture=metadata)
if __name__=='__main__':
    print(json.dumps(predict(*map(Path,sys.argv[1:])),sort_keys=True,indent=1))
