"""Check every argmax against exact dyadic products, and test a wrong-layout control."""
from pathlib import Path
from hashlib import sha256
import sys
import json
from bridge import SOURCE_PINS
from local_owner import need, Q
from ridge import nearest_even


def scale(values):
    pairs=[float(v).as_integer_ratio() for v in values]
    den=max(v for u,v in pairs)
    return [u*(den//v) for u,v in pairs],den


def check(teacher):
    for k,v in SOURCE_PINS.items():
        need(sha256((teacher/k).read_bytes()).hexdigest()==v,'selection '+k)
    sys.path.insert(0,str(teacher.resolve()))
    import traces
    rows,_=traces.records(["train","test"])
    import learner as le
    np=le.np
    artifact=Path(__file__).resolve().parent
    rust=json.loads((artifact/'RUST.json').read_text())['domains']
    frozen=json.loads((teacher/'dev.json').read_text())['selection']
    spl=json.loads((teacher/'manifest.json').read_text())['ids']
    data={dm:le.Sets(dm,rows,grp['train']) for dm,grp in spl.items()}
    out={}
    for dm,d in data.items():
        G,H=le.mass(*d.batch(d.train('gs')))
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
        out[dm]=dict(rows=len(exact),classes=n,margins=len(exact)*(n-1),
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
