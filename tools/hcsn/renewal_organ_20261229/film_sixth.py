"""Sealed test of five direct writes, price and label controls and capped reading."""
from pathlib import Path
import sys,json,time
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
sys.path.insert(1,str(HERE/'results/replayrisk'))
import replay_select as replay
from film_fifth_fit import PIN,K,parent,combine,open_bank,extra_costs,Context
from film_fifth import TRAIN,SNAPSHOT,roles,views,raw,arrays,MODES,Min,assignment,assert_bank
from film_fourth import exact_domain,apply_extra,proposals,gallery,prepare,Search,Native,mm,Cinema,N
from film_ear import read,check,file,dump,encode
TEST='7d0da4bbbc7bfaf3ad9e24560c1bfc88fee6d281754c6302bbb06337da2e9df0'
PENALTIES='a64404403e8a66a158765c05ddaa6152d66a8f80b2ae5303d2556cf80c7c0d40'
BUDGET=10
LIMIT=75
ROWS=768
def audio(path):
    check(file(path)==TEST,'locked')
    with np.load(path,allow_pickle=False)as z:
        check(len(z.files)==ROWS,'size')
        items=[z['row_%06d'%j]for j in range(ROWS)]
    check(all(x.dtype.kind=='f'and x.ndim==2 and x.shape[1]==20 and 4<=len(x)<=4096
       and np.isfinite(x).all()for x in items),'MFCC')
    return items
def gated(p,q,codes):
    # Single best semantic change per query. No row truth or official position.
    choices=[]
    for i in range(ROWS):
        j=int(q['role'][i])
        surplus=int(p['cost'][i])-int(q['cost'][i])
        changed=q['who'][i]!=p['who'][i] or codes[j]!=codes[p['role'][i]]
        choices.append([(j-N,surplus)]if changed and j>=N and surplus>0 else [])
    cells=[(list(range(K)),BUDGET)]
    result=replay.solve(choices,cells,BUDGET,touch_cap=LIMIT)
    check(result['feasible']and replay.verify(choices,cells,BUDGET,result,touch_cap=LIMIT),'dual')
    modified={k:(v.copy()if isinstance(v,np.ndarray)else v)for k,v in p.items()}
    for i,s in enumerate(result['selection']):
        if s is None:continue
        check(int(q['role'][i])==N+s,'key')
        for field in ('cost','role','who'):modified[field][i]=q[field][i]
        # One selected head may insert a single subject. All other entries keep parent order.
        j=int(q['who'][i])
        old=p['rank'][i]
        modified['rank'][i]=np.r_[j,old[old!=j]]
    meta=dict(thresholds=result['thresholds'],eligible=sum(map(len,choices)),best=result['best'])
    return modified,meta
