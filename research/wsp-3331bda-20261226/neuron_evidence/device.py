"""Blind host latency and causal parity, including the cost of the live interface."""
from streaming import *
import worlds
import time,statistics,platform,copy

def baseline(public):
    p=copy.deepcopy(public)
    s=CTX.initial(p)
    actions=[]
    while True:
        q=ACTOR.predict(p,s)['q']
        if not np.isfinite(q).all():
            raise ArithmeticError
        a=int(np.argmax(np.where(CTX.legal(p,s),q,-np.inf)))
        actions.append(a)
        due=CTX.due_request(p,s,a)
        if a in (0,4,5):
            yield tuple(actions),None
            return
        completion=None
        if due is not None:
            completion=yield tuple(actions),due
            actions=[]
        s=CTX.successor(p,s,a,completion)

def outcome(i,y):
    return dict(observation_tick=i,**({'observation':int(y)} if y<2 else {'failure':True}))
def check(p):
    def visit(history):
        def reach(it):
            result=next(it)
            for y in history:
                result=it.send(outcome(result[1],y))
            return result
        a=reach(baseline(p))
        b=reach(stream(p,early=False,verify=True))
        c=reach(stream(p,verify=True))
        assert a==b
        if a[1] is None:
            assert c==((a[0][-1],),None)
            return 1,int(len(a[0])>1)
        assert a==c
        children=[visit(history+[y]) for y in (0,1,2)]
        return tuple(sum(v) for v in zip(*children))
    return visit([])

def interaction(pair,mode):
    p,events=pair
    it=baseline(p) if mode=='base' else stream(p,early=mode=='cached_suffix')
    actions,due=next(it)
    steps=len(actions)
    while due is not None:
        actions,due=it.send(outcome(due,events[due-1]))
        steps+=len(actions)
    return actions[-1],steps
def run():
    assert __debug__
    n,rounds,block=512,5,16
    ps=worlds.sample(9879612319,n,'causal')
    paths,shortened=map(sum,zip(*(check(p) for p in ps)))
    p=next(p for p in ps if next(stream(p))[1] is not None)
    for event in [None,{'observation_tick':-1,'observation':1},{'failure':False},{'observation_tick':1,'observation':True}]:
        it=stream(p)
        next(it)
        try:it.send(event)
        except ValueError:pass
        else:raise AssertionError
    rng=np.random.default_rng(7130574)
    batch=list(zip(ps,rng.integers(0,3,size=(n,6)).tolist()))
    modes=['base','cached','cached_suffix']
    expected=[[interaction(x,m) for x in batch] for m in modes]
    assert expected[0]==expected[1] and all(a==b and i>=j for (a,i),(b,j) in zip(expected[0],expected[2]))
    times={m:[] for m in modes}
    wins=0
    for _ in range(rounds):
        rng.shuffle(batch)
        blocks={m:[] for m in modes}
        for k in range(0,n,block):
            part=batch[k:k+block]
            for mode in rng.permutation(modes):
                start=time.process_time_ns()
                for item in part:
                    interaction(item,mode)
                blocks[mode].append((time.process_time_ns()-start)/block/1000)
        wins+=int((np.array(blocks['cached_suffix'])<np.array(blocks['base'])).sum())
        for m in modes:
            times[m].append(statistics.mean(blocks[m]))
    print(json.dumps(dict(worlds=n,paths=paths,shorter=shortened,rounds=rounds,block=block,
        CPU_us=times,median={m:statistics.median(t) for m,t in times.items()},
        block_wins=wins,blocks=rounds*n//block,all_paths_identical=True,
        event_law='uniform stress for timing only',host=platform.machine(),python=platform.python_version(),
        numpy=np.__version__,e6=codec.pin(RAW),transcript=codec.pin(context.canonical(expected).encode()))))
if __name__=='__main__':
    run()
