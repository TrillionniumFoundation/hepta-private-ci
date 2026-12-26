"""Replay the original released runner and inspect complete recurrent states."""
from source import (Counter, np, NET, runner, graph, official, digest, json, TASKS, COMMIT,
                    suite, sources, VERIFIED, permutations, load_dense, altered)


def inspect(case, full=True):
    ids = case.ids()
    task = case.task
    net = NET[task]
    total = len(ids)
    assert total <= net['cfg']['max_tokens']
    h = sum(m[col,:] for m,col in zip(net['emb'],np.asarray(ids).T))
    answers, maxima = [], []
    visited = 0
    fixed = False
    if task=='graph':
        row = np.array([i for i,t in enumerate(ids) if t[0]==0])
        truth = np.array([case.trace[ids[i][1]] for i in row])
    else:
        depth, value = np.array([case.trace[t[0]] for t in ids]).T
    for step in range(1,total+1):
        prev = h
        for layer in net['layers']:
            h = runner.layer(layer,h,None)
        visited = step
        assert np.isfinite(h).all()
        if task=='graph':
            reference = np.c_[((truth<64)&(truth<step)).astype(float),np.minimum(np.minimum(truth+1,64),step)]
            maxima.append(float(abs(h[row,8:10]-reference).max()))
        else:
            known = (step>=depth)
            reference = np.c_[known*value,known]
            maxima.append(float(abs(h[:,6:8]-reference).max()))
        logits = h[-1:] @ net['W_out'] + net['b_out']
        answers.append(int(logits.argmax()))
        if h.tobytes() == prev.tobytes():
            fixed = True
            answers.extend([answers[-1]]*(total-step))
            break
    if full:
        y = official(case)
        assert y==answers[-1]
    else:
        assert fixed
    assert case.depth<=total
    budgets = {'one':1,'half':max(1,total//2),'less_one':total-1,'depth':case.depth,
               'before_depth':max(1,case.depth-1),'cap65':min(65,total),'full':total}
    return dict(correct={k: int(answers[v-1]==case.answer) for k,v in budgets.items()},
                total=total, visited=visited, fixed=int(fixed), err=max(maxima),
                answer=answers[-1], label=case.answer)


def group(cases):
    table = {}
    log = []
    for case in cases:
        audit = inspect(case)
        for key in ('aggregate',case.family):
            s = table.setdefault(key,dict(n=0,correct=Counter(),requested=0,actual=0,
                         fixed=0,max_state_error=0.,max_tokens=0,max_rounds=0))
            s['n'] += 1
            s['correct'].update(audit['correct'])
            s['requested'] += audit['total']
            s['actual'] += audit['visited']
            s['fixed'] += audit['fixed']
            s['max_state_error'] = max(s['max_state_error'],audit['err'])
            s['max_tokens'] = max(s['max_tokens'],audit['total'])
            s['max_rounds'] = max(s['max_rounds'],audit['visited'])
        log.append([case.text,audit['answer'],case.answer])
    return dict(stats=table, answer_digest=digest(log), distinct=len(set(c.text for c in cases)),
                outputs_seen=sorted({c.answer for c in cases}))


def boundary():
    rng = np.random.default_rng(301796621)
    nodes = list(range(64))
    complete = graph(nodes,list(permutations(nodes,2)),0,63,rng,'maximum')
    assert len(complete.ids())==4097
    full = inspect(complete,full=False)
    weights = load_dense('graph')
    w = weights['L2.W2'].copy()
    w[4,9] = 0
    removed = altered('graph',{'L2.W2':w})
    drift = []
    for total in (430,431):
        nodes = [*range(21),63]
        edges = list(permutations(nodes[:-1],2))[:total-len(nodes)-1]
        case = graph(nodes,edges,0,63,rng,'drift')
        assert len(case.ids())==total
        drift.append(dict(tokens=total,expected=case.answer,base=official(case),removed=official(case,removed)))
    return dict(complete=full,drift=drift)


def main():
    data = {task:group(suite(task)) for task in TASKS}
    data['boundaries'] = boundary()
    print(json.dumps(dict(commit=COMMIT,verified=VERIFIED,source=sources('replay.py'),
                    result=data),sort_keys=True,indent=2,allow_nan=False))


if __name__=='__main__':
    main()
