"""Ex-post necessary gate changes and finite-word feasibility. No live mutation."""
from experiment import *
from fractions import Fraction as Q
from copy import deepcopy
def integers(A):
    ratios=[float(x).as_integer_ratio()for x in A.ravel()];d=max(b for a,b in ratios)
    return np.array([a*(d//b)for a,b in ratios],dtype=object).reshape(A.shape),d
def main():
    assert all(sha(ROOT/f)==v for f,v in FILES.items())
    w={k[5:]:v for k,v in np.load(ROOT/'R14/interaction/weights.npz').items()if k.startswith('edit_')}
    old=np.load(ROOT/'R14/interaction/pred.npz')
    data={k:read(k)for k in 'NDYWXZ'}
    patches=np.load(OUT/'patch.npz');head=patches['candidate']
    assert np.array_equal(block(w),patches['parent'])
    samples=[];slots={};legal=[];ref=[];arr=[];orig=[]
    for k,x in data.items():
        decode(x,w);E=np.c_[x.e,np.ones(x.nt)];samples.append(E)
        archived=old['edit_'+('A'if k in 'ND' else k)+'_S'][x.select,0]
        assert np.array_equal(archived>=.90,x.p>=.90)
        orig.extend(archived)
        y=pay(x)[x.ix];known=np.isfinite(y).all((1,2))
        for i,d in enumerate(x.day):
            f=known[i] and any(all(a*Q(float(g))-Q(float(s))>Q(1,2) for g,s in y[i]) for a in (1,-1))
            slots.setdefault((k,int(d)),[]).append(len(legal));legal.append(f);ref.append((k,i));arr.append(known[i])
    orig=np.array(orig);legal=np.array(legal);known=np.array(arr);X=np.vstack(samples)
    thr=[];tau=[]
    for k in data:
        day_results=[]
        for (panel,d),ids in slots.items():
            if panel!=k:continue
            r=dict(panel=k,day=d,n=len(ids),complete=int(known[ids].sum()),eligible=int((known[ids]&(orig[ids]>=.9)).sum()),
                   upper=max([orig[i]for i in ids if known[i]],default=0),lower=max([orig[i]for i in ids if legal[i]],default=0))
            day_results.append(r);thr.append(r)
        lo,hi=[sorted(r[v]for r in day_results)[-3]for v in ['lower','upper']]
        assert lo==hi;tau.append(dict(panel=k,critical=lo,as_hex=float(lo).hex(),strictly_above=float(np.nextafter(lo,np.inf))))
    write=save;write('gate_days',thr);write('gate_critical',tau)
    origw=np.r_[w['gate_1'][:,0],w['gate_0']];assert len(origw)==130
    xx,E=integers(X)
    uq,W=integers(np.r_[origw,.9]);u=uq[:-1];bar=uq[-1]*E
    baseline=xx@u
    assert np.array_equal(baseline>=bar,orig>=.90)
    D=slots['D',20798];assert all(baseline[i]<bar for i in D)
    # No successful controller can execute at an unavailable slot. Filter those in the necessary bound.
    valid=[i for i in D if known[i]]
    order={i:sorted(range(130),key=lambda j:(-abs(xx[i,j]),j))for i in valid}
    out=[];tr=[];witness={}
    edits={};d0=hashlib.sha256(origw.tobytes()).hexdigest()
    # Roster order follows data. Every tested sparse edit is stored for independent replay.
    for sparsity in range(1,131):
        lo,i,M=min((Q((bar-baseline[i])**2,W*W*den),i,den) for i in valid
                   if (den:=sum(xx[i,j]**2 for j in order[i][:sparsity]))>0)
        a=order[i][:sparsity];v=np.asarray([int(h) if j in a else 0 for j,h in enumerate(xx[i])],dtype=object)
        c=bar-baseline[i];delta=c*v
        assert Q(delta@delta,M*M*W*W)==lo
        z=xx@(M*u+delta)
        assert z[i]==M*bar
        chosen=(z>=M*bar)
        # Independent eligibility for a positive-through-every-lag 3-day construction per panel.
        counts={k:sum(any(chosen[j]and legal[j] for j in ids)for (h,d),ids in slots.items()if h==k)for k in data}
        assert min(counts.values())>=3
        # F64 implementation adds 1e-12 to the target margin before storage.
        cand=origw.copy()
        for j in a:cand[j]=float(Q(u[j],W)+(Q(c,W*E)+Q(1,10**12))*Q(v[j]*E,M))
        norm2=sum((Q(b)-Q(a0))**2 for a0,b in zip(origw,cand))
        assert np.sum(cand!=origw)<=sparsity and norm2>=lo and norm2-lo<Q(1,10**12)
        edits['k'+str(sparsity)]=cand
        # Keep the gate and its downstream values coherent. Frozen encoder and all other blocks untouched.
        revised=dict(w);revised['gate_1']=cand[:-1,None];revised['gate_0']=cand[-1:]
        actual=[];shift=0
        for k,x in data.items():
            base=x.p.copy()
            update=deepcopy(x);decode(update,revised)
            assert np.array_equal(base,x.p)
            actual.extend(update.p>=.9)
            shift+=int(np.sum((x.p>=.9)!=(update.p>=.9)))
            if sparsity in (1,2,4,8,16,32,64,130):
                for tag,V in [('parent',block(w)),('edited',head)]:
                    z=predict(update,V)
                    b=tape(update,action(update,z));prior_actions=tape(x,action(x,predict(x,V)))
                    r=stresses(update,pay(x),{'parent':prior_actions,'gate_changed':b})[0][1]
                    tr.append(dict(sparsity=sparsity,direction=tag,**r))
        ac=np.array(actual);assert np.array_equal(ac,chosen)
        assert hashlib.sha256(origw.tobytes()).hexdigest()==d0
        rec=dict(sparsity=sparsity,row=ref[i][1],largest_axis=a[0],l2_lower=math.sqrt(float(lo)),
                 l2_stored=math.sqrt(float(norm2)),squared_gap=float(norm2-lo),support=int((cand!=origw).sum()),
                 eligible_changes=shift,activated=int(np.sum((orig<.9)&ac)),deactivated=int(np.sum((orig>=.9)&~ac)),
                 min_robust_days=min(counts.values()))
        out.append(rec);witness[str(sparsity)]=dict(exact_squared=str(lo),stored_squared=str(norm2),indices=a,day_counts=counts)
    write('gate_curve',out);write('gate_execution',tr)
    np.savez_compressed(OUT/'gate_words.npz',**edits,parent=origw)
    report('gate_proof',dict(frozen_data=True,oracle_only=True,source_unchanged=all(sha(ROOT/f)==v for f,v in FILES.items()),
        source_hash=d0,editable=130,threshold_word=float(.9).hex(),E=str(E),W=str(W),
        critical=min(v['critical']for v in tau),words=sha(OUT/'gate_words.npz'),cases=witness))
if __name__=='__main__':main()
