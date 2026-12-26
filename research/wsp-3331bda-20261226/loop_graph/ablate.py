"""Same closed inputs under one scalar intervention or a precision change."""
from source import (np, json, Counter, TASKS, digest, subset, load_dense, altered, official,
                    sources, VERIFIED)
from dense import rounded,run


CHANGES = {
    'graph': [('erase_freeze','L2.W2',2,9,0.), ('half_freeze','L2.W2',2,9,.5),
              ('reverse_freeze','L2.W2',2,9,-1.), ('erase_increment','L2.W2',4,9,0.),
              ('erase_reach_message','L0.Wv',8,0,0.), ('erase_query_source','L0.Wv',4,3,0.),
              ('erase_flag_read','L2.Wv',8,1,0.), ('erase_address','L1.Wq',4,0,0.)],
    'chains':[('erase_delta','L0.W1',5,0,0.), ('half_delta','L0.W1',5,0,.5),
              ('reverse_delta','L0.W1',5,0,-1.), ('erase_literal','L0.W2',1,6,0.),
              ('erase_resolved','L0.W2',4,7,0.), ('erase_value_read','L0.Wv',6,0,0.),
              ('erase_address','L0.Wq',3,0,0.)]}


def stats(cases, labels):
    answer = [c.answer for c in cases]
    bad = [j for j,(x,y) in enumerate(zip(answer,labels)) if x!=y]
    return dict(n=len(cases),correct=len(cases)-len(bad),nonfinite=labels.count(None),
                wrong_indices=bad,digest=digest(labels),
                first_miss=dict(index=bad[0],correct=answer[bad[0]],got=labels[bad[0]]) if bad else None)


def study(task):
    cases = subset(task)
    w = load_dense(task)
    reference = [official(c) for c in cases]
    changes = {}
    for label,key,i,j,factor in CHANGES[task]:
        mutated = w[key].copy()
        assert mutated[i,j] != 0
        mutated[i,j] *= factor
        model = altered(task,{key:mutated})
        changes[label] = stats(cases,[official(c,model) for c in cases])
    precision = {}
    for label, storage, compute in [('f64','f8','f8'),('f32','f4','f4'),
            ('store16','f2','f8'),('f16','f2','f2'),('bf16','bf16','f4')]:
        try:
            p = rounded(w,storage,compute)
        except FloatingPointError:
            precision[label] = dict(stats(cases,[None]*len(cases)),invalid_storage=True)
            continue
        out = []
        for case in cases:
            try:
                logits = run(task,p,[case.ids()])
                out.append(int(logits.argmax()))
            except FloatingPointError:
                out.append(None)
        if label=='f64':
            assert out==reference
        precision[label] = dict(stats(cases,out),invalid_storage=False)
    return dict(input_digest=digest([c.text for c in cases]),reference=stats(cases,reference),
                changes=changes,precision=precision)


if __name__=='__main__':
    from concurrent.futures import ProcessPoolExecutor
    with ProcessPoolExecutor(2) as pool:
        result = dict(zip(TASKS,pool.map(study,TASKS)))
    print(json.dumps(dict(tasks=result,seed=301796851,source=sources('dense.py','ablate.py'),
                          verified=VERIFIED),indent=2,sort_keys=True,allow_nan=False))
