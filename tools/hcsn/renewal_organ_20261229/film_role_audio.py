"""Leave-one-utterance-out controls and independent statistical views."""
from pathlib import Path
from hashlib import sha256
import json,sys,time
import numpy as np
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from film_gallery import domain,topics
from film_context import Context,select
from film_ear import tag_for,audio,check,read,file,mm
from film_seek import prepare,response
from theta20_native import Native
MODES=('raw','renewal','theta')
def encode(mode,rows,engine):
    if mode=='raw':return rows
    if mode=='renewal':return response(rows)
    check(mode=='theta','mode')
    return engine.encode(rows)
def load_train(folder,projection,dictionary,elf,sources,pins):
    check(file(dictionary)=='9c15b4b7d5b0bf4fe035361fa8a8737722c0019ad8296c9c7e57f540c8741661','dict')
    labels=[s.split('\t')[1] for s in dictionary.read_text().splitlines()]
    truth=topics(folder,labels)
    routes=tag_for(read(projection,'vanilla_train_templates.txt'),folder/'train_questions.jsonl',mm.CarryNative())[1]
    roles=domain(projection,labels)
    check(all(y[0] in roles[x] for x,y in zip(truth,routes)),'domain')
    records={}
    for mode,path in zip(MODES,sources,strict=True):
        check(file(path)==pins[mode],'identity')
        with np.load(path,allow_pickle=False)as v:
            obj={k:v[k] for k in v.files}
        check(np.array_equal(obj.pop('truth'),truth),'mapping')
        records[mode]=obj
    op=Native(elf)
    inputs=[prepare(x) for x in audio(folder,'train.npz')]
    features={m:encode(m,inputs,op) for m in MODES}
    return labels,truth,routes,roles,records,features
def short(obj,limit=16,penalty=2.0):
    s=obj['score']+np.float32(penalty)/np.sqrt(obj['lengths'])
    order=np.argsort(s,kind='stable')[:,:limit]
    return {k:np.take_along_axis(obj[k],order,axis=1)for k in ('score','lengths','ids','start','end')}
def contexts(C,emit,anchors,item,known,mask=2):
    spans=item['start'],item['end']
    oracle=known['located'][:,1:3].astype('i4')
    ref=(oracle[:,0:1],oracle[:,1:2])
    return C.costs(emit,anchors,spans,ref,stride=2,pad=mask)
def quality(choice,idx,truth,routes):
    ok=truth==choice[:,0]
    good=np.asarray(routes)==np.asarray(routes)[idx]
    return [int(ok.sum()),int(good.sum()),int((ok&good).sum()),int((truth[:,None]==choice[:,:10]).any(axis=1).sum())]
def evaluate(folder,proj,dictionary,elf,out,paths,pins):
    start=time.monotonic()
    names,truth,routes,allowed,records,sounds=load_train(folder,proj,dictionary,elf,paths,pins)
    C=Context()
    out.mkdir(mode=0o700)
    log={}
    cache={}
    for mode in MODES:
        cur=records[mode]
        small=short(cur)
        cost=contexts(C,sounds[mode],sounds[mode],small,cur)
        cache[mode]=(small,cost)
    small=cache['raw'][0]
    cost=cache['raw'][1]*np.float32(.5)
    for other in ('renewal','theta'):
        cost+=np.float32(.25)*contexts(C,sounds[other],sounds[other],small,records[other])
    cache['mixed']=(small,cost)
    for mode,(cand,cost) in cache.items():
        scores={}
        for penalty in (1.,2.,3.):
            for factor in (0,.25,.5,1.,2.):
                sid,idx=select(cand,cost,allowed,routes,penalty,factor,True)
                scores[f'{penalty}/{factor}']=quality(sid,idx,truth,routes)
        free=select(cand,cost,allowed,routes,2.,0.,True,False)
        path=out/(mode+'.npz')
        with path.open('xb')as w:np.savez(w,**cand,context=cost)
        log[mode]=dict(free=quality(*free,truth,routes),typed=scores,receipt=file(path))
    return dict(training=pins,results=log,n=len(truth),body=file(Path(__file__)),seconds=time.monotonic()-start)
if __name__=='__main__':
    print(json.dumps(evaluate(*map(Path,sys.argv[1:6]),list(map(Path,sys.argv[6:9])),
        json.loads(sys.argv[9])),sort_keys=True,indent=1))
