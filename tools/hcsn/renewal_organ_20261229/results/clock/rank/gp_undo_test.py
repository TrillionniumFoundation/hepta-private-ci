"""Independent synthetic encoding stress and on-demand terminal timings."""
from pathlib import Path
import sys,time,hashlib,itertools,json,math
import numpy as np
ROOT=Path(sys.argv[1]).resolve()
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(ROOT),str(ROOT.parent)]
import gp_bound as g, gp_undo as z, gp_lite
from time import process_time_ns as cpu,perf_counter_ns as wall
from gp_lite_test import gate_for,timing

SEED=370219998621
def stress():
    # Exhaustive inverse at short prefixes. Never use a forward log at prediction.
    pairs={(1,1)}
    edges=0
    for t in range(16):
        nxt=set()
        for P,M in pairs:
            for s in (-1,1):
                u,v,w,h=g.cb._tables(32)[t][int(s==1)][8]
                p,m=u*P+v*M,w*P+h*M
                assert z.reverse_one(p,m)==(s,P,M)
                nxt.add((p,m));edges+=1
        pairs=nxt
        assert len(pairs)==1<<(t+1)
    # Full-state exact rewind includes the forced swap (negative determinant).
    rng=np.random.default_rng(SEED+1)
    transitions=0;detmin=10**12
    for n in (32,96):
        for table in g.cb._tables(n):
            for obs in table:
                detmin=min(detmin,min(abs(a*d-b*c)for a,b,c,d in obs))
        for i in range(128):
            xs=[1-2*(i%2)]*n if i<2 else rng.choice([-1,1],size=n).tolist()
            clk=g.cb.Circuit(n);log=[]
            for s in xs:
                log.append((s,clk.positive.copy(),clk.negative.copy()));clk.feed(s)
            p,m=clk.positive,clk.negative
            for state in reversed(log):
                v,p,m=z.undo24(n,p,m)
                assert (v,p,m)==state
                transitions+=1
    assert detmin>0
    # Rounding the final integer pair to F64 is not safe.
    x=[1]*96
    for j in (42,45):x[j]=-1
    seq=(x,x[::-1])
    y=[tuple(a[8] for a in g.cb._integer(s)) for s in seq]
    assert y[0]!=y[1] and tuple(map(float,y[0]))==tuple(map(float,y[1]))
    assert all(z.unroll(96,*p)==s for p,s in zip(y,seq))
    try:z.unroll(96,y[0][0]+1,y[0][1]);raise AssertionError('corrupt')
    except ValueError:pass
    return dict(edges=edges,distinct=len(pairs),min_det=detmin,all24_steps=transitions,
         float64_collision=dict(n=96,neg_positions=[[i for i,k in enumerate(s)if k<0]for s in seq],
           pair_hex=[float(a).hex()for a in y[0]],exact_delta_bits=[abs(a-b).bit_length()for a,b in zip(*y)]))

def sample(obj,n,x):
    t=cpu();h,A,_=g.guard.batch(x,g.cells,g.c)
    fees=8+8*np.all(np.where(h['parent']>0,1,-1)[:,None]*A[:,:,1]>0,axis=1)
    bases=h['edited'].astype('i1')
    v2=cpu()-t;t=cpu()
    data=[(int(a),int(f),*g.cb._integer(s))for s,a,f in zip(x,bases,fees)]
    inte=cpu()-t
    for s,(_,_,p,m)in zip(x,data):
        assert z.unroll(n,p[8],m[8])==s.tolist()
        assert z.cursor(p[3],m[3])==(n,int((s>0).sum()))
    out=dict(rows=len(x),v2_batch_cpu_us_per_row=v2/len(x)*.001,
        masses_cpu_us_per_row=inte/len(x)*.001)
    for pol in ('count','edge'):
        cold=[];fw=[];lazy=[];lw=[]
        active=[];actions=[];touched=0
        for j,(s,(a,f,p,m))in enumerate(zip(x,data)):
            # Alternate execution order. Baseline runs feed on all rows.
            for mode in (j%2,1-j%2):
                if mode==0:
                    w=wall();t=cpu();gate=gate_for(s,pol)
                    y,c=obj.finish(gate,a,f,p,m)
                    cold.append(cpu()-t);fw.append(wall()-w)
                else:
                    w=wall();t=cpu()
                    v,d=obj.end(n,pol,a,f,p,m)
                    lazy.append(cpu()-t);lw.append(wall()-w)
            assert v==y and c==d
            if c[0]:
                old,_=gate.finish(a,f,p,m,g.cells,g.c)
                assert old==y
            touched+=int(c[3]>1)
            active.append(bool(c[0]));actions.append(v)
        act=np.array(active);allrows=np.ones_like(act)
        out[pol]=dict(active=int(act.sum()),original_active_replays=int(act.sum()),mismatches=0,
            deferrals=touched,edits=int(sum(np.array(actions)!=bases)),
            active_only_lazy=timing(lazy,lw,act),all_lazy=timing(lazy,lw,allrows),
            all_eager=timing(cold,fw,allrows),ratio=float(sum(cold)/sum(lazy)),
            decision_sha=hashlib.sha256(np.array(actions,'i1').tobytes()).hexdigest())
    return out

if __name__=='__main__':
    gp_lite.build()
    r=dict(seed=SEED,pairs=4096,inverse=stress(),timing_columns=['mean','median','p95','p99','max'])
    obj=z.Terminal(g.cells,g.c)
    data=g.cd.draw(np.random.default_rng(SEED),r['pairs'])
    for n in (32,96):
        r[str(n)]=sample(obj,n,g.cd.rows(data,n)[1])
        print(n,r[str(n)],flush=True)
    out=Path(sys.argv[2])/'gp_undo.json'
    s=(json.dumps(r,indent=1,sort_keys=True,allow_nan=False)+'\n').encode()
    out.write_bytes(s)
    print(r['inverse'],len(s),hashlib.sha256(s).hexdigest())
