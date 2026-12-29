"""P328. Reconstruct pooled sufficient statistics. No records or prediction labels."""
import argparse
from fractions import Fraction as F
import hashlib
import json
import math
import os
from pathlib import Path
import struct

for key in ('OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'OMP_NUM_THREADS', 'BLIS_NUM_THREADS'):
    os.environ[key] = '1'
import numpy as np

FILES = {
    'header.bin': (144, '4725d2798d83a485edd5fbf7eddc8c67ec1503ab7de9f5423877c55fae05b4bb'),
    'p2.bin': (106720, 'e697d4f363228e4a15dd1fe53768206996c676e0ddaf01117f7d9aa3152c6c0f'),
    'p3.bin': (106720, '6141bfe2df33fb7098288a46dd580d1db5d7bae806e51bc600270e5fb5d4f6d1'),
    'p4.bin': (106720, 'ea03962ad3c991cd37775bcf0847d3aaf6295404f016fa6b0ffb4d8ba544dbe1'),
    'model.bin': (11164, 'ec29ebe0b4f0bb0bf7c5f7689ee561a01bac8209c7cf00c457ed247e49a04b5d')
}


def load(root):
    data = {}
    for name, (size, digest) in FILES.items():
        b = (root / name).read_bytes()
        if len(b) != size or hashlib.sha256(b).hexdigest() != digest:
            raise ValueError('P319 receipt mismatch: ' + name)
        data[name] = b
    if data['model.bin'][:144] != data['header.bin']:
        raise ValueError('transform mismatch')
    model = np.frombuffer(data['model.bin'], '<f4', offset=144).reshape(145, 19)
    rows = []
    for i in (2, 3, 4):
        b = data[f'p{i}.bin']
        n = struct.unpack_from('<Q', b)[0]
        a = np.frombuffer(b, '<f8', offset=8)
        if n != 1140 or not np.isfinite(a).all():
            raise ValueError('P319 counts or values')
        g = np.zeros((144, 144))
        r, c = np.triu_indices(144)
        g[r,c] = g[c,r] = a[163:10603]
        rows.append((n, a[:144], a[144:163], g, a[10603:].reshape(144, 19)))
    return rows, model.astype(float)


class Dy:
    """Exact matrix of dyadics, represented by Python integers times 2**(-e)."""
    def __init__(self, a, e=None):
        if e is not None:
            self.a, self.e = a, e
            return
        a = np.asarray(a)
        items = [float(x).as_integer_ratio() for x in a.flat]
        self.e = max(y.bit_length() - 1 for _, y in items)
        self.a = np.array([x << (1 + self.e - y.bit_length()) for x, y in items],
                          dtype=object).reshape(a.shape)

    @property
    def T(self):
        return Dy(self.a.T, self.e)

    def __matmul__(self, other):
        return Dy(self.a @ other.a, self.e + other.e)

    def times(self, n):
        return Dy(self.a * int(n), self.e)

    def __add__(self, other):
        e = max(self.e, other.e)
        return Dy(self.a * (1 << (e-self.e)) + other.a * (1 << (e-other.e)), e)

    def __sub__(self, other):
        return self + other.times(-1)

    def upper_norm(self):
        return sqrt_up(F(int((self.a**2).sum()), 1 << (2*self.e)))


def outward(x, sign=1):
    v = float(x)
    if sign*(F(v)-x) < 0:
        return math.nextafter(v, sign*math.inf)
    return v


def sqrt_up(x):
    if not x:
        return 0.0
    return outward(F(math.isqrt((x.numerator << 320) // x.denominator) + 1, 1 << 160))


class Cert:
    """Post-check candidates against the exact dyadic packet moments, not a float A."""
    def __init__(self, rows, L, A):
        n = sum(row[0] for row in rows)
        self.n = n
        self.k = Dy(np.zeros(L.shape))
        self.b = Dy(np.zeros((len(L), len(rows[0][2]))))
        for m, mean, freq, g, c in rows:
            u = Dy(np.r_[mean, 1][:,None])
            self.k += Dy(np.pad(g, ((0,1), (0,1)))) + (u @ u.T).times(m)
            self.b += Dy(np.pad(c, ((0,1), (0,0)))) + (u @ Dy(freq[None,:])).times(m)
        scales = np.diag(L)
        D = Dy(np.diag(np.r_[scales[:-1], 0]))
        self.a100 = self.k.times(100) + (D.T @ D).times(n)
        Q = np.eye(len(L))
        Q[-1,:-1] = -L[-1,:-1]
        self.q = Dy(Q)
        self.r = np.array([((b << 96) + a - 1)//a
                           for a,b in (float(t).as_integer_ratio() for t in scales)], dtype=object)
        Y = np.linalg.cholesky(A - (n/200)*np.eye(len(A)))
        ell = Dy(L)
        P = Dy(Y.T) @ ell
        E = self.a100.times(2) - (ell.T @ ell).times(n) - (P.T @ P).times(200)
        M = self.q.T @ E @ self.q
        row_norm = (abs(M.a)*np.outer(self.r,self.r)).sum(axis=1).max()
        self.lower = F(n,200) - F(int(row_norm), 200 << (M.e + 192))
        if self.lower <= 0:
            raise ArithmeticError('no certified curvature floor')

    def residual(self, beta):
        R = self.q.T @ (self.a100 @ Dy(beta) - self.b.times(100))
        R2 = F(int(((R.a*self.r[:,None])**2).sum()), 10000 << (2*(R.e + 96)))
        gap = R2/self.lower
        return dict(normal_residual_fro_upper=sqrt_up(R2),
                    standardized_parameter_fro_upper=sqrt_up(gap/self.lower),
                    sum_ridge_gap_upper=outward(gap),
                    conditional_score_l2_rms_upper=sqrt_up(gap/self.n))

    def moments(self, S, T):
        s, t = Dy(S), Dy(T)
        return dict(raw_gram_fro_upper=(s.T @ s - self.k).upper_norm(),
                    raw_rhs_fro_upper=(s.T @ t - self.b).upper_norm())


def eig(g):
    vals, vecs = np.linalg.eigh((g+g.T)/2)
    vals, vecs = vals[::-1], vecs[:,::-1]
    tol = max(0., float(vals[0])) * np.finfo(float).eps * (len(g)+1)
    k = int((vals > tol).sum())
    return vals, vecs, k, dict(cutoff=float(tol), retained=k,
        smallest=float(vals[-1]), largest=float(vals[0]),
        negative_count=int((vals < 0).sum()), negative_mass=float(-vals[vals < 0].sum()),
        below_negative_cutoff=int((vals < -tol).sum()))


def err(a, ref):
    delta = a-ref
    norm = float(np.linalg.norm(delta))
    den = float(np.linalg.norm(ref))
    return dict(fro=norm, max_abs=float(abs(delta).max()), rel_fro=norm/den if den else None)


def match32(b, model):
    return int(np.sum(b.astype('<f4').view('<u4') == model.astype('<f4').view('<u4')))


def analyze(rows, model):
    n = sum(m for m,*_ in rows)
    d, q = rows[0][1].size, rows[0][2].size
    mu = sum(m*u for m,u,*_ in rows)/n
    v = sum(m*v for m,_,v,*_ in rows)/n
    G = sum(g+m*np.outer(u-mu,u-mu) for m,u,_,g,_ in rows)
    C = sum(c+m*np.outer(u-mu,y-v) for m,u,y,_,c in rows)
    counts = np.rint(n*v)
    if not np.allclose(counts, n*v, atol=1e-8, rtol=0) or counts.sum()!=n or min(counts)<=0:
        raise ValueError('positive integral indicators required')
    YtY = np.diag(counts)
    K = np.pad(G, ((0,1),(0,1))) + n*np.outer(np.r_[mu,1],np.r_[mu,1])
    B = np.vstack((C,np.zeros(q))) + n*np.outer(np.r_[mu,1],v)
    scale = np.sqrt(np.maximum(G.diagonal(),0)/n)
    scale[scale < 1e-6] = 1
    L = np.diag(np.r_[scale,1])
    L[-1,:-1] = mu
    Gz, Cz = G/np.outer(scale,scale), C/scale[:,None]
    Kz = np.pad(Gz, ((0,1),(0,1)))
    Kz[-1,-1] = n
    Bz = np.vstack((Cz,n*v))
    tau = n/100
    ridge = np.diag(np.r_[np.full(d,tau),0])
    A = Kz+ridge
    theta = np.linalg.solve(A,Bz)
    beta = np.linalg.solve(L,theta)
    cert = Cert(rows,L,A)
    rounded = beta.astype('<f4').astype(float)
    drift = L @ (rounded-beta)
    absolute = float(np.linalg.norm(rounded-beta))
    ref = dict(compare_to_packet_model=err(beta,model), matched_words=match32(beta,model),
        words=int(beta.size), rounding=err(rounded,beta), rounded_vs_packet_model=err(rounded,model),
        standardized_rounding_fro=float(np.linalg.norm(drift)),
        score_l2_rms_rounding=float(np.sqrt(max(0.,(drift*(Kz@drift)).sum()/n))),
        top_two_sufficient_gap_per_unit_raw_design_norm=2*absolute,
        certified_curvature_lower=outward(cert.lower,-1),
        solve64=cert.residual(beta), rounded32=cert.residual(rounded), packet_model=cert.residual(model))
    vals, V, k0, spec = eig(Gz)
    lam = np.maximum(vals,0)
    tr = lam.sum()
    p = lam[lam>0]/tr if tr else np.array([])
    spec.update(rank_including_intercept=k0+1, removed_at_cutoff=d-k0,
        feature_stable_rank=float(tr/lam[0]) if tr else 0.,
        feature_participation_ratio=float(1/(p@p)) if tr else 0.,
        feature_entropy_rank=float(np.exp(-p@np.log(p))) if tr else 0.,
        ridge_df_including_intercept=float(1+(lam/(lam+tau)).sum()),
        relative_rank={str(t):int((lam > t*lam[0]).sum()) for t in [1e-6,1e-8,1e-10,1e-12,1e-14]})
    arrays = dict(K=K, B=B, YtY=YtY, Kz=Kz, Bz=Bz, L=L, n=n, scale=scale, mu=mu,
                  beta=beta, prior=v, tau=tau, eigenvalues=vals)

    def compare(Z,T,full):
        S = Z@L
        gamma = np.linalg.solve(Z.T@Z+ridge,Z.T@T)
        candidate = np.linalg.solve(L,gamma)
        result = dict(rows=len(Z), bytes_dense_f64_st=int(S.nbytes+T.nbytes),
            raw_gram=err(S.T@S,K), raw_rhs=err(S.T@T,B), standardized_gram=err(Z.T@Z,Kz),
            standardized_rhs=err(Z.T@T,Bz), label_gram=err(T.T@T,YtY),
            objective_constant_to_add=float(np.trace(YtY-T.T@T)),
            standardized_parameters=err(gamma,theta), raw_parameters=err(candidate,beta),
            fp32_words_matched_to_packet_model=match32(candidate,model), bounds=cert.residual(candidate))
        if full:
            result['exact_packet_moments'] = cert.moments(S,T)
            result['rounded_bounds'] = cert.residual(candidate.astype('<f4').astype(float))
        return S, result

    sweep = []
    for k in sorted({min(i,k0) for i in (0,8,16,32,64,96,128,k0)}):
        root = np.sqrt(vals[:k])
        Z = np.zeros((k+1,d+1))
        Z[:-1,:-1] = root[:,None]*V[:,:k].T
        Z[-1,-1] = math.sqrt(n)
        T = np.vstack(((V[:,:k].T @ Cz)/root[:,None], math.sqrt(n)*v))
        S, item = compare(Z,T,k==k0)
        item.update(feature_rank=k,
                    tail_spectral=float(np.max(abs(vals[k:]),initial=0)),
                    fraction_positive_trace_kept=float(lam[:k].sum()/tr) if tr else 1.)
        sweep.append(item)
    arrays.update(S=S, T=T, S_standard=Z)
    m = len(S)
    Q = np.eye(m)
    if m>1:
        h = Q[-1,:] - 1/math.sqrt(m)
        Q -= 2*np.outer(h,h)/(h@h)
    Su, Tu = math.sqrt(m/n)*Q@S, math.sqrt(m/n)*Q@T
    Su[:,-1] = 1
    arrays.update(S_unit=Su, T_unit=Tu)
    unit = dict(rows=m, weight=n/m, gram=err((n/m)*(Su.T@Su),K), rhs=err((n/m)*(Su.T@Tu),B))
    U = Cz/np.sqrt(counts)
    within = Gz-U@U.T
    w,Vw,r,wspec = eig(within)
    Z2 = np.zeros((q+r,d+1))
    Z2[:q,:d] = U.T
    Z2[:q,-1] = np.sqrt(counts)
    Z2[q:,:d] = np.sqrt(w[:r])[:,None]*Vw[:,:r].T
    T2 = np.vstack((np.diag(np.sqrt(counts)),np.zeros((r,q))))
    S2, aug = compare(Z2,T2,True)
    aug.update(within=wspec, indicator_residual_l2=float(np.linalg.norm(Cz.sum(axis=1))),
               max_count_rounding=float(abs(counts-n*v).max()))
    arrays.update(S_aug=S2,T_aug=T2,S_aug_standard=Z2)
    return dict(samples=n, participants=[m for m,*_ in rows], design_columns=d+1, targets=q,
                dense_f64_design_and_target_bytes=n*(d+1+q)*8,
                packed_per_participant=8*(1+d+q+d*(d+1)//2+d*q),
                reference=ref, spectrum=spec, truncations=sweep,
                unit_intercept=unit, augmented=aug), arrays


def main():
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument('root', type=Path)
    a.add_argument('--npz', type=Path, help='optional new local file for solver comparison')
    args = a.parse_args()
    report, arrays = analyze(*load(args.root))
    report.update(files=FILES, numpy=np.__version__, script_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    result = json.dumps(report, allow_nan=False, sort_keys=True, indent=2)
    if args.npz:
        with args.npz.open('xb') as f:
            np.savez(f, **arrays)
    print(result)


if __name__ == '__main__':
    main()
