"""Fresh synthetic development audit. No benchmark scores/labels are opened."""
import sys,hashlib,time,json,subprocess,platform
from pathlib import Path
import numpy as np
ROOT=Path(sys.argv[1]).resolve()
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(ROOT),str(ROOT.parent)]
import gp_bound as g, gp_port as port, gp_fast as f
from math import comb
from itertools import product,combinations
from time import process_time_ns as cpu,perf_counter_ns as wall
SEED=8635122907631
SIZE=4096

def gate_for(x,policy):
    a=port.RankGate(len(x),policy)
    for s in x.tolist():a.feed(s)
    return a
def timing(c,w,which):
    z={}
    for name,y in (('cpu',c),('wall',w)):
        t=np.asarray(y)[which]*.001
        if len(t):
            z[name+'_us']=[round(float(v),4)for v in [t.mean(),*np.percentile(t,[50,95,99,100])]]
    return z

def audit_col(obj,gate,a):
    n=gate.n
    neg,r,d=gate.address(a)
    x=port.group(n,neg,r%d,gate.policy)
    keys,vals=obj.audit(gate,a)
    bits=np.unpackbits(keys.view('u1'),axis=1,bitorder='little')
    assert not np.any(bits[:,n:]) and np.array_equal(x,1-2*bits[:,:n].astype('i1'))
    h,acts,v=g.guard.batch(x,g.cells,g.c)
    # The common neutral normalizer cancels. Test both lean scalar ACTs.
    den=v['wh'][:,:2].sum(1)
    margins=np.c_[h['parent']/den,acts[:,:,1]]
    e=np.abs(margins-vals[:,2:])
    u,w=g.cb._masses(x)
    pair=np.c_[u.sum(1),w.sum(1)]
    err=np.max(abs(vals[:,:2]/pair-1))
    probes=np.unique(np.r_[0,len(x)-1,r//d,np.argmin(abs(margins[:,0])),np.argmax(pair.sum(1))])
    ex=0.
    for j in probes:
        p,m=port.exact(x[j])
        ex=max(ex,abs(vals[j,0]/float(p)-1),abs(vals[j,1]/float(m)-1))
    signflip=int(np.sum((margins>0)!=(vals[:,2:]>0)))
    assert e.max()<1.e-10 and max(err,ex)<1.e-11
    safe=(abs(vals[:,2:])>np.array([1.e-6,1.e-9,1.e-9]))
    assert not np.any(((margins>0)!=(vals[:,2:]>0))&safe)
    return [len(x),len(probes),err,ex,float(e[:,0].max()),float(e[:,1:].max()),signflip]

def bench(obj,guarded,n,X):
    t0=cpu()
    h,A,_=g.guard.batch(X,g.cells,g.c)
    fees=8+8*np.all(np.where(h['parent']>0,1,-1)[:,None]*A[:,:,1]>0,axis=1)
    bases=h['edited'].astype('i1')
    prep=(cpu()-t0)/1e9
    t0=cpu()
    data=[(int(a),int(b),*g.cb._integer(x))for a,b,x in zip(bases,fees,X)]
    exact=(cpu()-t0)/1e9
    report={'n':n,'rows':len(X),'batch_v2_s':prep,'all_integer_s':exact}
    for policy in ('edge','count'):
        cold_ns=[];wall_ns=[];pcost=[]
        fast_ns=[];fw_ns=[];fcost=[]
        decisions=[];compared=[];audit=[]
        feeds=0;defer=[];stress=[]
        for ix,(x,(a,b,p,m))in enumerate(zip(X,data)):
            t=cpu();gate=gate_for(x,policy);feeds+=cpu()-t
            if ix%37==0:gate=port.RankGate.resume(gate.snapshot())
            w=wall();t=cpu()
            old,c0=gate.finish(a,b,p,m,g.cells,g.c)
            cold_ns.append(cpu()-t);wall_ns.append(wall()-w)
            w=wall();t=cpu()
            y,c1=obj.finish(gate,a,b,p,m)
            fast_ns.append(cpu()-t);fw_ns.append(wall()-w)
            assert y==old,(policy,n,ix,y,old,c0,c1)
            pcost.append(c0);fcost.append(c1);decisions.append(y)
            if c0[0]:
                if ix%2==0 and len(audit)<12:audit.append(audit_col(obj,gate,a))
                if len(defer)<3:
                    t=cpu()
                    y2,c2=guarded.finish(gate,a,b,p,m)
                    dur=(cpu()-t)/1e3
                    assert y2==y and c2[3]==2 and c2[4]==c0[0]
                    defer.append(dur)
        F=np.array(fcost);P=np.array(pcost)
        active=P[:,0]>0
        assert np.all(active==(F[:,3]!=-1))
        gains=np.array(decisions)!=bases
        r=dict(edits=int(sum(gains)),active_rows=int(sum(active)),
          decision_sha=hashlib.sha256(np.array(decisions,'i1').tobytes()).hexdigest(),
          mismatches=0,feeds_s=feeds/1.e9,cold_peer_ACT_exact=P.sum(0).tolist(),
          fast_columns_mass_ACT=F[:,:3].sum(0).tolist(),
          rc={str(i):int(sum(F[:,3]==i))for i in np.unique(F[:,3])},
          max_col=int(max(P[:,0])),max_scan=int(max(F[:,1])),max_acts=int(max(F[:,2])),
          forced_deferrals_cpu_us=defer,
          audit_rows=int(sum(t[0] for t in audit)),exact_peers=int(sum(t[1] for t in audit)),
          max_mass_float_exact_and_margin_lead_error=np.array(audit).max(0)[2:6].tolist(),
          actual_unguarded_port_sign_changes=int(sum(t[-1]for t in audit)),
          timings={})
        for label,ix in [('active',active),('selected',gains),('beaten',active&~gains),('all',np.ones_like(active))]:
            if not ix.any():continue
            r['timings'][label]=dict(
             reference=timing(cold_ns,wall_ns,ix),fast=timing(fast_ns,fw_ns,ix),
             mean_cpu_ratio=float(np.sum(np.asarray(cold_ns)[ix])/np.sum(np.asarray(fast_ns)[ix])))
        report[policy]=r
        print(n,policy,r['active_rows'],r['edits'],r['rc'],r['timings']['active'],r['max_mass_float_exact_and_margin_lead_error'],flush=True)
    return report

def static():
    # k=(3,0,2), all three possible rearrangements. Truth fixed negative vs positive.
    X=np.ones((3,96),'i1')
    X[:,:3]=-1;X[:,-3:]=-1;X[np.arange(3),np.arange(93,96)]=1
    p,_,_,_=g.tail.select(X,g.cells,g.c,g.bank)
    rows=[]
    for x,(a,b,*_) in zip(X,p):
        p1,m1=g.cb._integer(x)
        e=gate_for(x,'edge')
        assert e.address(int(a))[-1]==0
        z=e.finish(int(a),8,p1,m1,g.cells,g.c)[0]
        rows.append([int(a),int(b),int(z)])
    assert any(y!=z for a,y,z in rows)
    return {'length':96,'negative_counts':[3,0,2],'rearrangements_v2_v3_edge':rows}

def stress(obj):
    from math import prod
    z=[]
    for n in (32,96):
        for mode in ('edge','count'):
            widths=port.shapes(n,mode)
            sizes=[]
            for counts in product(*(range(w+1)for w in widths)):
                if 2*sum(counts)>=n:continue
                total=prod(comb(w,k)for w,k in zip(widths,counts))
                d=total//512
                if d:sizes.append(((total+d-1)//d,counts,total))
            L,counts,N=max(sizes)
            gate=port.RankGate(n,mode);gate.t=n;gate.k=list(counts)
            col=audit_col(obj,gate,1)
            assert L==col[0]
            z.append(dict(n=n,policy=mode,largest_column=L,counts=counts,group_capacity=N,check=col))
    return z

if __name__=='__main__':
    assert sys.byteorder=='little'
    t=cpu();f.build();cc_time=(cpu()-t)/1e9
    t=cpu();obj=f.Fast(g.cells,g.c);init=(cpu()-t)/1e9
    guarded=f.Fast(g.cells,g.c,guard_margin=8.)
    paths=['gp_port.py','gp_bound.py','gp_fast.py','gp_fast.c','gp_fast_test.py']
    r=dict(seed=SEED,pairs=SIZE,compiler=subprocess.check_output(['/usr/bin/cc','--version']).decode().splitlines()[0],
       python=platform.python_version(),numpy=np.__version__,flags=f.FLAGS,table_bytes=obj.bytes,
       setup_cpu_excl_compile_s=init,source_sha={n:hashlib.sha256((HERE/n).read_bytes()).hexdigest() for n in paths},
       table_sha=[hashlib.sha256(a.tobytes()).hexdigest()for a in (*obj.mats.values(),obj.bank)],
       timing_columns=['mean','median','p95','p99','max'],static_counterexample=static(),maxima=stress(obj))
    print(r['static_counterexample'],r['maxima'],flush=True)
    d=g.cd.draw(np.random.default_rng(SEED),SIZE)
    for n in (32,96):r[str(n)]=bench(obj,guarded,n,g.cd.rows(d,n)[1])
    out=Path(sys.argv[2])/'gp_speed.json'
    s=(json.dumps(r,indent=1,sort_keys=True,allow_nan=False)+'\n').encode()
    out.write_bytes(s)
    print(len(s),hashlib.sha256(s).hexdigest())
