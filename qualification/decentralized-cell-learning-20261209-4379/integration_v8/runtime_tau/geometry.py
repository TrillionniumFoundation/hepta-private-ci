"""Label-free exact rank witness, dictionary kernel and Q24 dot-product distortion."""
from pathlib import Path
import json,hashlib,math,tarfile,sys
import numpy as np
from threadpoolctl import threadpool_limits
root=Path(__file__).resolve().parent
read=lambda f:json.loads((root/f).read_bytes())
sha=lambda b:hashlib.sha256(b).hexdigest()

def rank_mod(M,p):
    assert 1<p<2**31 and all(p%k for k in range(2,math.isqrt(p)+1))
    A=M%p
    rank=0
    residue=1
    for j in range(A.shape[1]):
        candidates=np.flatnonzero(A[rank:,j])
        if not len(candidates): continue
        i=int(candidates[0])+rank
        if i!=rank:
            A[[i,rank]]=A[[rank,i]]
            residue=-residue
        diag=int(A[rank,j])
        residue=residue*diag%p
        A[rank,j:]=A[rank,j:]*pow(diag,-1,p)%p
        A[rank+1:,j:]=(A[rank+1:,j:]-A[rank+1:,j,None]*A[rank,j:])%p
        assert A[rank,j]==1 and not A[rank+1:,j].any()
        rank+=1
    return rank,residue if rank==len(M) else 0

def main():
    ev=read('VERIFIED.json')
    q=(root/'q24.bin').read_bytes()
    assert sha(q)==ev['q24_sha256']
    n=168
    with tarfile.open(root/'qwen_route_service.tar.xz') as archive:
        b=archive.extractfile('LAST_TOKEN.f32le').read()
        assert sha(b)==ev['raw_sha256']
    raw=np.frombuffer(b,dtype='<f4').astype(np.float64).reshape(n,1024)
    x=np.array([r/math.sqrt(math.fsum(float(a)**2 for a in r)) for r in raw])
    qint=np.frombuffer(q,dtype='<i4').astype(np.int64).reshape(n,1024)
    cap=int(np.max(abs(qint)))
    assert cap<=2**24 and 1024*cap*cap<=2**58
    G=qint@qint.T
    assert np.array_equal(G,G.T)
    pos=np.triu_indices(n)
    packed=G[pos].astype('<i8').tobytes()
    rebuilt=np.empty_like(G)
    rebuilt[pos]=np.frombuffer(packed,dtype='<i8')
    rebuilt[(pos[1],pos[0])]=rebuilt[pos]
    assert np.array_equal(G,rebuilt)
    p=2147483647
    rank,det=rank_mod(G,p)
    h=qint/2**24
    K=G.astype(np.float64)/2**48
    sigma=np.linalg.svd(h,compute_uv=False)
    delta=math.sqrt(1024)/2**25
    gap=2*delta+delta**2
    assert np.max(np.linalg.norm(x-h,axis=1))<=delta+1e-14
    observed=float(np.max(abs(x@x.T-K)))
    assert observed<=gap+1e-14
    # Squared integer distances are exact even when subtracting nearly parallel vectors.
    norm=G.diagonal()
    d2=norm[:,None]+norm-2*G
    np.fill_diagonal(d2,2**62)
    pair=tuple(int(z) for z in np.unravel_index(d2.argmin(),d2.shape))
    minimum=math.sqrt(int(d2[pair]))/2**24
    assert minimum>2*delta
    out=dict(source=sha(Path(__file__).read_bytes()),q24_sha256=ev['q24_sha256'],
             protocol_sha256=sha((root/'GEOMETRY_PROTOCOL.json').read_bytes()),numpy=np.__version__,
             raw_dictionary_bytes=len(q),packed_gram_bytes=len(packed),
             packed_gram_sha256=sha(packed),int64_coordinate_bound=cap,
             worst_possible_absolute_intermediate=1024*cap*cap,
             prime=p,mod_rank=rank,determinant_mod_prime=det,full_rank=(rank==n),
             min_singular_value=float(sigma[-1]),max_singular_value=float(sigma[0]),
             numeric_condition=float(sigma[0]/sigma[-1]) if sigma[-1]>0 else None,
             q24_l2_upper=delta,normalized_kernel_entry_upper=gap,
             max_observed_kernel_delta=observed,closest_pair=pair,minimum_q24_distance=minimum,
             min_fp_normalized_distance_lower=minimum-2*delta,
             cholesky_max_entry_error=None,labels_used=0)
    if rank==n:
        L=np.linalg.cholesky(K)
        out['cholesky_max_entry_error']=float(np.max(abs(L@L.T-K)))
        assert out['cholesky_max_entry_error']<1e-10
    with (root/'GEOMETRY.json').open('x') as f:json.dump(out,f,indent=2)
    print(out)
if __name__=='__main__':
    with threadpool_limits(limits=1):main()
