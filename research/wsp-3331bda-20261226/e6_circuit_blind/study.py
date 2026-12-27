"""Development and six frozen family checks. All generated artifacts are in-memory."""
from harness import *
from enumerate_ports import rank,cache_gap
from controls import cache_cases,trials,unexpected
import integer,tempfile

NAMES=['e6',*sorted(PINS)]
PINS_LOCAL=('PROTOCOL.md','SCALAR.md','decode.py','integer.py','exact.cpp','controls.py',
        'enumerate_ports.py','harness.py','study.py','../transfer_e6/replay.py',
        '../neuron_evidence/experiment.py','../neuron_evidence/pinned.sha256')


def manifest():
    return dict(files={s:digest(s)for s in PINS_LOCAL},models=NAMES,
           control_seed=845173291,permutation_seed=94472315,test_seed=70829141)


def pair_count(bus):
    rows=[]
    for a,b in combinations(range(3),2):
        delayed=bus[[a,b]][:,15:36:4]
        pairs=[(i,j)for i,j in combinations(range(6),2) if np.array_equal(delayed[:,i],delayed[:,j])]
        rows.append(dict(probes=[a,b],delays=pairs))
    return rows


def state_summary(g,c,conf,queries,b):
    order,slots=alg.decode_bus(g,c,conf,queries,b)
    c9=np.rint(b*512).astype(np.int64)
    idx,pos,b2=alg.decode_codes(g,c,conf,queries,c9)
    assert idx==order and np.array_equal(pos,slots) and np.array_equal(b,b2)
    rev,=[o for o in alg.orient(g)if o!=order]
    wrong=alg.canonical(c,rev)
    reference=np.stack([alg.features(p,s,wrong,conf)for p,s in queries])
    diff=np.max(abs(b[:,:,None]-reference[:,None,:]),axis=0)
    # A single observed column with no possible mate excludes this orientation.
    bad=float(diff.min(1).max())
    assert bad>alg.SENSOR_EPS
    precision={str(k):len(set(map(tuple,np.rint(b.T*(1<<k)))))for k in range(7,14)}
    fifth,error=cache_gap(g,c)
    assert fifth>4*alg.CACHE_EPS and error<alg.CACHE_EPS
    return dict(axis_order=True,bus_order=True,bit9_reconstruction=True,
         bits_to_distinct=precision,wrong_orientation_residual=bad,
         fifth_separation=fifth,cache_to_expm=error),order,slots,b2


def analyze(key,queries,B,exe,dev=False):
    cfg,pin=load(key)
    t,g,c,truth=anonymize(cfg,NAMES.index(key))
    producer=actor(cfg)
    b=np.stack([bus_values(p,s,producer)for p,s in queries])[:,truth['bus']]
    state,order,slots,reconstructed=state_summary(g,c,np.asarray(cfg['confusion']),queries,b)
    assert np.array_equal(order,np.argsort(truth['axis']))
    assert np.array_equal(slots,np.argsort(truth['bus']))
    stats,code,tail=rank(t,reconstructed,queries)
    bound,exact,signed=integer.certify(exe,t,reconstructed,queries)
    assert np.array_equal(np.sign(tail),np.sign(signed))
    discrepancy=float(np.max(abs(alg.energy(code)-exact/integer.U)))
    assert discrepancy<=integer.COST/integer.U
    # Reveal neither pre-fault scores nor the actor's canonical class at calibration.
    if dev:return dict(source=pin,state=state,rank=stats,real=bound,discrepancy=discrepancy)
    base=predictions(producer,B)
    cache_bad=cache_cases(cfg,g,c,order,B,base)
    book,hash_signed=trials(cfg,t,truth,slots,alg.canonical(c,order),queries,reconstructed,code,tail,exact,B,base)
    controls=unexpected(cfg,t,truth,queries,code,tail,exact)
    return dict(source=pin,state=state,rank=stats,real=bound,discrepancy=discrepancy,
                cache=cache_bad,problems=book,rejected_double=controls,signed_actor=hash_signed)


def run(dev):
    if not dev:assert json.loads((HERE/'seal.json').read_bytes())==manifest()
    controls,trial,distance=probes()
    X=np.stack([bus_values(p,s,actor(MODEL))for p,s in controls])
    B=None if dev else held()
    with tempfile.TemporaryDirectory(dir=HERE) as folder:
        exe=integer.build(folder)
        models={k:analyze(k,controls,B,exe,dev)for k in (['e6']if dev else NAMES)}
    return dict(models=models,controls=controls,trial=trial,distance=distance,
       two_record_aliases=pair_count(X),holdout=0 if dev else len(B),
       seal=None if dev else digest('seal.json'))


if __name__=='__main__':
    assert len(sys.argv)==2 and sys.argv[1]in ('dev','seal','confirm')
    result=manifest()if sys.argv[1]=='seal'else run(sys.argv[1]=='dev')
    print(json.dumps(result,sort_keys=True,allow_nan=False,separators=(',',':')))
