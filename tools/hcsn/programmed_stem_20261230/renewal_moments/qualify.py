"""Independent raw-moment arithmetic, edge cases and non-identification examples."""
import json,math,sys
from decimal import Decimal as D, localcontext
from pathlib import Path
import numpy as np
HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from paths import timeline,J,check


def dec(x):
    return D.from_float(float(x))


def raw_action(z,d,h,K):
    """Apply the generator to 1, x_i, x_i*x_j by drift and actual jump increments."""
    mass = z[0]
    m,U = z[1:5],z[5:]
    n = [D(0)]*21
    k,r = D('.75'),D('.5')
    n[1] = k*(d*mass+h*m[1]/4-m[0])
    for j in range(4):
        value = k*(d*m[j]+h*U[4+j]/4-U[j])
        n[5+j] += value
        n[5+4*j] += value
    for v,g,a in (([0,-1,1,0],D(0),h),([0,1,0,1],r,-r)):
        # Intensity K*(g+a*A), jump v/K.
        intensity = g*mass+a*m[1]
        mixed = [g*m[j]+a*U[4+j] for j in range(4)]
        for i,u in enumerate(v):
            if not u:
                continue
            n[i+1] += u*intensity
            for j,w in enumerate(v):
                n[5+4*i+j] += u*mixed[j]+(u*w)*intensity/K
                n[5+4*j+i] += u*mixed[j]
    return n


def oracle(z,d,h,dt,K):
    """Decimal Taylor action with substeps <= 1/4 and degree 64."""
    if dt == 0:
        return z
    pieces = math.ceil(dt*4)
    s = dec(dt)/pieces
    for _ in range(pieces):
        check(max(map(abs,z))<128,'Taylor input norm')
        term = z
        for j in range(1,65):
            term = [v*s/j for v in raw_action(term,dec(d),dec(h),K)]
            z = [x+y for x,y in zip(z,term,strict=True)]
    return z


def compare(seq,m0,C0,K):
    m,C = m0.copy(),C0.copy()
    peak = dict(mean=0.,cov=0.,semigroup=0.,count_formula=0.,residual=0.,
                nonzero_invK_error=0.)
    def update(k,x):
        peak[k] = max(peak[k],float(np.max(abs(x))))
    with localcontext() as ctx:
        ctx.prec = 80
        z = [D(1)]+list(map(dec,m))+[dec(C[i,j])+dec(m[i])*dec(m[j])
                                      for i in range(4) for j in range(4)]
        for d,h,dt in seq:
            op = J.segment(d,h,dt)
            p,V = J.step(op,m,C,K)
            a = .5/(.5+h)
            f = h*(a*dt+(m[1]-a)*(-math.expm1(-(.5+h)*dt))/(.5+h))
            update('count_formula',p[2]-m[2]-f)
            sub = J.segment(d,h,dt/2)
            q,U = J.step(sub,*J.step(sub,m,C,K),K)
            update('semigroup',q-p)
            update('semigroup',U-V)
            if dt>1e-8 and h>1e-8:
                inv,err,_ = J.residual(op,m,C,V)
                update('residual',err)
                update('nonzero_invK_error',inv-1/K)
            z = oracle(z,d,h,dt,K)
            update('mean',p-np.array(z[1:5],float))
            centered = [z[5+4*i+j]-z[1+i]*z[1+j] for i in range(4) for j in range(4)]
            update('cov',V-np.array(centered,float).reshape(4,4))
            m,C = p,V
    check(max(peak.values())<2.e-12,'raw-moment control')
    return peak


