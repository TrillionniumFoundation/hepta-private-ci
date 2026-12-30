"""Retrospective paired diagnostics, never used for prediction."""
from predict import *
from collections import Counter,defaultdict

FOCUS=['field','static','bm25','unit','exp']
def metric(ok,n,yes):
    right=int(yes and ok)
    return Counter(total=1,accepted=int(yes),right=right,wrong=int(yes)-right,
                   neg_accepted=int(n and yes),utility=right*5-int(yes)*4)
def scan(file,ranks):
    b=json.loads(ranks.read_bytes())
    k=b['dataset']
    check(b['profile']==lock() and b['decisions']==identity(b['rows']) and b['arms']==list(ARMS))
    t=Counter()
    gates={name:Counter() for name in ('field','and','same1','same5')}
    pattern=defaultdict(Counter)
    evidence={name:Counter() for name in ARMS}
    states={}
    for doc,decision in zip(stream(k,file),b['rows'],strict=True):
        qid=doc['question_id']
        check(qid not in states)
        neg=qid.endswith('_abs')
        ids=doc['haystack_session_ids']
        gold=set(doc['answer_session_ids'])
        sessions=doc['haystack_sessions']
        check(len(sessions)==len(ids))
        marked={i for i,s in enumerate(sessions) if any(m.get('has_answer') is True for m in s)}
        mid={ids[i] for i in marked}
        repeat={key for key,cnt in Counter(ids).items() if cnt>1}
        t.update(n=1,repeated=int(bool(repeat)),repeated_gold=int(bool(repeat&gold)),
                 positive_unmarked=int(not neg and not marked),negative_marked=int(neg and bool(marked)),
                 mismatch_pos=int(not neg and gold!=mid),positive=int(not neg),negative=int(neg))
        arms=dict(zip(ARMS,decision,strict=True))
        now={}
        for arm,(order,yes) in arms.items():
            hits=set(order[:5])
            ok=not neg and bool(gold) and gold.issubset(ids[i] for i in hits)
            strict=not neg and bool(marked) and marked.issubset(hits)
            evidence[arm].update(by_id=int(ok),by_marker=int(strict),
                id_only=int(ok and not strict),marker_only=int(strict and not ok))
            now[arm]=(ok,yes)
        votes=tuple(arms[n][1] for n in FOCUS)
        eq1=len({arms[n][0][0] for n in FOCUS})==1
        eq5=len({frozenset(arms[n][0][:5]) for n in FOCUS})==1
        good=now['field'][0]
        for name,yes in zip(gates,(votes[0],all(votes),all(votes) and eq1,all(votes) and eq5),strict=True):
            gates[name].update(metric(good,neg,yes))
        pattern[votes+(eq1,eq5)].update(metric(good,neg,True))
        # only a compact fingerprint for cross-length matching
        both=Counter((key,identity([(m['role'],m['content']) for m in s])) for key,s in zip(ids,sessions))
        states[qid]=(identity(doc['question']),identity(doc['answer']),doc['question_type'],gold,both,now)
    check(len(states)==500)
    for v in gates.values():check(v['accepted']==v['right']+v['wrong'] and v['utility']==v['right']-4*v['wrong'])
    bound=dict(groups=len(pattern),mixed=sum(bool(r['wrong'] and r['right']) for r in pattern.values()),
               best=sum(max(0,r['utility']) for r in pattern.values()),
               max_right_if_zero_error=sum(r['right'] for r in pattern.values() if not r['wrong']),
               max_right_if_zero_negative=sum(r['right'] for r in pattern.values() if not r['neg_accepted']),
               always_return=sum(r['utility'] for r in pattern.values()))
    ref=json.loads((ROOT/(k.upper()+'.json')).read_text())
    check(ref['decisions']==b['decisions'])
    for arm,a in evidence.items():check(a['by_id']==ref['groups']['overall'][arm]['all5'])
    f=ref['groups']['overall']['field']
    check(f['utility']==gates['field']['utility'] and f['wrong']==gates['field']['wrong'])
    return dict(stats=t,decisions=b['decisions'],gates=gates,markers=evidence,oracle=bound),states
def pair(a,b):
    keys=a.keys()&b.keys()
    out=Counter(matched=len(keys))
    moves={n:Counter() for n in ARMS}
    for i in keys:
        q1,r1,t1,g1,c1,z1=a[i]
        q2,r2,t2,g2,c2,z2=b[i]
        common=c1&c2
        out.update(same_question=int(q1==q2),same_answer=int(r1==r2),same_type=int(t1==t2),same_gold=int(g1==g2),
                   contained=int(c1<=c2),old_sessions=sum(c1.values()),new_sessions=sum(c2.values()),
                   reused=sum(common.values()),gold_preserved=int(all(key not in g1 or common[key,h]>=n for (key,h),n in c1.items())))
        if (q1,r1,t1)!=(q2,r2,t2):continue
        neg=i.endswith('_abs')
        for name,c in moves.items():
            ok,used=z1[name]
            good,taken=z2[name]
            if neg:
                c.update(negative=1,new_false=int(taken and not used),removed_false=int(used and not taken),both_false=int(used and taken))
            else:
                c.update(positive=1,maintained=int(ok and good),gain=int(not ok and good),loss=int(ok and not good),both_miss=int(not ok and not good))
            c.update(use_gain=metric(good,neg,taken)['utility']-metric(ok,neg,used)['utility'])
    return dict(match=out,moves=moves)
if __name__=='__main__':
    args=sys.argv[1:]
    check(len(args) in (2,4))
    s,a=scan(*map(Path,args[:2]))
    report=dict(s=s)
    if len(args)>2:
        m,b=scan(*map(Path,args[2:]))
        report.update(m=m,delta=pair(a,b))
    print(json.dumps(report,sort_keys=True,indent=1))
