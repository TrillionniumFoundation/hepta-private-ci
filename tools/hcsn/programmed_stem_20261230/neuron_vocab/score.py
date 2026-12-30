"""Scoring is imported only after the packet seals for all generations exist."""
from bridge import *
import re,unicodedata
from data import checked,NAME

def norm(s):
    return ' '.join(re.findall(r'[^\W_]+',unicodedata.normalize('NFKC',s).casefold()))
def labels(corpus,d):
    rows=checked((corpus/NAME).read_bytes())
    questions=[q for r in rows for q in r['questions']]
    need(questions==read(corpus/'questions.json'))
    groups=[]
    truth=[]
    for r in rows:
        prior=set()
        new=set()
        for k,out in (('',prior),('new_',new)):
            out.update(norm(x) for x in [r[k+'answer'],*r.get(k+'answer_alias',[])] if x and norm(x))
        need(new and prior)
        groups.append(list(range(len(truth),len(truth)+len(r['questions']))))
        truth.extend([(prior,new)]*len(r['questions']))
    names={int(k):norm(v) for k,v in d.labels.items()}
    return groups,truth,names

def access(q,record):
    return {(record[2+i],q[2+i]) for i in range(record[-2])}

def report(corpus,lex,plan,flags,formal_ix,ordered,arms,edited,pivot):
    groups,gold,names=labels(corpus,lex)
    n=len(gold)
    need(len(flags)==n)
    all_n=range(n)
    def vote(y,i,k):return 'silent' if not y else 'right' if names[y] in gold[i][k] else 'wrong'
    def metrics(seq,indices,full):
        z=Counter()
        old=Counter()
        new=Counter()
        reasons=Counter()
        for i in indices:
            status,y=seq[i][:2]
            if not y:reasons[C.OUTCOMES[status] if status!=1 else flags[i] if flags[i]!='route' else 'other_parse']+=1
            x=vote(y,i,0)
            v=vote(y,i,1)
            old[x]+=1
            new[v]+=1
            if y:z['both' if x==v=='right' else 'old_only' if x=='right' else 'new_only' if v=='right' else 'neither']+=1
        def tally(c):
            return dict(right=c['right'],wrong=c['wrong'],silent=c['silent'],utility=c['right']-4*c['wrong'])
        result=dict(n=len(indices),answers=sum(z.values()),old=tally(old),new=tally(new),overlap=dict(z),none=dict(reasons))
        if full:
            for k,name in enumerate(('old','new')):
                ok=[[vote(seq[i][1],i,k)=='right' for i in g] for g in groups]
                result[name]['cases']={'n':len(ok),'first':sum(x[0] for x in ok),'any':sum(map(any,ok)),'all':sum(map(all,ok))}
        return result
    results={}
    series=[]
    for label,arm in zip(('parent','single','edited','undo_batch','restored','request_only'),arms):
        raw,receipt,_=arm
        by={q:x for q,x in zip(ordered,raw,strict=True)}
        seq=[by[q] for q in plan['field']]
        series.append(seq)
        p=[r for b in receipt['formal'] for r in b['formal']][:len(formal_ix)]
        need(p and len(p)==len(formal_ix))
        live={i:r for i,r in zip(formal_ix,p,strict=True)}
        need(all(live[i][:2]==seq[i][:2] for i in live))
        results[label]={'numeric':{m:metrics([by[q] for q in x],all_n,True) for m,x in plan.items()},
                        'formal':{k:metrics(live,s,False) for k,s in [('all',formal_ix),('blind',formal_ix[:24]),('routed',formal_ix[24:])]}}
    need(series[0]==series[4] and series[1]==series[3])
    def compare(indices,a,b,changed):
        differences=Counter()
        scores=[Counter(),Counter()]
        exposed=[]
        for i in indices:
            q=plan['field'][i]
            hit=bool(changed&(access(q,a[i])|access(q,b[i])))
            if hit:exposed.append(i)
            else:need(a[i][:7]==b[i][:7])
            if a[i][1]!=b[i][1]:
                differences['different_answer']+=1
                differences['changed' if a[i][1] and b[i][1] else 'newly_answered' if b[i][1] else 'lost_answer']+=1
            differences['different_status']+=a[i][0]!=b[i][0]
            differences['different_route']+=a[i][2:7]!=b[i][2:7]
            for k in range(2):
                v,w=(vote(g[i][1],i,k) for g in (a,b))
                scores[k][v+'->'+w]+=1
        return {'n':len(indices),'exposed':len(exposed),'delta':dict(differences),
                'old':dict(scores[0]),'new':dict(scores[1]),
                'exposed_parent':metrics(a,exposed,False),'exposed_child':metrics(b,exposed,False)}
    for name,i,j,changed in [('one_versus_parent',0,1,{pivot}),('all_versus_parent',0,2,edited),
                              ('rest_versus_one',1,2,edited-{pivot})]:
        results[name]={'numeric':compare(all_n,series[i],series[j],changed),
                       'formal':compare(formal_ix,series[i],series[j],changed)}
    return results
