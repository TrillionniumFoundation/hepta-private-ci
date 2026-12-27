"""Post-hoc single-thread CPU microbenchmarks on development packets only."""
import run  # constrain BLAS before importing numpy
import json
import time
import numpy as np
import editor
import sim
import direct_only

ORDER=300819
REPEAT={'rational':32,'dot':1024,'bp_one':128,'bp_long':1,'replay':1,'reload':1}
ROUNDS=5

def compare(doc):
    def replay():
        model=editor.Replay(doc['policy'])
        source=model.features(doc['source'])
        target=model.features(doc['target'])
        ok=int(np.argmax(editor.score(source)))==0
        code=editor.choose(editor.posterior(editor.score(target)),ok,.8)
        return code//2,target[2][code//2],model.w,target[3]
    s,x,w,y=replay()
    def rational():
        return direct_only.contrast(x,w,y)<0
    def dot():
        return float((2*y-1)@(x@w))<0
    def bp_one():
        return editor.logistic((x@w)[:,None],y,np.zeros(1),np.zeros(1),0.)[1][0]>0
    def bp_long():
        return editor.bp((x@w)[:,None],y,np.ones(1),np.zeros(1),1.,0.)[0][0]<0
    equal=[bool(f()) for f in (rational,dot,bp_one,bp_long)]
    sim.require(len(set(equal))==1,'orientation')
    spec=editor.wire(2*s+int(equal[0]))
    def reload():
        return sim.patch(spec)
    reload()
    return dict(rational=rational,dot=dot,bp_one=bp_one,bp_long=bp_long,
                replay=replay,reload=reload)

def time_one(fn,n):
    cpu=time.process_time_ns()
    for _ in range(n):
        fn()
    return (time.process_time_ns()-cpu)/n/1000

def benchmark():
    rng=np.random.default_rng(ORDER)
    durations={k:[] for k in REPEAT}
    for case in range(8):
        f=compare(json.loads(run.anonymous_packet(run.DEV,0,case)))
        for _ in range(ROUNDS):
            for k in rng.permutation(list(REPEAT)):
                durations[k].append(time_one(f[k],REPEAT[k]))
    return dict(code=sim.sha((run.HERE/'timing.py').read_bytes()),seed=run.DEV,
                programs={k:sim.sha((run.HERE/k).read_bytes()) for k in
                          ('run.py','editor.py','direct_only.py','sim.py')},
                direction_agreement=8,repetitions=REPEAT,blocks=8*ROUNDS,
                clock='process_time_ns',blas_threads=1,quantiles=[.25,.50,.75],
                cpu_us={k:np.quantile(v,[.25,.50,.75]).tolist() for k,v in durations.items()})

if __name__=='__main__':
    print(json.dumps(benchmark(),sort_keys=True,indent=2,allow_nan=False))
