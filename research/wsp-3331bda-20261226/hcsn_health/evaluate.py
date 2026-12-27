"""D replays the frozen choices only. All emitted results are aggregates."""
from common import *
from select_edits import head_gradient

FROZEN='6bdd6dc659ed8b7524c353a2be2bc4db57ad993302d58b0f420f64e4568fcd81'
DIRECT=('cross','linear','local','readout')
MODES=('same','age','point','mean','reverse')
HEADS=('original','newton')


def proven():
    plan=json.loads(check(HERE/'plan.json',FROZEN))
    assert plan['code']==commit_hashes()
    assert (plan['fit'],plan['metadata'],plan['source'])==(PIN_FIT,PIN_META,PIN_SRC)
    x,y,h=sample(True)
    assert (plan['ids'],plan['n'])==(h,len(y))
    return plan,x,y


def prepare(exe,plan,x,y):
    prepared={}
    for i,name in enumerate(TAGS):
        models=pair(i)
        f=run(exe,models['original'],x)[:,:8]
        prepared[name]={}
        for head,raw in models.items():
            row=plan['plans'][name][head]
            assert sha(raw)==row['digest']
            bodies={'base':raw}
            for op in DIRECT:
                t=row[op]
                if op=='readout':
                    trial,ids=head_gradient(raw,f,y)
                    assert t['ids']==ids
                else:
                    trial=edit(raw,'local'if op=='local'else 'cross',t['choices'])
                assert sha(trial)==t['digest']
                assert t['words']==int(sum(params(raw)!=params(trial)))<=4
                bodies[op]=trial
            prepared[name][head]=bodies
    return prepared


def state(a,b):
    assert np.array_equal(a[:,18:22],b[:,18:22])
    d=abs(a-b)
    return dict(mean_shift=float(d[:,:4].mean()),terminal_shift=float(d[:,4:8].mean()),
                events_shift=float(d[:,22:26].mean()),max_mass=float(a[:,26].max()),
                min_probability=float(a[:,27].min()))


def all_fit(primary,probe,n):
    return dict(ce=(primary['ce']*(N-n)+probe['ce']*n)/N,hits=primary['hits']+probe['hits'])


def evaluate(exe,plan,models,x,y):
    results={};pred={};mechanism={}
    for i,name in enumerate(TAGS):
        results[name]={}
        p=plan['plans'][name]
        runs={}
        for head in HEADS:
            row=models[name][head]
            tests={}
            for key,trial in row.items():
                if sha(trial)not in runs:runs[sha(trial)]=run(exe,trial,x)
                a=runs[sha(trial)]
                z=a[:,8:18]
                pred[name,head,key]=z
                if key=='base':base=a
                item=delta(z,base[:,8:18],y)
                item['state']=state(a,base)
                item['all_fit']=all_fit(item,p[head][key],plan['n'])
                tests[key]=item
            results[name][head]=tests
            if head=='newton':
                target=metadata()[str(i)+'_newton']
                got=tests['base']['all_fit']
                assert got['hits']==target['hits'] and abs(got['ce']-target['ce'])<1e-12
            else:original=base
            assert np.array_equal(base[:,:8],original[:,:8])
            print(name,head,[(k,v['hits'],v['win'],v['loss'],round(v['dce'],8))for k,v in tests.items()],flush=True)
        mechanism[name]={}
        for mode in MODES:
            a=run(exe,models[name]['original']['base'],x,mode)
            check_state=state(a,original)
            if mode=='same':assert np.array_equal(a,original)
            tests={'state':check_state}
            for head in HEADS:
                z=logits(a[:,:8],readout(models[name][head]['base']))
                pred[name,head,mode]=z
                tests[head]=delta(z,pred[name,head,'base'],y)
            print(name,mode,[(h,tests[h]['hits'],round(tests[h]['dce'],7))for h in HEADS],
                  [round(check_state[j],9)for j in ('mean_shift','terminal_shift','events_shift')],flush=True)
            mechanism[name][mode]=tests
        assert pair(i)=={head:models[name][head]['base']for head in HEADS}
    pairs={}
    for head in HEADS:
        gap={}
        a0=pred[TAGS[0],head,'base']
        b0=pred[TAGS[1],head,'base']
        for op in ('base',)+DIRECT+MODES:
            a=pred[TAGS[0],head,op];b=pred[TAGS[1],head,op]
            d=delta(b,a,y)
            # Changes in the two frontends' gap at their respective frozen heads.
            difference=(losses(b,y)-losses(a,y))-(losses(b0,y)-losses(a0,y))
            flip=((b.argmax(1)==y).astype(int)-(a.argmax(1)==y).astype(int))
            flip-=((b0.argmax(1)==y).astype(int)-(a0.argmax(1)==y).astype(int))
            d['gap_ce_change']=float(difference.mean())
            d['gap_hits_change']=int(sum(flip))
            d['gap_hits']=d['win']-d['loss']
            gap[op]=d
        pairs[head]=gap
        print('gaps',head,[(k,r['gap_hits'],round(r['dce'],6))for k,r in gap.items()],flush=True)
    swaps={}
    for name in TAGS:
        swaps[name]=delta(pred[name,'newton','base'],pred[name,'original','base'],y)
    return dict(results=results,mechanism=mechanism,gaps=pairs,head_swap=swaps)


if __name__=='__main__':
    plan,px,py=proven()
    with build()as exe:
        candidates=prepare(exe,plan,px,py)
        x,y,h=sample(False)
        assert len(x)==N-len(px)
        report=evaluate(exe,plan,candidates,x,y)
    report.update(plan=FROZEN,n=len(y),ids=h)
    save('diagnostic.json',report)
