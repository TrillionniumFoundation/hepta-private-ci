"""Check every argmax against exact dyadic products, and test a wrong-layout control."""
from pathlib import Path
from hashlib import sha256
import sys
import json
from bridge_q30 import SOURCE_PINS,EXTRA
from rust_replay import encode
from local_owner import need, Q
from ridge import nearest_even


def scale(values):
    pairs=[float(v).as_integer_ratio() for v in values]
    den=max(v for u,v in pairs)
    return [u*(den//v) for u,v in pairs],den


def check(teacher):
    for k,v in {**SOURCE_PINS,**EXTRA}.items():
        need(sha256((teacher/k).read_bytes()).hexdigest()==v,'selection '+k)
    sys.path.insert(0,str(teacher.resolve()))
    import federated as le
    rows,_=le.records(["train","test"])
    np=le.np
    artifact=Path(__file__).resolve().parent
    rust=json.loads((artifact/'RUST_Q30.json').read_text())['domains']
    prior=json.loads((artifact.parent/'adapter'/'RUST.json').read_text())['domains']
    anchor=json.loads((artifact.parent/'adapter'/'WITHDRAW_Q30.json').read_text())['domains']
    frozen=json.loads((teacher/'dev.json').read_text())['selection']
    spl=json.loads((teacher/'manifest.json').read_text())['ids']
    data={dm:le.Sets(dm,rows,grp['train']) for dm,grp in spl.items()}
    out={}
    for dm,d in data.items():
        train=d.train('gs')
        z=np.zeros(768*769//2+768*len(d.acts),dtype=np.int64)
        bound=0
        for p in d.full:
            idx=np.array([i for i in train if d.keys[i][0]==p])
            part=np.rint(le.vec(*le.mass(*d.batch(idx)))*2**30).astype(np.int64)
            bound+=int(abs(part).max())
            need(bound<2**53,'aggregate')
            z+=part
        need(sha256(z.astype('<i8').tobytes()).hexdigest()==anchor[dm]['base_aggregate'],'statistics')
        G,H=le.unpack(z/2**30,768,len(d.acts))
        W=le.direct(G,H,frozen[dm]['gs'])
        _,U,_=d.judge('test')
        width,n=W.shape
        U=U.tocsr(copy=True)
        U.sum_duplicates()
        U.sort_indices()
        need(width==768 and U.shape[1]==width and n==len(d.acts),'shape')
        weights,Dw=scale(W.reshape(-1))
        Dx=max(float(v).as_integer_ratio()[1] for v in U.data)
        def scaled(value):
            u,v=float(value).as_integer_ratio()
            return u*(Dx//v)
        Wq=np.array([nearest_even(Q*v,Dw) for v in weights],dtype='int64').reshape(width,n)
        Xq=U.copy()
        Xq.data=np.fromiter((nearest_even(Q*scaled(v),Dx) for v in U.data),dtype='int64')
        need(width*int(abs(Wq).max())*int(abs(Xq.data).max())<2**63,'integer safety')
        # Reconstitute both old and new observation-byte commitments from one common Xq.
        for run in (prior[dm],rust[dm]):
            for batch in run['batches']:
                a=batch['start']
                obs=[dict(request_id='tau-'+dm+'-'+str(i),features_q24=Xq[i].toarray().ravel().tolist())
                     for i in range(a,a+batch['rows'])]
                data=encode(dict(schema='hepta.native.masked-cell-head-replay.v1',
                                 expected_head_digest=run['head'],observations=obs))
                need(sha256(data).hexdigest()==batch['observation_sha256'],'observation')
        def logits(mat):
            pre=Xq@mat
            return np.sign(pre)*(abs(pre)//Q)
        native=logits(Wq)
        wrong=logits(Wq.reshape(n,width).T)
        hash_i64=lambda arr:sha256(arr.astype('<i8').tobytes()).hexdigest()
        need(hash_i64(native)==rust[dm]['logits'],'native logits')
        D=Dw*Dx
        smallest=None
        max_error=0
        min_gap=None
        exact=[]
        for i,(start,end) in enumerate(zip(U.indptr[:-1],U.indptr[1:])):
            table=[(scaled(U.data[j]),n*int(U.indices[j])) for j in range(start,end)]
            scores=[sum(v*weights[k+c] for v,k in table) for c in range(n)]
            best=max(scores)
            gap=best-sorted(scores)[-2]
            exact.append(scores.index(best))
            need(gap>0 and exact[-1]==int(native[i].argmax()),'ranking changed')
            if min_gap is None or gap<min_gap:min_gap=gap
            for j,value in enumerate(scores):
                error=abs(value*Q-int(native[i,j])*D)
                max_error=max(error,max_error)
                if j==exact[-1]:continue
                # Lower bound on the signed exact lead using the actual quantization residual.
                lead=best-value
                margin_q=int(native[i,exact[-1]])-int(native[i,j])
                residual=abs(lead*Q-D*margin_q)
                slack=D*margin_q-residual
                if smallest is None or slack<smallest:smallest=slack
        need(smallest>0 and hash_i64(np.asarray(exact))==rust[dm]['argmax'],'gap')
        out[dm]=dict(common_input_batches=len(rust[dm]["batches"]),rows=len(exact),classes=n,margins=len(exact)*(n-1),
                     exact_argmax_matches=len(exact),
                     untransposed_control_changes=int((wrong.argmax(axis=1)!=native.argmax(axis=1)).sum()),
                     max_absolute_error_ratio=[max_error,D*Q],
                     min_real_gap_ratio=[min_gap,D],min_positive_slack_ratio=[smallest,D*Q],
                     native_logits_sha256=hash_i64(native),exact_argmax_sha256=hash_i64(np.asarray(exact)))
    return out


if __name__=='__main__':
    print(json.dumps(dict(domains=check(Path(sys.argv[1])),
                          scope='exact arithmetic on stored binary floating point coefficients and inputs',
                          aggregate_only=True),sort_keys=True,indent=2))
