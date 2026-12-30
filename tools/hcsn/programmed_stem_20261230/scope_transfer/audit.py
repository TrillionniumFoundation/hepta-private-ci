"""After-lock analysis. No fitted model or predictions are emitted by hindsight bounds."""
from collections import Counter,defaultdict
import argparse
from pathlib import Path
from evaluate import HERE, read, prepare, Machine, LABELS, dump, seal, json, digest, run
from field import N,E,C

def bounds(data,with_word):
    train=defaultdict(Counter)
    dev=defaultdict(Counter)
    old={}
    same_forms=Counter()
    for key,obs in (('train',train),('dev',dev)):
        for (s,mode,y),label in data[key]:
            state=(s['kind'],mode,s['flip'])+((s['word'],) if with_word else ())
            if state in old:assert old[state]==y
            old[state]=y
            obs[state][label]+=1
            if key=='dev' and state in train:same_forms[label,y]+=1
    cells=sorted(set(dev)|set(train))
    all_count=0
    strict=0
    keep_good=0
    unavoidable=0
    held=0
    paired=0
    mixed=0
    # delta is net change in number of train errors. Values are counts only.
    dp={0:0}
    for state in cells:
        parent=old[state]
        t=train[state]
        d=dev[state]
        mixed+=int(len(d)>1)
        ceiling=max(d.values(),default=0)
        all_count+=ceiling
        strict+=d[parent] if t else ceiling
        keep_good+=d[parent] if t[parent] else ceiling
        unavoidable+=sum(d.values())-ceiling
        held+=d[parent]
        if t:paired+=sum(d.values())
        new={}
        for dy,hits in dp.items():
            for cl in (N,E,C):
                cost=dy+t[parent]-t[cl]
                new[cost]=max(new.get(cost,0),hits+d[cl])
        dp=new
    def at(m):return max(v for k,v in dp.items() if k<=m)
    curve={str(m):at(m) for m in (0,1,2,4,8,16)}
    assert held<=strict<=keep_good<=at(0)<=all_count
    assert max(dp.values())==all_count and held==47
    return dict(shared_dev_examples=paired,dev_hits_locked_on_shared=sum(v for (a,b),v in same_forms.items() if a==b),
        parent_hits=held,dev_oracle_keep_all_train_predictions=strict,
        dev_oracle_keep_each_train_success=keep_good,dev_oracle_relax_net_train_errors_by=curve,
        dev_oracle_free=all_count,dev_mixed_keys=mixed,
        unavoidable_dev_errors=unavoidable,minimum_net_train_error_change_for_maximum=min(k for k,v in dp.items() if v==all_count))

def main(path):
    assert (HERE/'LOCK.json').read_bytes()==dump(seal())
    m=Machine(json.loads((HERE/'FIELD.json').read_bytes()))
    data={}
    stats={}
    raw={}
    for split in ('train','dev'):
        saved=json.loads((HERE/(split.upper()+'.json')).read_bytes())
        assert dump(run(path,split))==dump(saved)
        raw[split]=saved
        rows,_=read(path,split)
        samples=prepare(rows,m)
        z=list(zip(samples,[LABELS.index(r['label']) for r in rows],strict=True))
        data[split]=z
        k={}
        # Which semantic classes absorb actual positive and negative labels as neutral?
        for (s,mode,y),label in z:
            r=k.setdefault(s['kind'],dict(n=0,correct=0,false_neutral=[0,0,0],actual=[0,0,0]))
            r['n']+=1
            r['actual'][label]+=1
            r['correct']+=int(label==y)
            if label!=y and y==N:r['false_neutral'][label]+=1
        stats[split]=k
    out={a:bounds(data,w) for a,w in [('state_only',False),('state_with_form',True)]}
    for name,r in out.items():
        assert raw['dev']['oracle'][name]['exact_oracle']==r['dev_oracle_free']
        assert raw['dev']['oracle'][name]['mixed']==r['dev_mixed_keys']
    print(dump(dict(oracle=out,by_kind=stats,validated_splits=list(data),lock=digest(dump(seal())))).decode(),end='')

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('data',type=Path)
    main(ap.parse_args().data)
