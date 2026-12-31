"""Cold starts per stream. The adapter receives a single byte only after issuing the full distribution."""
from pathlib import Path
from hashlib import sha256
import sys,math,json,time,tempfile,struct
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
import build,session,protocol_test as probe
import corpus
from build import r
NAMES=('share10','fusion')
CUTS=(2048,4096,6144,8192)
def digest(data):return sha256(data).hexdigest()
def lock():
    raw=(D/'SOURCE.sha256').read_bytes()
    for row in raw.decode().splitlines():
        h,name=row.split()
        assert name==Path(name).name
        r.check(D/name,h)
    return digest(raw)
def totals(loss,hits,cuts=CUTS):
    rows={}
    for n in cuts:
        s=math.fsum(loss[:n])
        rows[str(n)]=dict(n=n,nll=s,mean_nll=s/n,bits_per_byte=s/n/math.log(2),hits=sum(hits[:n]))
    return rows
def reference(stage,seq,np):
    # Independent compiled binary with the original observation and metric logic.
    baseline,_=r.invoke(stage,seq,'control')
    extra=r.run.decode(r.run.invoke(stage,seq,'control'))
    assert np.array_equal(extra[:,17,:2],baseline[:,:2])
    assert np.array_equal(extra[:,17,2],baseline[:,2]==np.frombuffer(seq,'u1'))
    return baseline
def prefix(seq,stage,np,trace=None):
    assert len(seq)==CUTS[-1]
    h=sha256()
    emitted=sha256()
    records={k:([],[],[]) for k in NAMES}
    before=time.monotonic()
    max_norm=0.
    cold=None
    with session.Session(stage)as reader:
        for j,y in enumerate(seq):
            assert reader.seen==j
            if cold is None:cold=digest(reader.frame)
            emitted.update(reader.frame)
            entry=[]
            for k in NAMES:
                p=reader.probabilities[k]
                assert all(math.isfinite(v)and v>0 for v in p)
                max_norm=max(max_norm,abs(math.fsum(p)-1.))
                winner=p.index(max(p))
                nll=-math.log(p[y])
                hit=int(winner==y)
                records[k][0].append(nll)
                records[k][1].append(hit)
                records[k][2].append(winner)
                entry.extend((nll,hit,winner))
            detail=struct.pack('<dBBdBB',*entry)
            h.update(detail)
            if trace:trace.write(detail)
            reader.observe(y)
        next_hash=digest(reader.frame)
        assert reader.seen==CUTS[-1]
    elapsed=time.monotonic()-before
    assert max_norm<1.e-10
    profile=reader.cost()
    assert [v['seen'] for v in profile]==[0,*CUTS]
    results={}
    ref=reference(stage,seq,np)
    y=np.frombuffer(seq,'u1')
    for method,offset in zip(NAMES,(0,73),strict=True):
        costs,hit,top=records[method]
        assert np.array_equal(ref[:,offset+2],top)
        residual=float(abs(ref[:,offset]-costs).max())
        assert residual<1.e-11
        assert np.array_equal(ref[:,offset+2]==y,hit)
        results[method]=dict(points=totals(costs,hit),max_error=residual)
    report=dict(sha256=digest(seq),prefixes={str(n):digest(seq[:n])for n in CUTS},
        probability_trace=emitted.hexdigest(),initial=cold,after=next_hash,max_norm_error=max_norm,
        metrics_trace=h.hexdigest(),methods=results)
    return report,dict(driver_seconds=elapsed,cost=profile)
def aggregate(results):
    merged={}
    for method in NAMES:
        totals={}
        for t in CUTS:
            rows=[s['methods'][method]['points'][str(t)]for s in results.values()]
            count=sum(z['n'] for z in rows)
            nll=math.fsum(z['nll'] for z in rows)
            totals[str(t)]=dict(n=count,nll=nll,hits=sum(z['hits']for z in rows),
               mean_nll=nll/count,bits_per_byte=nll/count/math.log(2))
        merged[method]=totals
    return merged
def main(root,out,keep=False):
    source=lock()
    reg=json.loads((build.OLD/'REGISTER.json').read_bytes())
    _,streams=corpus.prepare(root/build.OLD.name/'sources',reg)
    workspace=root/D.name
    workspace.mkdir(exist_ok=True)
    out.mkdir(mode=0o700)
    with tempfile.TemporaryDirectory(dir=workspace)as tmp:
        stage=Path(tmp)
        np=build.compile_adapter(root,stage)
        inventory=build.inventory(stage)
        protocol=probe.exercise(stage,np)
        results={}
        timing={}
        for tag,(data,_)in streams.items():
            raw=data[:CUTS[-1]]
            if keep:
                with (out/(tag+'.metrics')).open('xb')as trace:
                    result,profile=prefix(raw,stage,np,trace=trace)
            else:result,profile=prefix(raw,stage,np)
            results[tag]=result
            timing[tag]=profile
            print(tag,result['sha256'],flush=True)
        assert len({sample['initial']for sample in results.values()})==1
        r.run.write(out,'prefixes.json',dict(source=source,old_register=digest((build.OLD/'REGISTER.json').read_bytes()),
          inventory=inventory,protocol=protocol,streams=results,aggregate=aggregate(results)))
        r.run.write(out,'timing.json',timing)
if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable checks')
    if len(sys.argv)not in (3,4)or len(sys.argv)==4 and sys.argv[3]!='--trace':
        raise SystemExit('compare.py ROOT OUTPUT [--trace]')
    main(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve(),len(sys.argv)==4)
