"""Independently rescore every decision from labels and six unrounded Q24 columns."""
import json
from window import HERE,PLAN,Q,sha,canonical,unpack,counts
from panel import Online,replay,FIXED,CHEAP,ALL,SIZES,obj,panel

def nearest(n,d):return (2*n+d)//(2*d)

def exact(p,k):
    loss=k*(Q-p)**2+(4-k)*p*p
    return (1<<32)-nearest(loss<<32,4*Q*Q)

def independent(rows,labels):
    # Compute scores by column first, but limit all score queries to strict prefixes.
    columns=[[exact(row[i],s) for row,s in zip(rows,labels)] for i in range(6)]
    result=[]
    direct=[]
    for i,row in enumerate(rows):
        def ema(width):
            value=Q//2
            for k in labels[:i]:value=nearest(value*(width-1)+(Q//4)*k,width)
            return value
        fast=ema(2)
        slow=ema(8)
        previous=(Q//4)*labels[i-1] if i else Q//2
        physical=1+labels[i-1] if i else 0
        pause=physical if not i or direct[-1]>=columns[0][i-1] else 0
        totals=[sum(c[:i]) for c in columns]
        candidate=totals.index(max(totals))
        if max(totals)<=totals[0]+(1<<29):candidate=0
        routes=[physical,pause,candidate]
        guesses=row+[Q//2,previous,fast,slow,nearest(fast+slow,2)]+[row[j] for j in routes]
        reward=[exact(p,labels[i]) for p in guesses]
        direct.append(reward[ALL.index('direct')])
        result.append([guesses,routes,labels[i],reward])
    return result

def check():
    if not __debug__:raise ValueError('assertions required')
    hia=obj('../o/NATIVE.json')
    active=obj('PANEL.json')
    assert active=={size:panel(size) for size in SIZES}
    assert len({obj(k+'.json')['inputs'] for k in SIZES})==1
    confirmed=0
    paths=0
    rows=[]
    for size in SIZES:
        scan=obj(size+'.json')
        ref=obj('../r/'+size+'.json')
        prior=json.loads(ref['rows'][0]['record'])
        assert scan['calibration_frames']==3
        assert scan['weights'][0]==[prior['weights'],prior['heads']]
        assert scan['weights'][1:]==[[x['weights_sha256'],x['seven_heads_sha256']] for x in ref['bank']]
        assert scan['hia']==hia['artifact']
        n=obj('../r/RUNS.json')[size]['trial']['numerical']
        assert scan['tensors']==n['tensors'] and scan['numel']==n['numel']
        for i,raw in enumerate(unpack()):
            ys=counts(raw)
            phys=scan['all_scores'][128*i:128*(i+1)]
            original=replay(phys,ys)
            other=independent(phys,ys)
            assert original==other
            summary=active[size]['site'][i]
            assert summary['selected_trace']==sha(canonical(other))
            for j,k in enumerate(ALL):
                assert summary['totals_q32'][k]==sum(r[3][j] for r in other)
            # Every origin: alter the current result and truncate immediately.
            # The just-issued forecast and route must not change.
            for j in range(128):
                ys2=ys[:j]+[(ys[j]+1)%5]
                altered=replay(phys[:j+1],ys2)
                assert altered[:-1]==other[:j] and altered[-1][:2]==other[j][:2]
                confirmed+=1
            paths+=len(phys)*len(ALL)
            rows.append(dict(size=size,station=i+1,mean=summary['mean']['cumulative'],
                        delta_vs_parent=summary['cumulative_delta']['parent'],
                        delta_vs_dual=summary['cumulative_delta']['dual'],
                        best_cheap=summary['best_cheap'],
                        delta_vs_best_cheap=summary['cumulative_delta'][summary['best_cheap']],
                        blocks=summary['both_blocks_won'],passed=summary['site_pass']))
    o=Online()
    try:o.observe(1)
    except ValueError:pass
    else:raise AssertionError('missing forecast accepted')
    o.issue([Q//2]*6)
    try:o.issue([Q//2]*6)
    except ValueError:pass
    else:raise AssertionError('missing observation accepted')
    return dict(plan=PLAN,shared_backbone_frames=confirmed,independently_rescored_values=paths,
        future_perturbations=confirmed,refused_orderings=2,sites=rows,
        passing_sizes=[k for k in SIZES if active[k]['passed']],autonomous_adoption=False)

if __name__=='__main__':print(json.dumps(check(),sort_keys=True,indent=2))
