"""Separate full-capacity witness, no role table is changed."""
from pathlib import Path
from hashlib import sha256
from time import monotonic_ns
import sys,json
import numpy as np
if __package__:
    from . import hia_child as h, hia_child_pft as pft
else:
    import hia_child as h, hia_child_pft as pft


def extreme(n):
    # Signed Walsh parity with maximum supported coefficient magnitude. Column zero is all +12.
    i=np.arange(n)
    signs=np.asarray([12 if j.bit_count()%2==0 else -12 for j in range(n)],dtype=np.int64)
    return signs[i[:,None]&i[None,:]]


def run(root):
    start=monotonic_ns()
    n=1024-h.m.act.J
    w=extreme(n)
    bank=h.m.Bank(root,"0.1B",w)
    old=bank.digest()
    q,err,latent=h.read(bank)
    h.need(np.array_equal(q,w) and bank.actions()==bank.ref and old==bank.digest(),"capacity")
    obs=pft.field(bank,latent,q)
    addr=bank.x.astype(float)
    dots=addr@addr.T
    np.fill_diagonal(dots,-2.)
    max_dot=float(np.max(dots))
    h.need(max_dot<.500001,"address separation")
    rejected=[]
    for shape in ((1018,1),(1,1018)):
        try:
            h.m.Bank(root,"0.1B",np.zeros(shape,np.int64))
        except ValueError as exc:
            h.need(str(exc)=="capacity","wrong rejection")
            rejected.append(list(shape))
        else:
            raise ValueError("oversized matrix admitted")
    return dict(schema="hia.child.limit.v1",physical=old,table=h.fingerprint(q),size=list(w.shape),error=err,
                source=sha256(Path(__file__).read_bytes()).hexdigest(),field=obs,max_pair_cosine_f32_dot=max_dot,
                act=bank.ref,rejected=rejected,elapsed_ns=monotonic_ns()-start)


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,indent=2))
