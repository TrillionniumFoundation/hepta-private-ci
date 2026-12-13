"""Recompute all endpoint counts and the compact public numerical fixture."""
from feed import *
from rules import *
import io

COLUMNS = ['auto','r9_z','r9_both','all150','llm','reject_all_paid','oracle']

def integrity():
    for filename in ('responses.sha256','fixed.sha256'):
        for row in (HERE/filename).read_text().splitlines():
            digest,path = row.split()
            assert sha((HERE/path).read_bytes())==digest, path

def answers(path,vocab):
    items={}
    for row in Path(path).read_text().splitlines():
        key,word=row.split()
        j=int(key)
        assert 1<=j<=COST and j not in items and word in vocab
        items[j]=word
    return items

def score(labels,z,w,route,accept,output):
    gold=Counter(labels)
    assert gold['oos']==1000 and len(gold)==151
    assert all(count==(29 if k in PARTIAL else 30) for k,count in gold.items() if k!='oos')
    assert sum(q==2 for q in route)==COST
    stats=[]
    byclass={}
    for k,col in enumerate(COLUMNS):
        rejected=[i for i,q in enumerate(route) if q==1 or (q==2 and not accept[i][k])]
        dist=Counter(labels[i]for i in rejected)
        known={key:dist[key]for key in gold if key!='oos'}
        breaches={key:count for key,count in sorted(known.items()) if 10*count>gold[key]}
        missed=gold['oos']-dist['oos']
        lost=lambda pred:sum(labels[i]==pred[i] for i in rejected)
        stats.append(dict(policy=col,queries=(0 if col in ('auto','reject_all_paid') else COST),
                          unknown_blocked=dist['oos'],missed=missed,known_false=sum(known.values()),
                          z_loss=lost(z),w_loss=lost(w),worst=max(known[k]/gold[k] for k in known),
                          violations=len(breaches),violating_counts=breaches,
                          goal=not breaches and missed<=248))
        byclass[col]=dist
    data=io.StringIO()
    t=csv.writer(data,lineterminator='\n')
    t.writerow(['label','count','paid']+COLUMNS)
    pp=Counter(labels[i]for i,q in enumerate(route)if q==2)
    for label in sorted(gold):
        t.writerow([label,gold[label],pp[label]]+[byclass[c][label]for c in COLUMNS])
    output['classes.csv']=data.getvalue()
    return stats

def run(repo,write=False):
    integrity()
    vocab=vocabulary(repo)
    assert sorted(PATTERNS)==vocab
    stream=unpack(vocab)
    _,z,w=zip(*stream)
    route=actions(stream)
    record=answers(HERE/'answers.txt',vocab)
    outcomes={}
    rationale={}
    output={}
    for j,(i,s,pred) in enumerate(queue(repo),1):
        keep=policies(s,*pred)
        outcomes[i]=[True]+keep+[j in record,False]
        rationale[i]=record.get(j,'')
    assert len(outcomes)==COST
    # Grading begins here. Neither route nor purchased predictions see target labels.
    raw=read(repo,'test',True)
    texts,labels=zip(*raw)
    audit=bytearray()
    for i,t in enumerate(labels):
        decisions=outcomes.get(i,[])
        if i in outcomes:
            decisions.append(t!='oos')
        audit.extend([vocab.index(t) if t!='oos' else 150,
                      sum((1<<k)*int(value)for k,value in enumerate(decisions[1:5])),
                      vocab.index(rationale[i])if rationale.get(i)else 255])
    output['observations.bin']=bytes(audit)
    stats=score(labels,z,w,route,outcomes,output)
    valid=read(repo,'val',True)
    extra=read(repo,'extra',True)
    side={
        'valid_known':sum(t!='oos'for s,t in valid),
        'valid_match_correct':sum(bool(hits(s,[t]))for s,t in valid if t!='oos'),
        'valid_match_any':sum(bool(hits(s,PATTERNS))for s,t in valid if t!='oos'),
        'valid_oos':sum(t=='oos'for s,t in valid),
        'valid_oos_match':sum(bool(hits(s,PATTERNS))for s,t in valid if t=='oos'),
        'extra_unknown':len(extra),
        'extra_unknown_match':sum(bool(hits(s,PATTERNS))for s,t in extra),
        'paid_known':sum(labels[i]!='oos'for i in outcomes),
        'paid_unknown':sum(labels[i]=='oos'for i in outcomes),
        'explanations':len(record),
        'exact_explanations':sum(labels[i]==r for i,r in rationale.items()),
    }
    results=json.dumps(dict(policies=stats,diagnostics=side),indent=2,sort_keys=True)+'\n'
    output['results.json']=results
    for k,data in output.items():
        path=HERE/k
        if isinstance(data,str):
            data=data.encode()
        if write and not path.exists():
            path.write_bytes(data)
        else:
            assert path.read_bytes()==data,k
    print(results)
if __name__=='__main__':
    run(sys.argv[1],'--init' in sys.argv)
