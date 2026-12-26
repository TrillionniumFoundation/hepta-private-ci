"""Recompute only purchased Wav2Vec2 prefixes. Keep all utterances and arrays on the source host."""
import json
import os
import sys
from pathlib import Path
from time import perf_counter

from corpus import source,ctc,setup,torch,np,decode_audio,sha
from study import FILMS,fit_media,policy_fit,schedule,HEADS,ingest,events,reduce_scores,word_metrics
import joint
from revisions import allocate,calibrate,COST,CAP,run

RULES=('option_pre','option_post','tail_post')
JOINT=('hepta','blind','last_entropy','pre','no_final','wrong')


def serve(train,media_loader,cues,sr,pcm,model,labels,rule,path,context=None):
    if context is None:
        fit=fit_media(train)
        policy=policy_fit(train,fit)
        calibrator=calibrate(train,fit)
    else:
        policy=joint.fit(train,rule!='blind')
        fit=joint.persistence()
    n=len(cues)
    out=np.full((n,68),np.nan)
    allowed={'media':np.full((n,3,68),np.nan),'feat':np.full((n,3,10),np.nan)}
    purchased=np.zeros((n,3),dtype=bool)
    text=np.empty((n,3),dtype=object)
    times=np.zeros(3)
    start=perf_counter()

    def read(ids,t):
        for i in ids:
            assert purchased[i,:t].all() and not purchased[i,t:].any()
            k=round((cues[i]-.2)*sr)
            samples=pcm[k:k+sr*(t+1)].copy()
            assert len(samples)==sr*(t+1)
            t0=perf_counter()
            text[i,t],allowed['feat'][i,t]=ctc(model,labels,samples,sr)
            times[t]+=perf_counter()-t0
            allowed['media'][i,t]=media_loader(i,t)
            purchased[i,t]=True

    read(np.arange(n),0)
    if context is None:
        level=schedule(allowed,policy,rule,read)
        ids,chosen,_=allocate(allowed,level,calibrator)
    else:
        allowed['context']=context
        level,chosen=joint.route(allowed,policy,rule,read)
        ids=np.column_stack([np.flatnonzero(level==t) for t in (1,2)])
    assert np.array_equal(purchased,np.arange(3)<=level[:,None])
    assert len(ids)*4==n and np.all(COST[chosen].sum(1)<=CAP)
    mu,coef=fit
    out[:]=mu+coef[0]*(allowed['media'][:,0]-mu)
    for pair,masks in zip(ids,chosen,strict=True):
        for i,mask in zip(pair,masks,strict=True):
            for j,h in enumerate(HEADS):
                if mask&(1<<j):
                    out[i,h]=mu[h]+coef[level[i],h]*(allowed['media'][i,level[i],h]-mu[h])
    assert np.isfinite(out).all()
    delivered=list(text[np.arange(n),level])
    elapsed=perf_counter()-start
    np.savez_compressed(path,text=delivered,out=out,levels=level,masks=chosen)
    detail=dict(asr_calls=purchased.sum(0).tolist(),input_seconds=int(purchased.sum(0)@[1,2,3]),
                revision_cost=int(COST[chosen].sum()),max_cost=int(COST[chosen].sum(1).max()),
                asr_seconds=times.round(6).tolist(),service_seconds=round(elapsed,6),hash=sha(path))
    return detail,purchased,text,allowed['feat']


def score(train,test,rule,path,run_info):
    detail,bought,text,features=run_info
    # The agreement check happens after the final delivery is persisted.
    assert np.array_equal(test['text'][bought],text[bought])
    assert np.array_equal(test['feat'][bought],features[bought])
    with np.load(path,allow_pickle=False) as delivered:
        words=word_metrics(dict(ref=test['ref'],text=delivered['text'][:,None]))[:,0]
        detail['metrics']=reduce_scores(events(delivered['out'],test['target'],words))
        detail['word_counts']=[int(words[:,k].sum()) for k in (1,2,3)]
    check=joint.assess(train,test)[rule] if rule in JOINT else run(train,test,rule)['conditioned']
    assert detail['metrics']==check['metrics'] and detail['revision_cost']==check['sum_cost']
    detail['agreement']=True
    return detail


@torch.inference_mode()
def main(root,folder,out,mode):
    root,folder,out=(x.resolve() for x in (root,folder,out))
    os.chdir(root)
    out.mkdir(parents=True,exist_ok=False)
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    model,labels,_=setup()
    report={}
    for a,b in (FILMS,FILMS[::-1]):
        train=joint.assemble(root,folder,b)[0] if mode else ingest(folder,b)
        packet,media,sr,rows=source(root,a)
        cues=[row['cue'] for row in rows]
        pcm=decode_audio(media,packet,sr)
        with np.load(folder/(a+'.npz'),allow_pickle=False) as z:
            observed=z['media']
        assert observed.shape==(len(cues),3,68)
        context=None
        if mode:
            idx=joint.interleave(len(cues))
            context=joint.hidden(root,a,len(cues))[0][idx]
            observed=observed[idx]
            cues=np.asarray(cues)[idx]
        saved={}
        for rule in (JOINT if mode else RULES):
            path=out/(a+'-'+rule+'.npz')
            info=serve(train,lambda i,t:observed[i,t],cues,sr,pcm,model,labels,rule,path,context)
            saved[rule]=(path,info)
        test=joint.assemble(root,folder,a)[0] if mode else ingest(folder,a)
        report[a]={rule:score(train,test,rule,*saved[rule]) for rule in saved}
        del test,train,saved,info
    (out/'report.json').write_text(json.dumps(report))
    print(json.dumps(report,separators=(',',':')))


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('assertions required')
    assert len(sys.argv)==4 or sys.argv[4:]==['--joint']
    main(*map(Path,sys.argv[1:4]),mode=len(sys.argv)==5)