def counterexamples():
    m = np.array([.375,1.,0.,0.])
    Z = np.zeros((4,4))
    op = J.segment(.35,.25,2.)
    _,V = J.step(op,m,Z,4)
    # Replacing all firing/recovery covariance by a diagonal proxy is infeasible.
    diagonal = np.diag(V.diagonal())
    inv,err,energy = J.residual(op,m,Z,diagonal)
    lost = float(np.linalg.norm(diagonal@J.INVARIANT))
    check(err>0 and lost>0, 'failed conservation example')
    # Same mean, different initial covariance. Ignoring inheritance distorts K.
    p = np.array([.375,.5,0.,0.])
    C = np.diag([0.,.25,0.,0.])
    _,U = J.step(op,p,C,4)
    yes,_,_ = J.residual(op,p,C,U)
    no,bad,_ = J.residual(op,p,Z,U)
    check(abs(yes-.25)<1.e-12 and abs(no-.25)>1.e-3,'missing initial law')
    # Two distinct K=4 initial laws on the same lattice with equal first two moments.
    vals = np.arange(5)/4
    pmf = np.array([[1,4,6,4,1],[2,0,12,0,2]])/16
    moment = pmf @ np.stack([vals**i for i in range(1,5)],axis=1)
    check(np.array_equal(moment[0,:3],moment[1,:3]) and moment[0,3]!=moment[1,3],
          'moment non-identification')
    # Inseparable clusters of 4 units with shared jumps across 4 clusters,
    # 16 physical units but only 4 independent chains.
    _,W = J.step(op,m,Z,16)
    check(np.allclose(V,4*W), 'cluster example')
    return dict(diagonal_covariance=dict(invK=inv,innovation=energy,
        projected_error=err,invariant_error=lost),
        missing_initial_covariance=dict(true_invK=yes,wrong_invK=no,misfit=bad),
        moments_1_to_4=moment.tolist(), shared_quartets=dict(physical=16,independent=4,
        ready_var_independent_16=float(W[1,1]),ready_var_clusters_4=float(V[1,1])))


def limits():
    out = []
    K,d,h = 4,.25,.25
    a = .5/(.5+h)
    va = a*(1-a)/K
    ba = .75*h/4*va/(.75+.5+h)
    expected = np.array([va,ba,h/4*ba,(.5**2+h**2)/(.5+h)**2])
    for t in [100.,10000.,1.e6]:
        m,C = J.step(J.segment(d,h,t),np.array([.375,1.,0.,0.]),np.zeros((4,4)),K)
        now = np.array([C[1,1],C[0,1],C[0,0],K*C[2,2]/m[2]])
        out.append(dict(t=t,observed=now.tolist(),max_invariant_error=float(
            np.max(abs(C@J.INVARIANT))),min_eigenvalue=float(np.linalg.eigvalsh(C).min())))
    return dict(expected=expected.tolist(),finite_time=out)


def negative():
    m = np.array([.375,1.,0.,0.])
    C = np.zeros((4,4))
    op = J.segment(.35,.25,1.)
    trials = {
       'duration':lambda:J.segment(.35,.25,-1.),
       'duration_max':lambda:J.segment(.35,.25,1.e7),
       'infinite_h':lambda:J.segment(.35,np.inf,1.),
       'drive':lambda:J.rates(1.1),
       'fractional_K':lambda:J.step(op,m,C,1.5),
       'zero_K':lambda:J.step(op,m,C,0),
       'boolean_K':lambda:J.step(op,m,C,True),
       'lattice':lambda:J.step(op,np.array([.375,.3,0.,0.]),C,4),
       'invalid_variance':lambda:J.step(op,m,np.eye(4),4),
       'zero_time':lambda:J.residual(J.segment(.35,.25,0.),m,C,C),
       'no_innovation':lambda:J.residual(J.segment(.35,0.,1.),m,C,C)}
    guards = {}
    for k,fn in trials.items():
        try:
            fn()
        except ValueError as e:
            guards[k] = str(e)
    check(len(guards)==len(trials),'guard')
    return guards


def run(weights):
    i,x = timeline(weights)
    seq = [(*J.rates(float(v)),2.) for v in x]
    examples = [(0.,0.,0.),(0.,0.,1.),(.75,1.,1.),(.25,.25,2.),
                (.25,.25-1.e-13,2.),(.25,.25+1.e-13,2.),(.25,.25,1.e-12)]
    m = np.array([.375,1.,0.,0.])
    diag = compare(seq,m,np.zeros((4,4)),4)
    # B=.25+.5*A, A either 0 or 1 with equal probability.
    v = np.array([.5,1.,0.,0.])
    controls = compare(examples,np.array([.5,.5,0.,0.]),np.outer(v,v)*.25,4)
    return dict(index=i, authored=diag,synthetic=controls,synthetic_sequence=examples,
        local_taylor_bound=128*math.exp(1.5)*1.5**65/math.factorial(65),
        counterexamples=counterexamples(),limits=limits(),negative=negative())


if __name__ == '__main__':
    result = run(Path(sys.argv[1]))
    with Path(sys.argv[2]).open('x') as out:
        json.dump(result,out,sort_keys=True,indent=1)
        out.write('\n')
    print(json.dumps(result))
