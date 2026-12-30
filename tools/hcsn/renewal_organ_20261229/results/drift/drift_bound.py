"""Additional algebraic and byte-level evidence. Main protocol and comparator code unchanged."""
import os
for tag in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS'):os.environ[tag]='1'
from pathlib import Path
import base64,zlib,sys,json
from hashlib import sha256
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import numpy as np
import drift_guard as g
import drift_world as w


def determinant(A):
    n=len(A)
    B=A.tolist()
    sign=prev=1
    for i in range(n-1):
        if not B[i][i]:
            k=next((k for k in range(i+1,n) if B[k][i]),None)
            if k is None:return 0
            B[i],B[k]=B[k],B[i]
            sign=-sign
        p=B[i][i]
        for j in range(i+1,n):
            a=B[j][i]
            for k in range(i+1,n):
                B[j][k],res=divmod(B[j][k]*p-a*B[i][k],prev)
                w.need(res==0,'integer elimination')
            B[j][i]=0
        prev=p
    return sign*B[-1][-1]


def main():
    raw=(ROOT/'drift_score.json').read_bytes()
    report=json.loads(raw)
    P0,E0,_=w.parts()
    P,E=w.keys(P0),w.keys(E0)
    W=w.parent(P0)
    D=np.frombuffer(zlib.decompress(base64.b64decode(report['delta_le_i32_zlib_base64'])),
                    dtype='<i4').reshape(65,784).astype(np.int64)
    det=determinant(P[:65])
    w.need(det!=0,'first minor')
    cert=g.validate(P,P0,E,E0,W,D)
    w.need(dict(status='commit',**cert)==report['arms']['metric']['receipt'],'recheck')
    w.need(sha256((W+D).astype('<i8').tobytes()).hexdigest()==report['arms']['metric']['hash'],'write')
    # Leverage for an arbitrary edit is unregularized. This section is numerical.
    A=P/w.Q
    X=E/w.Q
    G=A.T@A/len(A)
    V=np.linalg.solve(G,X.T)
    ell=np.sum(V.T*X,axis=1)
    shift=X@(D/w.R)
    burden=np.mean((A@(D/w.R))**2)
    anchor_lower=np.mean(shift**2,axis=1)/ell
    w.need(float(anchor_lower.max())<=burden*(1+1e-9),'leverage')
    v=V[:,0]/ell[0]
    w.need(abs(float(X[0]@v)-1)<1e-8 and abs(float(np.mean((A@v)**2))-1/ell[0])<1e-8,'equality')
    # Budget implication if every old output RMS is at most 1/64 in the slab.
    max_anchor=(9/8)*np.sqrt(ell)/g.RMS_DEN
    # Integer roundoff of nuisance cancellation, separately from real filters.
    data=dict(mean_abs_logit_mean=float(np.mean(np.abs(np.mean(shift,axis=1)))),
              max_abs_logit_mean=float(np.max(np.abs(np.mean(shift,axis=1)))),
              max_abs_mean_old_logit_change=float(np.max(np.abs(np.mean(A@(D/w.R),axis=0)))))
    bounds=dict(min_leverage=float(ell.min()),max_leverage=float(ell.max()),
                min_rms_upper=float(max_anchor.min()),max_rms_upper=float(max_anchor.max()),
                first_unit_cost=float(1/ell[0]),measured_cost=float(np.mean((A@v)**2)),
                actual_old_logit_msd=float(burden),implied_lower=float(anchor_lower.max()))
    return dict(score=sha256(raw).hexdigest(),script=sha256(Path(__file__).read_bytes()).hexdigest(),
                integer_minor_order=65,integer_minor=str(det),leverage=bounds,
                quantized=data,validated=True,service_actions=0)


if __name__=='__main__':print(json.dumps(main(),sort_keys=True,indent=1))
