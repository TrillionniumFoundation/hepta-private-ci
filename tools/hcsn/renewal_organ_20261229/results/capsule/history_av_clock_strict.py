"""A strict task-level seventh-order disagreement using entirely synthetic time bins."""
import hashlib,json,runpy,sys
from pathlib import Path
P=Path(__file__).resolve().parent

def pin(name,digest):
    f=P/name
    if hashlib.sha256(f.read_bytes()).hexdigest()!=digest:raise ValueError(name)
    return f

sparse=runpy.run_path(str(pin("history_av_clock_sparse.py","8e5f3cedd7029f7c4e23828f1db47dc6af6f0ed613f3344a0c98cb38f8f70a51")))
original=runpy.run_path(str(pin("history_av_clock_witness.py","69c534733fae4941246fa14411e67a0c56340754df525574fad8fcf8847f500a")))
bank=json.loads(pin("history_av_clock_sparse.json","46771a4bbe00c32eef2d7c558708d7c723e87eab0e3b339671b27b160c881586").read_bytes())
rows=sparse["read"](bytes.fromhex(bank["field_hex"]),bank["field_sha256"])
clock,np,ref,need=(original[k] for k in ("clock","np","ref","need"))
SEED=396880211

def search(native):
    r=np.random.default_rng(SEED)
    base=r.integers(1,255,(1536,24,4),dtype=np.int64)
    base[:,:21,1]=base[:,:21,0]
    symbols=clock.symbols(base)
    signed=ref["direct"](symbols)
    v=ref["project"](signed)[0]
    need(not np.any(v[:,:-2]))
    v=v[:,-2:]
    for key in rows:
        word=sparse["inverse"](key)
        if len(word)!=21:continue
        x=base[0].copy()
        x[:3,2]=[100,99,100]
        x[3:,2]=100+np.cumsum(word)
        s=clock.symbols(x[None])
        need(s[0,:,2,0].tolist()==word)
        a=ref["direct"](s)
        b=ref["truncated"](s,7,[7])[7]
        shift=4*(b[0,-2:,2]-a[0,-2:,2]).sum(1)
        if not np.any(shift):continue
        amp=4*(a[0,-2:,2].sum(1)-signed[:,-2:,3].sum(2))
        # A proposal assumes no other discrepant stream. Verification recomputes all twelve.
        truth=v@amp.T
        candidate=truth+(v@shift)[:,None]
        flips=np.argwhere(np.sign(truth)*np.sign(candidate)<0)
        for i,j in flips[:20]:
            u=x.copy()
            u[:,:2]=base[i,:,:2]
            u[:,3]=base[j,:,3]
            z=clock.symbols(u[None])
            y=ref["direct"](z)
            a,b=ref["project"](y)
            c,d=ref["project"](ref["truncated"](z,7,[7])[7])
            if int((a*b).sum())==0:continue
            if int(np.sign((a*b).sum()))*int(np.sign((c*d).sum()))>=0:continue
            check=original["verify"](u,7,native)
            fixed=y.copy()
            for m in range(4):
                for j in range(3):
                    for t in range(1,22):
                        k,w=sparse["key"](z[0,:t,m,j])
                        fixed[0,t-1,m,j]=w*rows.get(k,0)
            need(np.array_equal(ref["truncated"](z,7,[7])[7]+fixed,y))
            need(np.array_equal(ref["truncated"](z,9,[9])[9],y))
            return dict(seed=SEED,case=check,candidate_terms=2,repaired=True,ninth_exact=True,
                        changed=int((fixed!=0).sum()),synthetic_only=True,receipt=native.receipt())
    raise ValueError("no witness found")

if __name__=="__main__":
    n=original["driver"]["Native"](Path(sys.argv[1]))
    clock.emit(Path(sys.argv[2]),search(n))
