"""Rebuild fixed queue without target classes, then evaluate two independent traces."""
from collections import Counter
from pathlib import Path
import hashlib,struct,json,csv,sys,io

HERE=Path(__file__).resolve().parent
OLD=HERE.parent/'retention'
DIGEST='1aee76a47961cc4ee356e73f2af62c1f19236e447b8ac8614b0662cf32b28b81'
INDEPENDENT='b0ad12a347876b113f5f64bc3d06dd01bf3a2eb7b3d9ad6f82270c6840ce87cf'
def checksum(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()
def verify():
    assert checksum(OLD/'MANIFEST.sha256')==DIGEST
    assert checksum(HERE/'second.txt')==INDEPENDENT
    for folder,name in ((OLD,'MANIFEST.sha256'),(HERE,'before.sha256')):
        for line in (folder/name).read_text().splitlines():
            hexid,filename=line.split()
            assert checksum(folder/filename)==hexid,filename

def route(labels):
    rows=list(struct.iter_unpack('>HBB',(OLD/'incumbent.bin').read_bytes()))
    assert sorted(k for k,z,w in rows)==list(range(5498))
    capacity={i:2 if label in ('where_are_you_from','user_name')else 3 for i,label in enumerate(labels)}
    aut=set()
    queue=[]
    for k in sorted(range(5498),key=lambda i:rows[i][0]):
        rank,z,w=rows[k]
        assert z<150 and w<150
        if rank<1220 and capacity[z]:
            aut.add(k)
            capacity[z]-=1
        elif len(queue)<549:
            queue.append(k)
    assert len(aut)==394 and len(queue)==549
    return aut,queue,rows
def answers(path,queue,labels):
    accept={}
    order=sorted(queue)
    for line in path.read_text().splitlines():
        index,reason=line.split()
        assert 1<=int(index)<=549 and reason in labels
        pos=order[int(index)-1]
        assert pos not in accept
        accept[pos]=labels.index(reason)
    return accept
def trace():
    verify()
    labels=sorted(k.split('\t')[0]for k in (OLD/'semantics.tsv').read_text().splitlines())
    assert len(set(labels))==len(labels)==150
    auto,queue,rows=route(labels)
    responses=[answers(path,queue,labels)for path in (OLD/'answers.txt',HERE/'second.txt')]
    # Only after constructing both traces is the scoring target loaded.
    truth=[a for a,b,c in struct.iter_unpack('BBB',(OLD/'observations.bin').read_bytes())]
    assert len(truth)==5498 and all(k<=150 for k in truth)
    return labels,auto,queue,rows,responses,truth
def evaluate():
    labels,auto,queue,rows,(first,second),t=trace()
    n=Counter(t)
    assert n[150]==1000 and all(n[j] in (29,30)for j in range(150))
    paid=set(queue)
    count=lambda group:Counter(t[i]for i in group)
    fixed=count(auto)
    target=752-fixed[150]
    def metrics(name,yes):
        denials=paid-yes.keys()
        blocked=auto|denials
        hist=count(blocked)
        breaches={labels[j]:hist[j] for j in range(150) if hist[j]>n[j]//10}
        wrong=Counter(labels[t[i]]for i in denials if t[i]<150)
        missed=n[150]-hist[150]
        snapshot=dict(queries=len(paid),accept=len(yes),exact=sum(reason==t[i]for i,reason in yes.items()),
            missed=missed,old_false=len(blocked)-hist[150],violations=breaches,
            z_lost=sum(rows[i][1]==t[i] for i in blocked),w_lost=sum(rows[i][2]==t[i] for i in blocked),
            paid_old_denied=dict(wrong),paid_unknown_admitted=sum(t[i]==150 for i in yes),
            worst=max(hist[j]/n[j]for j in range(150)),empirical_pass=missed<=248 and not breaches)
        if name=='first':
            old=next(r for r in json.loads((OLD/'results.json').read_text())['policies']if r['policy']=='llm')
            assert (old['known_false'],old['missed'],old['violating_counts'])==(snapshot['old_false'],snapshot['missed'],snapshot['violations'])
        return snapshot
    def prefixes(accept):
        got=0
        known=fixed.copy()
        need=None
        violation=None
        first_breach=[]
        for cost,i in enumerate(queue,1):
            if i not in accept:
                v=t[i]
                if v==150:
                    got+=1
                else:
                    known[v]+=1
                    if violation is None and known[v]>n[v]//10:
                        violation=cost
                        first_breach.append(labels[v])
            if need is None and got>=target:
                need=cost
        return dict(min_queries_unknown_only=need,first_violation=violation,violator=first_breach,
                    feasible_fixed_trace=need is not None and (violation is None or need<violation))
    def agreement(ids):
        a=set(first)&ids;b=set(second)&ids
        return dict(both_admit=len(a&b),first_only_admit=len(a-b),second_only_admit=len(b-a),
                    both_deny=len(ids-(a|b)),different_reasons=sum(first[i]!=second[i]for i in a&b))
    oos={i for i in paid if t[i]==150}
    positives=paid-oos
    truth_oracle={i:t[i]for i in positives}
    report=dict(first=metrics('first',first),second=metrics('second',second),
                agreement=dict(known=agreement(positives),unknown=agreement(oos)),
                automatic_unknown=fixed[150],unknown_needed=target,unknown_queue=len(oos),
                minimum_purity=target/len(queue),max_unknown_admitted=len(oos)-target,
                minimum_paid_recall=target/len(oos),two_trace_queries=2*len(queue),
                fixed_prefixes={k:prefixes(v)for k,v in (('first',first),('second',second),('oracle',truth_oracle))})
    out=io.StringIO()
    writer=csv.writer(out,lineterminator='\n')
    writer.writerow('class n max_denied auto paid both_deny first_only_deny second_only_deny both_keep first_denied second_denied'.split())
    for j,label in enumerate(labels+['oos']):
        ids={i for i in paid if t[i]==j}
        table=agreement(ids)
        writer.writerow([label,n[j],n[j]//10 if j<150 else '',fixed[j],len(ids),table['both_deny'],
            table['second_only_admit'],table['first_only_admit'],table['both_admit'],
            fixed[j]+len(ids-first.keys()),fixed[j]+len(ids-second.keys())])
    return {'paired.json':json.dumps(report,sort_keys=True,indent=2)+'\n','paired.csv':out.getvalue()}

if __name__=='__main__':
    records=evaluate()
    for file,content in records.items():
        path=HERE/file
        if '--init' in sys.argv and not path.exists():
            path.write_text(content)
        else:
            assert path.read_text()==content
    print(records['paired.json'])
