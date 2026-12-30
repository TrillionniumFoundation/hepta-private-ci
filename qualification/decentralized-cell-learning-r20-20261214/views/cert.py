"""Post-hoc numerical check of sufficient stopping conditions on the strictest panel."""
from sweeps import *

def contrast(g,i):
    return np.sqrt(np.maximum(0,np.diag(g)[i,None]+np.diag(g)[None,:]-2*g[i]))

def check_fold(tr,te,f,B):
    checked={s:np.zeros((len(te),3),bool)for s in STEPS}
    summary={s:np.zeros((len(te),27))for s in STEPS}
    for bit in (0,1):
        train=tr[d.X[tr,47]==bit]
        ii=np.flatnonzero(d.X[te,47]==bit);test=te[ii]
        groups=[train[d.source[train]==j]for j in range(4)if j!=f//5]
        ids=d.choose(sum(selector(r)for r in groups),256)
        a=d.feat(d.X[train],ids);b=B[train];y=d.Y[train]
        x=d.feat(d.X[test],ids);z=B[test]
        shards=[(csr_matrix(d.feat(d.X[r],ids)),csr_matrix(B[r]),d.Y[r])for r in groups]
        center=np.column_stack((a,b));query=np.column_stack((x,z))
        reference=(query@invmul(reg(center.T@center),center.T@y)).argmax(1)
        h,g=reg(a.T@a),reg(b.T@b)
        c,e=a.T@y,b.T@y
        beta=np.linalg.norm(g,ord=np.inf)
        L=4*np.eye(len(h))+(h-4*np.eye(len(h)))*(4/beta)
        length=np.linalg.norm(query,axis=1)[:,None]
        for step,u,v,s in fit(shards,x,z):
            summary[step][ii]=s
            i=s.argmax(1)
            # These two messages are the most recent B-response and the A-response for the next update.
            ra=h@u-c+sum(aa.T@(bb@v)for aa,bb,_ in shards)
            rb=g@v-e+sum(bb.T@(aa@u)for aa,bb,_ in shards)
            ga,gb=ra.T@ra,rb.T@rb
            base=length*contrast(ga+gb,i)/4
            refined=length*(contrast(ra.T@invmul(L,ra),i)+contrast(gb,i)/2)/2
            margin=s[np.arange(len(ii)),i,None]-s
            margin[np.arange(len(ii)),i]=np.inf
            simple=np.all(margin>base+1e-8,axis=1)
            tighter=np.all(margin>np.minimum(base,refined)+1e-8,axis=1)
            same=i==reference
            assert (simple<=tighter).all()and (tighter<=same).all()
            checked[step][ii]=np.column_stack((simple,tighter,same))
    return summary,checked

def run_cert(tau):
    pins={k:sha((HERE/k).read_bytes())for k in ('cert.py','cert.md','sweeps.json')}
    prior=json.loads((HERE/'sweeps.json').read_bytes())
    assert all(sha((HERE/k).read_bytes())==v for k,v in prior['pins'].items())
    starts=endpoints(tau);corpus=Corpus(tau)
    sums={s:np.zeros((N,3),bool)for s in STEPS}
    with (HERE/'sweeps.csv').open()as f:rows=list(csv.DictReader(f))
    for mode,f,tr,te in corpus.splits():
        if mode!='purge':continue
        tr=isolate(corpus,starts,tr,te)
        assert len(tr)==prior['train'][f]
        scores,status=check_fold(tr,te,f,corpus.B)
        for step,flags in status.items():
            sums[step][te]=flags
            rec=next(r for r in rows if int(r['fold'])==f and r['method']=='s'+str(step))
            p=scores[step].argmax(1)
            assert int((p==d.y[te]).sum())==int(rec['hit'])
        print(f,'verified',flush=True)
    seen=np.zeros(N,bool);record={}
    for step,flags in sums.items():
        simple,tight,same=flags.T
        assert N-int(same.sum())==prior['summaries']['s'+str(step)]['changed']
        seen|=tight
        record[step]=dict(simple=int(simple.sum()),tighter=int(tight.sum()),verified_matching=int(same.sum()),
                          false_certificates=int((tight&~same).sum()),ever_tighter=int(seen.sum()),
                          communication_including_last_check=48*2*step*1342*27)
    assert all(sha((HERE/k).read_bytes())==v for k,v in pins.items())
    return (json.dumps(dict(pins=pins,steps=record),sort_keys=True,indent=2)+'\n').encode()

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    raw=run_cert(Path(sys.argv[1]))
    path=HERE/'cert.json'
    if sys.argv[2:]==['--write']:path.write_bytes(raw)
    assert path.read_bytes()==raw
    print(raw.decode())
