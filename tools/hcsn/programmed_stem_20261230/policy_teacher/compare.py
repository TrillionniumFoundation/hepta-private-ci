"""Only this score stage needs actual classes. All weights, controls and logs already sealed."""
from collections import Counter
from itertools import combinations
import sys,json
from world import ROOT,digest,dump,cohorts,channel,threshold,check
from policy import replay,compiled,known,run,logdata,diff
from teach import load
def add(dest,src,z=1):
    for k,v in src.items():dest[k]=dest.get(k,0)+z*v
def units(z):
    d=dict(certified=int(z['pred'] is not None),calls=z['calls'],repeats=z['repeats'],
           corrected=z['corrected'],early=int(z['left']>0),total=1)
    for j in range(1,7):
        d['call%d'%j]=int(z['calls']>=j)
        d['cert%d'%j]=int(z['calls']==j and d['certified'])
    return d
def pair(a,b):
    return dict(gain=int(b['pred'] is None and a['pred'] is not None),
                loss=int(b['pred'] is not None and a['pred'] is None),
                call_delta=a['calls']-b['calls'],different=int(a['path']!=b['path']))
def scores(data,table,ref=None):
    sample,expect={},{}
    for (x,err),n in Counter(data).items():
        z=table[x,err]
        add(sample,units(z) if ref is None else pair(z,ref[x,err]),n)
    h=Counter(x for x,e in data)
    for (x,err),z in table.items():
        p=4 if abs(x-7)>=4 else 1
        n=h[x]*(p if err else 6*(8-p))
        add(expect,units(z) if ref is None else pair(z,ref[x,err]),n)
    return dict(sample=sample,expected_x48=expect)
def collect(s,d):
    for k,measure in d.items():
        for v,counts in measure.items():add(s.setdefault(k,{}).setdefault(v,{}),counts)
def wrong_example(words):
    n=bad=case=0
    for x in range(16):
        for faults in combinations(range(1,7),2):
            def ask(t):
                nonlocal j
                j+=1
                return int((x<=t)^(j in faults))
            j=0
            z=run(words,ask)
            n+=1
            if z['pred'] is not None and z['pred']!=x:
                bad+=1
                if not case:case=dict(x=x,wrong_steps=faults,pred=z['pred'],path=z['path'])
    return dict(pairs=n,incorrect_accepted=bad,example=case)
def score(path,out):
    check()
    def read(n):return json.loads((out/n).read_bytes())
    freeze=read('FREEZE.json')
    for n,h in freeze.items():assert digest(((ROOT if n=='LOCK.json' else out)/n).read_bytes())==h
    plans=[read('G%d.json'%i) for i in range(5)]
    banks=read('BANKS.json')
    hist=read('LOGS.json')
    rows=cohorts(path)
    decoded=[load(b) for b in banks]
    for i,words in enumerate(decoded):
        assert plans[i]['bank_sha']==banks[i]['sha256']
        assert plans[i]['policies']['adaptive']['words']==words
        if i<4:assert logdata(words,channel(rows[i]))==hist[i]
    fixed=['uniform','shape','informed','pilot']
    report,agg,paired=[],{},{}
    for i in range(1,5):
        yr=rows[i]
        g=plans[i]
        tables={k:replay(p['words']) for k,p in g['policies'].items()}
        tables['guard']=replay(decoded[g['retained']])
        main=tables['adaptive']=replay(decoded[i])
        h=Counter(x for x,e in yr)
        oracle=compiled(known([h[j] for j in range(16)]))
        tables['oracle']=replay(oracle['words'])
        result={k:scores(yr,t) for k,t in tables.items()}
        assert all(result['oracle']['expected_x48']['certified']>=v['expected_x48']['certified'] for v in result.values())
        versus={k:scores(yr,main,t) for k,t in tables.items()}
        collect(agg,result)
        collect(paired,versus)
        past={str(j):scores(rows[j],main,replay(decoded[j])) for j in range(i)}
        # Directly restore each old policy and re-run it, preserving the full answer and call trace.
        for j in range(i):
            assert replay(load(banks[j]))==replay(plans[j]['policies']['adaptive']['words'])
        old=decoded[i-1]
        new=decoded[i]
        shared=sorted(set(k for k,w in enumerate(new) if w and not w&16384)&
                      set(k for k,w in enumerate(old) if w and not w&16384))
        shift=dict(both_internal=len(shared),repeat_switch=sum(bool((new[k]^old[k])&256) for k in shared),
                   fresh_changed=sum(bool((new[k]^old[k])&15) for k in shared),
                   repeat_option_changed=sum(bool((new[k]^old[k])&240) for k in shared))
        replay_guard=diff(old,new)
        for x in range(16):
            assert tables['never_repeat'][x,0]['pred'] is None
        report.append(dict(index=i,n=len(yr),scores=result,pairs=versus,prior_cohorts=past,pointwise=replay_guard,
                           shadow=g['retained'],policy_changes=shift))
    best={key:max(agg[k][key]['certified'] for k in fixed) for key in ('sample','expected_x48')}
    win=all(agg['adaptive'][key]['certified']>v for key,v in best.items())
    bad=decoded[-1].copy()
    bad[1]^=8192
    try:run(bad,threshold(1,0))
    except ValueError:pass
    else:raise AssertionError('false release')
    r=dict(by_batch=report,aggregate=agg,paired=paired,best_fixed=best,strict_win=win,training_n=[len(a) for a in rows[:4]],
           folds=[len(a) for a in rows],two_lie=wrong_example(decoded[-1]),invalid_release_rejected=True)
    dump(out/'RESULTS.json',r)
    return r
if __name__=='__main__':
    r=score(sys.argv[1],ROOT)
    print('folds',r['folds'],'strict win',r['strict_win'])
    for k,d in r['aggregate'].items():
        print(k,[(v['certified'],v['calls'],v['repeats']) for v in d.values()])
