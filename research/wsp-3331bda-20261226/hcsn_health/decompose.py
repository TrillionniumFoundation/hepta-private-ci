"""Post-selection mechanism diagnostics, never selects an edit."""
from evaluate import *
import math


def shapley(f,g,W,y,groups):
    k=len(groups)
    assert sorted(sum(groups,[]))==list(range(8))
    cost={}
    for mask in range(1<<k):
        v=f.copy()
        for j,t in enumerate(groups):
            if mask&(1<<j):v[:,t]=g[:,t]
        cost[mask]=float(losses(logits(v,W),y).mean())
    marginal=[]
    for j in range(k):
        effect=0.
        for q in cost:
            if q&(1<<j):continue
            effect+=(cost[q]-cost[q|(1<<j)])/(k*math.comb(k-1,q.bit_count()))
        marginal.append(effect)
    gain=cost[0]-cost[(1<<k)-1]
    assert abs(gain-sum(marginal))<1e-12
    return marginal


def describe(f,g,W,y,rows):
    v=delta(logits(g,W),logits(f,W),y)
    tmp=dict(gain=-v['dce'],hits_change=v['win']-v['loss'],
             blocks=shapley(f,g,W,y,[[0,1,2,3],[4,5,6,7]]))
    if rows:tmp['rows']=shapley(f,g,W,y,[[j,j+4]for j in range(4)])
    return tmp


def analyze(exe,plan,report,x,y,probe):
    out={}
    for i,tag in enumerate(TAGS):
        models=pair(i)
        table={}
        f=run(exe,models['original'],x)[:,:8]
        for head in HEADS:
            item=plan['plans'][tag][head]['cross']
            edit_raw=edit(models[head],'cross',item['choices'])
            assert sha(edit_raw)==item['digest']
            g=run(exe,edit_raw,x)[:,:8]
            tests={k:describe(f,g,readout(m),y,True)for k,m in models.items()}
            expected=(plan['plans'][tag][head]['base']['ce']-item['ce']if probe
                      else -report['results'][tag][head]['cross']['dce'])
            assert abs(tests[head]['gain']-expected)<1e-12
            table['from_'+head]=tests
            print(tag,head,'P'if probe else'D',[(k,round(t['gain'],8),t['hits_change'])for k,t in tests.items()],
                  'rows',[round(a,7)for a in tests[head]['rows']],flush=True)
        if probe:
            for mode in MODES[1:]:
                g=run(exe,models['original'],x,mode)[:,:8]
                tests={k:describe(f,g,readout(m),y,False)for k,m in models.items()}
                table[mode]=tests
                print(tag,mode,[(k,[round(a,7)for a in t['blocks']])for k,t in tests.items()],flush=True)
        out[tag]=table
    return out


if __name__=='__main__':
    plan,x,y=proven()
    report=json.loads((HERE/'diagnostic.json').read_text())
    assert report['plan']==FROZEN
    with build()as exe:
        p=analyze(exe,plan,report,x,y,True)
        dx,dy,h=sample(False)
        assert h==report['ids']
        d=analyze(exe,plan,report,dx,dy,False)
    save('decomposition.json',dict(P=p,D=d,plan=FROZEN))
