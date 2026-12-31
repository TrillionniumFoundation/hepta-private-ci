"""Separate scoring of frozen visible outputs. No calibration from the reference."""
import hashlib,sys,json
from collections import Counter,defaultdict
from pathlib import Path
from fractions import Fraction
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import visible_select as v
TRAIN_KEY='ff4c5d32025e337c4d5e4b34b4594082a73eed8a7038f807a8c14acdd0844c28'
def verify():
    lock=(HERE/'LOCK').read_bytes()
    v.need(hashlib.sha256(lock).hexdigest()=='e239f83e4b85babf8aa0cd97ffb02e5bbae5c95faa969c7979d7b709fb971914')
    for line in lock.decode().splitlines():
        h,f=line.split()
        v.need(hashlib.sha256((HERE/f).read_bytes()).hexdigest()==h)
def rate(a,b):return a/b if b else None
def derive(r):
    r=dict(r)
    n=r['n'];a=r['accepted'];h=r['correct'];w=a-h
    r.update(errors=w,declined=n-a,coverage=rate(a,n),selected_accuracy=rate(h,a),
        unconditional_hit=rate(h,n),unconditional_mistake=rate(w,n),
        retention_of_g6_correct=rate(r['g6_kept'],r['g6_correct']),
        utility_cost_one=(h-w)/n,utility_cost_four=(h-4*w)/n,
        fully_accepted_accuracy=rate(r['full_hit'],r['fully_accepted']))
    v.need(h==r['g6_kept']+r['g6_repaired'])
    v.need(r['g6_correct']==r['g6_kept']+r['g6_correct_refused']+r['g6_correct_spoiled'])
    v.need(r['accepted']+r['declined']==n)
    v.need(r['seed_correct']==r['seed_kept']+r['seed_correct_refused']+r['seed_correct_spoiled'])
    return dict(r)
def calc(ranking,n):
    out={}
    for name,groups in ranking.items():
        vals={}
        for pct in [10,25,50]:
            remaining=quota=n*pct//100
            count=Fraction()
            for score,(m,h) in sorted(groups.items(),reverse=True):
                use=min(remaining,m)
                count+=Fraction(use*h,m)
                remaining-=use
                if not remaining:break
            v.need(not remaining)
            vals[str(pct)]=dict(k=quota,expected_hits=float(count),
                     exact=str(count),precision=float(count/quota),overall=float(count/n))
        out[name]=vals
    return out
def score(rec,truth):
    info=defaultdict(Counter);table=defaultdict(lambda:defaultdict(lambda:[0,0,0]))
    ranks=defaultdict(lambda:defaultdict(lambda:[0,0]))
    duplicates=Counter();singletons=Counter()
    for index,ep in rec:
        gold=truth[index];v.need(len(ep)==len(gold))
        ok=Counter();shown=Counter()
        for i,((stamp,arms,r,tie,picks),u) in enumerate(zip(ep,gold)):
            z=frozenset(map(tuple,u))
            old=arms['g6'];oldright=bool(old)and z==old
            seed=arms['seed'];seedright=bool(seed)and seed==z
            if old:
                for k,a in r.items():
                    ranks[k][a][0]+=1;ranks[k][a][1]+=oldright
            for name,p in picks.items():
                accept=bool(p);hit=accept and p==z
                c=info[name]
                c['n']+=1;c['accepted']+=accept;c['correct']+=hit
                for baseline,exact in [('g6',oldright),('seed',seedright)]:
                    c[baseline+'_correct']+=exact
                    c[baseline+'_kept']+=hit and exact
                    c[baseline+'_correct_refused']+=exact and not accept
                    c[baseline+'_correct_spoiled']+=exact and accept and not hit
                    c[baseline+'_repaired']+=hit and not exact
                c['accepted_after_first']+=accept and i>0
                c['correct_after_first']+=hit and i>0
                ok[name]+=hit;shown[name]+=accept
                a=table[name][stamp]
                a[0]+=1;a[1]+=accept;a[2]+=hit
        for k in ok:
            info[k]['dialogues']+=1
            info[k]['fully_accepted']+=shown[k]==len(ep)
            info[k]['full_hit']+=ok[k]==len(ep)
    ratios={k:derive(v)for k,v in info.items()}
    for k,vv in table.items():
        x=[h/a for n,a,h in vv.values()if a]
        ratios[k]['tables_ans']=len(x)
        ratios[k]['macrosel_on_answered_tables']=rate(sum(x),len(x))
        ratios[k]['macro_unconditional_hit']=sum(h/n for n,a,h in vv.values())/len(vv)
    n=ratios['direct/g6']['n']
    pair={}
    for alt in ['direct/g6','agree/six','agree/all_controls','q25/single','q25/votes','q25/order']:
        r={}
        for price in [1,4]:
            w=Counter()
            for x,(n1,m1,k1)in table['q25/main'].items():
                n2,m2,k2=table[alt][x]
                v.need(n1==n2)
                diff=(k1-price*(m1-k1))-(k2-price*(m2-k2))
                w['win'if diff>0 else 'loss'if diff<0 else 'tie']+=1
            r['cost'+str(price)]={name:w[name]for name in ['win','tie','loss']}
        pair[alt]=r
    return dict(turns=n,tables=len(table['q25/main']),actual=ratios,diagnostic_equal_quota=calc(ranks,n),
                main25_table_utility_vs=pair)
def prepare(z,cut):
    for rec in z:
        out={}
        for index,ep in rec:
            act=list(v.actions(ep,cut));v.need(len(act)==len(ep))
            # Earlier outputs must remain identical without any of the subsequent scores.
            for end in range(1,len(ep)):
                v.need(list(v.actions(ep[:end],cut))==act[:end])
            out[index]=[(stamp,arms,rank,tie,pick) for (stamp,arms,agreement,rank,tie),pick in zip(ep,act)]
        yield out
def run(inp,panel,key):
    verify()
    z=v.prepare(inp,panel)
    cut=v.thresholds(z[0])
    A,B=list(prepare(z,cut))
    ta={e[0][0]for e in A.values()};tb={e[0][0]for e in B.values()}
    v.need(len(ta)==len(tb)==346 and not ta&tb and not A.keys()&B.keys())
    # First reference read, after both complete batches were generated.
    truth=v.corpus(key,TRAIN_KEY)
    v.need(len(truth)==len(A)+len(B)==4257)
    a,b=score(A.items(),truth),score(B.items(),truth)
    v.need(a['turns']+b['turns']==12276)
    v.need(a['actual']['direct/g6']['correct']+b['actual']['direct/g6']['correct']==5167)
    v.need(a['actual']['direct/seed']['correct']+b['actual']['direct/seed']['correct']==5033)
    return dict(scope='SQA training, split by table for this presentation gate only',disjoint_table_count=692,
          fixed_primary='q25/main',training_calibration='input-only quantile on A',A=a,B=b)
if __name__=='__main__':
    print(json.dumps(run(*sys.argv[1:4]),sort_keys=True,separators=(',',':'),allow_nan=False))
