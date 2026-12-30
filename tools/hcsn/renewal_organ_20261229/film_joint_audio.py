"""Frozen blind projection. The only test-side input is a 384-item array archive."""
from pathlib import Path
import sys,json,time,gc
sys.path.insert(0,str(Path(__file__).resolve().parent))
import numpy as np
from film_role_audio import MODES,load_train,short,contexts
from film_role_audio import encode as view
from film_ear import audio,embed,ranks,mm,Cinema,read,check,file,body,dump,encode
from film_context import select,Context
from film_gallery import gallery,candidates,prepare,Search
from theta20_native import Native
HERE=Path(__file__).resolve().parent
PINS={"raw":"6254fb4edf6d6dea6a18174a6594ed3b0762b022a1760da6dc61f41dd0ff05e3","renewal":"07dc5d8e9f64591bfca40f71c5457d4eae58b97d260709d77fee3d7d8015ac07","theta":"4557424ff37348168b77c79886468a82875af136a659553670f7fa48287a3af3"}
TEST='b789b10fbcfc7c5dd0176be4fa1bf23025b83f905abe8503113d6e4b345b0721'
AUDIO='4a2a41c154de5ad10d13e15892f52966b4f2eda1dfd2d0d1387ebfbdb1646faa'
PENALTY=1.
FACTOR=.5
def trials(path):
    check(file(path)==TEST,'locked')
    with np.load(path,allow_pickle=False)as z:
        check(len(z.files)==384,'rows')
        rows=[z['row_%06d'%i] for i in range(384)]
    check(all(x.shape[1:]==(20,) and 4<=len(x)<=4096 and np.isfinite(x).all()for x in rows),'audio')
    return rows
def programming(item,cost,allowed,routes,typed):
    # Out of type support we fall back to the independently best acoustic proposal.
    use=allowed
    if typed:
        seen={p[0]for p in routes}
        mask=np.array([not any(allowed[j]&seen for j in v) for v in item['ids']])
    else:mask=np.zeros(len(cost),dtype=bool)
    ids=np.empty(item['ids'].shape,dtype='i4')
    tags=np.empty(len(cost),dtype='i4')
    for index,active in ((~mask,typed),(mask,False)):
        if not index.any():continue
        sel={k:v[index] for k,v in item.items()}
        ids[index],tags[index]=select(sel,cost[index],use,routes,PENALTY,
                         FACTOR if active else 0.,False,active)
    return ids[:,:10],tags,int(mask.sum())
def blind(folder,projection,dictionary,elf,out,paths,archive,test):
    start=time.monotonic()
    check(body()[0]=='755e84ff50a49a58d370d2e0de679135182941cb1024a0a20aa8f509e541a7c4','base')
    check(file(HERE/'film_ear.py')==AUDIO,'previous')
    names,truth,routes,allowed,records,bank=load_train(folder,projection,dictionary,elf,paths,PINS)
    allnames,voice=gallery((archive,dictionary))
    check(allnames==names,'gallery')
    raw=[prepare(r)for r in voice]
    del voice
    check(not out.exists(),'require new path')
    trial=trials(test)
    inputs=[prepare(r)for r in trial]
    kernel=Search()
    context=Context()
    native=Native(elf)
    proposals={}
    contexts_used={}
    timing={}
    answers={}
    for method in MODES:
        tic=time.monotonic()
        clips=view(method,inputs,native)
        entities=view(method,raw,native)
        table=candidates(kernel,clips,entities)
        subset=short(table)
        proposals[method]=subset
        cost=contexts(context,clips,bank[method],subset,records[method])
        contexts_used[method]=contexts(context,clips,bank[method],proposals['raw'],records[method]) if method!='raw' else cost
        answers[method]=programming(subset,cost,allowed,routes,True)
        if method=='raw':answers['untyped']=programming(subset,cost,allowed,routes,False)
        timing[method]=time.monotonic()-tic
        del entities
        gc.collect()
    mixed=contexts_used['raw']*np.float32(.5)
    for method in ('renewal','theta'):mixed+=np.float32(.25)*contexts_used[method]
    answers['mixed']=programming(proposals['raw'],mixed,allowed,routes,True)
    sid,pick,_=answers['mixed']
    answers['shift']=(np.roll(sid,1,axis=0),pick,0)
    old=ranks(embed(audio(folder,'train.npz')),embed(trial))['renewal']
    answers['bound']=(truth[old,None],np.asarray(old,dtype='i4'),0)
    graph=Cinema(read(projection,'kb.txt'),mm.CarryNative())
    out.mkdir(mode=0o700)
    details={}
    links={}
    for name,(sid,pos,fallback) in answers.items():
        ids=sid[:,0].tolist()
        lookup=[routes[i] for i in pos]
        observed=[graph.read(names[i],p) for i,p in zip(ids,lookup,strict=True)]
        values=dict(subjects=ids,top10=sid.tolist(),relations=lookup,answers=observed)
        links[name]={}
        for key,v in values.items():
            dest=out/(name+'_'+key+'.jsonl')
            check(len(v)==384,key)
            links[name][key]=dict(name=dest.name,sha256=encode(v,dest))
        details[name]=dict(fallback=fallback,n=len(ids),unique_topics=len(set(ids)),
                      unique_roles=len(set(lookup)),empty=sum(not t for t in observed))
    check(graph.bank.fingerprint()==graph.start,'frozen facts')
    deps='film_seek.py film_seek.c film_context.py film_context.c film_role_audio.py film_gallery.py film_ear.py film_theta.py theta20_native.py theta20_build.py theta20.hepta weights/film_theta.json'.split()
    metadata=dict(program=file(Path(__file__)),files=links,test=TEST,
            training=PINS,controls=details,gpu=False,timing=timing,elapsed=time.monotonic()-start,
            theta_calls=native.invocations,graph=graph.info,physical={k:file(HERE/k) for k in deps})
    return dict(seal=dump(out/'seal.json',metadata),capture=metadata)
if __name__=='__main__':
    print(json.dumps(blind(*map(Path,sys.argv[1:6]),list(map(Path,sys.argv[6:9])),
                           *map(Path,sys.argv[9:11])),sort_keys=True,indent=1))
