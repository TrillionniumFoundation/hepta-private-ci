"""Second numerical implementation using the reference router and separate aggregate checks."""
from pathlib import Path
import csv,json,sys,hashlib
from collections import Counter
from rank_bound import check
HERE=Path(__file__).resolve().parent
R=HERE.parent/'retention'
sys.path.insert(0,str(R))
from verify import batches

def integrity():
    for name in ('before.sha256','active.sha256'):
        for row in (HERE/name).read_text().splitlines():
            digest,path=row.split()
            assert hashlib.sha256((HERE/path).read_bytes()).hexdigest()==digest

def audit_paired():
    report=json.loads((HERE/'paired.json').read_text())
    cs,names,rank,obs,auto,paid=batches(R)
    labels=dict(enumerate(names))
    a={paid[int(j)-1]:k for j,k in (s.split()for s in (R/'answers.txt').read_text().splitlines())}
    b={paid[int(j)-1]:k for j,k in (s.split()for s in (HERE/'second.txt').read_text().splitlines())}
    gold={i:labels[t] for i,(t,_,_)in enumerate(obs)}
    truth=Counter(gold.values())
    columns=list(csv.DictReader((HERE/'paired.csv').read_text().splitlines()))
    for row in columns:
        k=row['class']
        fixed=sum(gold[i]==k for i in auto)
        both=sum(gold[i]==k and i not in a and i not in b for i in paid)
        assert int(row['auto'])==fixed and int(row['both_deny'])==both
        assert int(row['first_denied'])==fixed+sum(gold[i]==k and i not in a for i in paid)
        assert int(row['second_denied'])==fixed+sum(gold[i]==k and i not in b for i in paid)
    order=sorted(paid,key=lambda i:rank[i][0])
    for variant,accept in [('first',a),('second',b),('oracle',{i:gold[i]for i in paid if gold[i]!='oos'})]:
        prefix=report['fixed_prefixes'][variant]
        first_bad=None
        first_enough=None
        for t in range(len(order)+1):
            denied=auto|(set(order[:t])-accept.keys())
            err=Counter(gold[i]for i in denied)
            if first_bad is None and any(k!='oos'and 10*n>truth[k]for k,n in err.items()):
                first_bad=t
            if first_enough is None and err['oos']>=752:
                first_enough=t
        assert prefix['first_violation']==first_bad and prefix['min_queries_unknown_only']==first_enough
        if variant!='oracle':
            q=report[variant]
            assert q['missed']==1000-err['oos'] and q['old_false']==len(denied)-err['oos']
            assert q['exact']==sum(gold[i]==k for i,k in accept.items())
            assert q['violations']=={k:n for k,n in err.items()if k!='oos' and 10*n>truth[k]}
    unavoidable=auto|(set(paid)-a.keys()-b.keys())
    unavoidable_errors=Counter(gold[i]for i in unavoidable)
    violations={k:n for k,n in unavoidable_errors.items()if k!='oos'and 10*n>truth[k]}
    assert violations=={'restaurant_reviews':4}
    print('consensus-preserving lower bound',violations)

def audit_active():
    data=json.loads((HERE/'active.json').read_text())
    t=list(csv.DictReader((HERE/'active.csv').read_text().splitlines()))
    old=[r for r in t if r['class']!='oos']
    oos=next(r for r in t if r['class']=='oos')
    assert len(t)==len({r['class']for r in t})==151
    assert Counter(int(r['n'])for r in old)=={10:15,20:135} and int(oos['n'])==1000
    p=list(csv.DictReader((HERE/'positions.csv').read_text().splitlines()))
    assert len(p)==549
    for mode,info in data['results'].items():
        q=[] if mode=='cold'else [int(row[mode])for row in p]
        assert len(set(q))==len(q)==info['charged_history']<=549 and all(0<=i<5500 for i in q)
        assert hashlib.sha256(','.join(map(str,q)).encode()).hexdigest()==info['positions_hash']
        assert len(q)==info['negative_train']+info['negative_fit']+info['purchased_known']
        assert info['new_queries']==0
        excess={r['class']:int(r[mode])for r in old if 10*int(r[mode])>int(r['n'])}
        miss=1000-int(oos[mode])
        assert excess==info['violations'] and miss==info['missed']==sum(info['missed_source'].values())
        assert info['old_false']==sum(int(r[mode])for r in old)
        assert info['worst']==max(int(r[mode])/int(r['n'])for r in old)
        assert info['pass_empirical']==(miss<=248 and not excess)
        print(mode,len(q),miss,len(excess),info['pass_empirical'])

if __name__=='__main__':
    integrity();audit_paired();check();audit_active()
