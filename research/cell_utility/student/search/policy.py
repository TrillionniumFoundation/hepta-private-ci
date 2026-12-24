"""Two local Q24 heads. The policy cannot see order keys, transcript actions or reference sets."""
import json
import sys
from pathlib import Path
import numpy as np

from prefix import Q,task_root,root
from moments import solve,quantize
from .host import words,Session,changed,utterances,load,SOURCES,check

SALT = 'retail-search-a'
MOVE = set('cancel change modify switch payment address replace update pending ship shipping'.split())
AFTER = set('return returns exchange refund delivered send received size'.split())
MANY = set('also both everything multiple orders other all two three several another these'.split())


def flags(text):
    w = words(text)
    return (int(bool(w&MOVE)),int(bool(w&AFTER)),int(bool(w&MANY)))


def local(obs,text):
    before,after,many = flags(text)
    a,b = int(obs.pending),int(obs.delivered)
    name = int(obs.title>0)
    full = int(obs.full>0)
    attr = int(obs.options>0)
    hit = int(obs.mentioned)
    matches = int(bool(a*before or b*after))
    return (1,hit,a,b,name,full,attr,int(obs.title>1),int(obs.options>1),
            before,after,many,matches,hit*a,hit*b,name*a,name*b,
            name*matches,full*matches,attr*matches,full*attr,many*matches,
            before*a,after*b,before*b,after*a)


def features(rows,text,mentions):
    x = [local(o,text) for o in rows]
    now = x[-1]
    totals = tuple(sum(z[i] for z in x) for i in (1,2,3,4,5,6,12,17))
    j = len(x)
    unread = len(mentions)-j
    m = sum(mentions[j:])
    remaining = (1,unread,j,m,int(m>0),int(not unread),int(unread>1),
                 *flags(text),*totals,*[int(v>0) for v in totals],
                 *[int(v>1) for v in totals],*now[1:7])
    return now,remaining


def action(obs,text,mentions,weights):
    current,more = features(obs,text,mentions)
    return (sum(a*b for a,b in zip(current,weights[0],strict=True))>=Q//2,
            sum(a*b for a,b in zip(more,weights[1],strict=True))>=Q//4)


def decide(style,head,text,mentions,take):
    out,prior = set(),[]
    for j in range(len(mentions)):
        prior.append(take(j))
        use,more = action(prior,text,mentions,head)
        v = prior[-1]
        family = style.removesuffix("_stop")
        if family in ("all","mention","rule"):
            use = family=='all' or v.mentioned
            if family=="rule":
                pre,post,_ = flags(text)
                use = use or (v.title>0 and ((pre and v.pending) or (post and v.delivered)))
        if use:
            out.add(j)
        if style=='one' or (style.endswith("stop") and not more):
            break
    return out


def moments(examples):
    x = np.array([x for x,y in examples],np.int64)
    y = np.array([y for x,y in examples],np.int64)
    check(len(x)>0 and np.all((y==0)|(y==1)),"binary examples")
    return x.T@x,x.T@y


def heads(m):
    return tuple(quantize(solve(a,b[:,None]))[0] for a,b in m)


def combine(left,right,sign=1):
    return tuple(tuple(a+sign*b for a,b in zip(x,y,strict=True)) for x,y in zip(left,right,strict=True))


def fit(tools,db,episodes,owners):
    info,models,mats = {},{},{}
    for name in SOURCES[:2]:
        xs,ys = [],[]
        used = set()
        n = skip = good = 0
        for ep in episodes[name]:
            k = task_root('retail',ep['task_id'])
            if k not in owners or ep['reward_info']['reward']!=1:
                continue
            good += 1
            uid = owners[k]
            label = changed([c for r in ep['messages'] if r['role']=='assistant'
                              for c in r.get('tool_calls') or []]) & set(db.users[uid].orders)
            if not label:
                skip += 1
                continue
            used.add(k)
            n += 1
            text = utterances(ep['messages'])
            host = Session(tools,db,uid,text,SALT)
            seen,pairs = [],[]
            for j in range(len(host.mentions)):
                seen.append(host.take(j))
                pairs.append(features(seen,text,host.mentions))
            host.finish(set())
            targets = host.training_labels(label)
            for j,(a,b) in enumerate(pairs):
                xs.append((a,targets[j]))
                ys.append((b,any(targets[j+1:])))
        mats[name] = moments(xs),moments(ys)
        models[name] = heads(mats[name])
        info[name] = dict(eligible_success=good,used=n,tasks=len(used),skipped=skip,reads=len(xs),
                          selected=sum(int(y) for _,y in xs),continues=sum(int(y) for _,y in ys))
    a,b = mats.values()
    merged = combine(a,b)
    models['both'] = heads(merged)
    for x,y in [(a,b),(b,a)]:
        rebuilt = combine(merged,x,-1)
        check(all(np.array_equal(t,r) for u,v in zip(rebuilt,y) for t,r in zip(u,v))
              and heads(rebuilt)==heads(y) and heads(combine(y,x))==models['both'],"counterfactual")
    return models,dict(fit_tasks=len(owners),fit_accounts=len(set(owners.values())),
                       traces=info,widths=list(map(len,models['both'])),weight_commitment=root(models))


if __name__=='__main__':
    tools,db,episodes,owners,_ = load(Path(sys.argv[1]))
    print(json.dumps(fit(tools,db,episodes,owners)[1],sort_keys=True,indent=2))
