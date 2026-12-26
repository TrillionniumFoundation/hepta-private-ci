"""Selected faults in the released loop body: secant repair vs shared-weight BPTT."""
from concurrent.futures import ProcessPoolExecutor
from source import (np, json, NET, TASKS, digest, subset, load_dense, altered, official,
                    sources, VERIFIED, graph, chain, runner)
import dense

COORDS = {'graph': (2,'W2',2,9), 'chains': (0,'W1',5,0)}
CAL, HOLD = 301797037, 301797261


def training(task):
    rng = np.random.default_rng(CAL)
    batch = []
    for j in range(8):
        ids = rng.permutation(64)[:8].tolist()
        if task=='graph':
            batch.append(graph(ids,list(zip(ids,ids[1:])),ids[0],ids[j],rng,'short'))
        else:
            values = [40+(j%4+1)*t*(1 if j<4 else -1) for t in range(8)]
            batch.append(chain(ids, values, rng,'short'))
    return batch


def address(task):
    which, matrix, i, j = COORDS[task]
    return f'L{which}.{matrix}',(i,j)


def damage(task, scale):
    weights = load_dense(task)
    index, matrix, i, j = COORDS[task]
    k = i if matrix=='W2' else j
    root = f'L{index}.'
    assert weights[root+'b1'][k] == 0
    weights[root+'W1'][:,k] *= scale
    weights[root+'W2'][k,:] /= scale
    key, loc = address(task)
    true = float(weights[key][loc])
    weights[key][loc] /= 4
    return weights, true


def solve(task, corrupted, batch):
    # No scale or intact scalar passed. Inputs use terminal integer labels.
    toks = [c.ids() for c in batch]
    labels = np.array([c.answer for c in batch])
    key, loc = address(task)
    start = float(corrupted[key][loc])
    w = {**corrupted, key:corrupted[key].copy()}

    def f(x,gradient=False):
        w[key][loc] = x
        return dense.run(task,w,toks,labels,COORDS[task] if gradient else None)

    step = 1/16
    loss0,y0 = f(start)
    loss1,y1 = f(start+step)
    response = (y1-y0)/step
    assert response @ response > 1e-9
    direct = start + ((labels-y0) @ response)/(response @ response)
    # Independent diagnostics, not used by either optimizer.
    diffcheck = 1e-5
    numeric = (f(start+diffcheck)[0]-f(start-diffcheck)[0])/(2*diffcheck)
    grad = f(start,True)[2]
    error = abs(grad-numeric)/(1+abs(numeric))
    assert error<2e-5
    methods = dict(broken=start,direct=float(direct))
    m, v, x = 0., 0., start
    for t in range(1,257):
        _, _, g = f(x,True)
        m = .9*m + .1*g
        v = .999*v + .001*g*g
        x -= .05*(m/(1-.9**t))/(np.sqrt(v/(1-.999**t))+1e-8)
        if t in (64,256):
            methods[f'adam{t}'] = float(x)
    return methods,dict(relative_gradient_error=error, initial_loss=loss0,
        secant_residual=float(abs(f(direct)[1]-(y0+response*(direct-start))).max()),
        fit_losses={label:f(v)[0] for label,v in methods.items()})


def as_runner(task, weights, x):
    root = 'L'+str(COORDS[task][0])+'.'
    mats = {root+k: weights[root+k].copy() for k in ('W1','W2')}
    key, loc = address(task)
    mats[key][loc] = x
    return altered(task,mats)


def study(task):
    train, test = training(task), subset(task,HOLD)
    assert not ({c.text for c in train} & {c.text for c in test})
    assert not ({c.text for c in subset(task)} & {c.text for c in test})
    cases = {}
    for scale in (.5,1.,2.):
        weights, truth = damage(task,scale)
        key, loc = address(task)
        start = float(weights[key][loc])
        params, diag = solve(task,weights,train)
        assert weights[key][loc] == start
        scores = {}
        for label,theta in dict(healthy=truth,**params).items():
            model = as_runner(task,weights,theta)
            preds = [official(c,model) for c in test]
            assert weights[key][loc] == start
            # Cross-check the dense and the original runner on the calibration inputs.
            a = {**weights,key:weights[key].copy()}
            a[key][loc] = theta
            dense_scores = dense.run(task,a,[c.ids() for c in train])
            sparse_scores = np.stack([runner.forward(model,c.ids(),0,len(c.ids()))[0] for c in train])
            error = float(abs(dense_scores - sparse_scores).max())
            assert error < 1e-6
            scores[label] = dict(correct=sum(c.answer==v for c,v in zip(test,preds)),
                prediction_digest=digest(preds), max_train_logit_disagreement=error,
                relative_parameter_error=abs(theta-truth)/abs(truth),
                recovered_1e_9=bool(abs(theta-truth)<1e-9))
        assert scores['healthy']['correct']==len(test)
        cases[str(scale)] = dict(diagnostics=diag, test=scores)
    return dict(calibration=digest([c.text for c in train]), test=digest([c.text for c in test]),
                coordinate=COORDS[task], cases=cases)


if __name__=='__main__':
    with ProcessPoolExecutor(2) as pool:
        results = dict(zip(TASKS,pool.map(study,TASKS)))
    print(json.dumps(dict(source=sources('dense.py','repair.py'),verified=VERIFIED,cal_seed=CAL,
                          test_seed=HOLD, tasks=results),indent=2,sort_keys=True,allow_nan=False))