def infer(folder,proj,dictionary,archive,theta,ctx,train,keys,test,out):
    start=time.monotonic()
    check(not out.exists() and file(train)==TRAIN,'artifacts')
    names,labels,_,_,allowed,tag=roles(folder,proj,dictionary)
    graph=Cinema(read(proj,'kb.txt'),mm.CarryNative())
    priorbank=assert_bank(HERE/'weights'/'film_span_local.json',graph,tag)
    memory,tags=open_bank(keys,PIN,labels)
    g=HERE/'weights'/'film_fifth_guard.json'
    check(file(g)==PENALTIES,'guard')
    guard=json.loads(g.read_bytes())
    check(guard['table']==tag and guard['graph']==graph.start and guard['keys']==PIN
         and tags.tolist()==guard['program_mask'] and guard['stages']==[75,150,225,300,375],'bound')
    seq=assignment()
    codes=[labels[j]for j in seq]+[memory['routes'][j].decode('ascii')for j in memory['order']]
    shuffled=np.roll(tags,1)
    wrong=codes[:N]+[codes[-1]]+codes[N:-1]
    native=Native(theta)
    op=Min(ctx)
    engine=Context()
    with np.load(train,allow_pickle=False)as z:loc={m:z['loc_'+m]for m in MODES}
    words,voices=gallery((archive,dictionary))
    check(words==names,'dictionary')
    anchors=[prepare(x)for x in voices]
    del voices
    out.mkdir(mode=0o700)
    train_audio=views(native,raw(folder))
    queries=views(native,audio(test))
    data=proposals(Search(5),queries['raw'],anchors)
    data.update(arrays(queries,train_audio,data,loc))
    bits,links=exact_domain(graph,labels,names,data['ids'],allowed)
    prior=parent(op,data,bits,links,priorbank,False)
    base=prior[1]
    models={'parent':base,'raw':parent(op,data,bits,links,priorbank,False,'spanraw')[1]}
    novel=extra_costs(engine,queries,data,memory)
    models['free']=combine(op,novel,tags,links,prior,K)
    models['shuffled']=combine(op,novel,shuffled,links,prior,K)
    apply_extra(novel,data['ids'],guard['patches'])
    for i,n in enumerate(guard['stages'],1):models['self'+str(i)]=combine(op,novel,tags,links,prior,n)
    models['capped'],calculation=gated(base,models['self5'],codes)
    # Separate agreement check: only publish changes with a matching subject prefix.
    copy={k:(v.copy()if isinstance(v,np.ndarray)else v)for k,v in base.items()}
    keep=models['self5']['who']==base['who']
    for field in ('cost','role','rank','who'):copy[field][keep]=models['self5'][field][keep]
    models['roleonly']=copy
    seals={}
    summaries={}
    for arm,p in models.items():
        book=wrong if arm=='shuffled'else codes
        top=np.take_along_axis(data['ids'],p['rank'],axis=1)[:,:10]
        ids=top[:,0].tolist()
        programs=[book[t]for t in p['role']]
        reply=[graph.read(names[i],r)for i,r in zip(ids,programs,strict=True)]
        check(all(len(set(row))==10 for row in top),'rank')
        hit=p['role']>=N
        usage=np.bincount(p['role'][hit]-N,minlength=K)
        summaries[arm]=dict(rows=ROWS,fallback=p['fallback'],memory=int(hit.sum()),
             distinct=int((usage>0).sum()),max_use=int(usage.max()),ten_largest=int(np.sort(usage)[-10:].sum()),
             changed_subject=int((base['who']!=p['who']).sum()),
             changed_program=sum(r!=codes[t]for t,r in zip(base['role'],programs)),empty=sum(not x for x in reply))
        target={}
        for key,v in dict(subjects=ids,top10=top.tolist(),relations=programs,answers=reply).items():
            path=out/(arm+'_'+key+'.jsonl')
            target[key]=dict(name=path.name,sha256=encode(v,path))
        seals[arm]=target
    check(graph.start==graph.bank.fingerprint()and len(seals)==11,'graph')
    deps='film_fifth_fit.py film_fifth_context.py film_fifth.py film_confidence.py film_fourth.py film_enroll.py film_span_guard.py film_guard598.py film_span_enroll.py film_third.py film_seek.c film_seek.py film_context.py film_context.c film_role_audio.py film_ear.py theta20_native.py theta20.hepta weights/film_theta.json ctx598.hepta ctx598_native.py film_gallery.py'.split()
    phys={k:file(HERE/k)for k in deps}
    phys['replay_select.py']=file(Path(replay.__file__))
    rec=dict(program=file(Path(__file__)),files=seals,test=TEST)
    return dict(seal=dump(out/'seal.json',rec),capture=rec,physical=phys,summary=summaries,
       capped=calculation,weights=PIN,guard=PENALTIES,prior=SNAPSHOT,training=TRAIN,
       theta_calls=native.invocations,rows=op.rows,calls=op.calls,elapsed=time.monotonic()-start,gpu=False)
if __name__=='__main__':print(json.dumps(infer(*map(Path,sys.argv[1:])),sort_keys=True,indent=1))
