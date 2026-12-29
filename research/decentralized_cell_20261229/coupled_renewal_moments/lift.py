"""Positive 30-state moments for two phase-coupled renewal cells.

Fixed hazard tables depend on the joint ready phase, not on counts or on an
unobserved controller. This is a research numerical profile.
"""
import math
import numpy as np
from scipy.linalg import expm

G = ((0,0),(0,1),(1,1))
T = ((0,0),(0,1),(1,0),(1,1))


def normalized_schedule(segments):
    rows=[]
    for duration,hazards in segments:
        hazards=np.asarray(hazards,dtype=np.float64).copy()
        if (isinstance(duration,bool) or not math.isfinite(duration) or duration<0
                or hazards.shape!=(4,2) or not np.isfinite(hazards).all()
                or np.any(hazards<0) or np.any(hazards>1)):
            raise ValueError('finite nonnegative duration and 4x2 hazards in [0,1] required')
        rows.append((float(duration),hazards))
    if not rows or len(rows)>128 or sum(row[0] for row in rows)>128:
        raise ValueError('at most 128 fixed segments and total neural time at most 128')
    return tuple(rows)


def generator(hazards,eta,weights):
    q=np.exp(-eta);a=-np.expm1(-eta)
    matrix=np.zeros((30,30),dtype=np.float64)
    for phase in range(4):
        for cell in range(2):
            ready=bool(phase & (1<<cell))
            rate=float(hazards[phase,cell]) if ready else .5
            target=phase ^ (1<<cell)
            for index,(i,j) in enumerate(G):
                attenuation=q[cell]**((i==cell)+(j==cell)) if ready else 1.
                matrix[4*index+target,4*index+phase]+=rate*attenuation
                matrix[4*index+phase,4*index+phase]-=rate
            for index,(i,j) in enumerate(T):
                alpha=q[cell] if ready and i==cell else 1.
                loss=a[cell] if ready and j==cell else 0.
                block=3+index;g=G.index(tuple(sorted((i,j))))
                matrix[4*block+target,4*block+phase]+=rate*alpha
                matrix[4*block+target,4*g+phase]+=rate*alpha*loss
                matrix[4*block+phase,4*block+phase]-=rate
            if ready:
                g=G.index((cell,cell));t=3+T.index((cell,cell))
                mean_source=rate*weights[cell]*a[cell]
                matrix[28,4*g+phase]+=mean_source
                matrix[28,4*t+phase]+=mean_source
                matrix[29,4*g+phase]+=rate*(weights[cell]*a[cell])**2
                for other in range(2):
                    block=3+T.index((cell,other))
                    matrix[29,4*block+phase]+=2*rate*weights[cell]*weights[other]*a[cell]
    return matrix


def moment_lift(segments,eta,weights=(.3,.7),initial=(.18,.12,.42,.28)):
    schedule=normalized_schedule(segments)
    eta=np.asarray(eta,dtype=np.float64);weights=np.asarray(weights,dtype=np.float64)
    initial=np.asarray(initial,dtype=np.float64)
    if (eta.shape!=(2,) or not np.isfinite(eta).all() or np.any(eta<=0) or np.any(eta>32)
            or weights.shape!=(2,) or not np.isfinite(weights).all() or np.any(weights<0)
            or math.fsum(weights)!=1. or initial.shape!=(4,)
            or not np.isfinite(initial).all() or np.any(initial<0)
            or abs(math.fsum(initial)-1.)>1e-14):
        raise ValueError('positive two eta<=32, probability weights and joint ready distribution required')
    state=np.zeros(30,dtype=np.float64)
    for index in range(3):state[4*index:4*(index+1)]=initial
    for duration,hazards in schedule:
        state=expm(duration*generator(hazards,eta,weights))@state
        if not np.isfinite(state).all():raise FloatingPointError('nonfinite coupled moments')
    mean,second=map(float,state[28:30])
    g=np.array([state[4*i:4*(i+1)].sum() for i in range(3)])
    t=np.array([state[4*(3+i):4*(4+i)].sum() for i in range(4)])
    z_mean=np.array([g[0]+t[0],g[2]+t[3]])
    weighted_z=float(weights@z_mean)
    weighted_z2=float(weights[0]**2*g[0]+2*weights[0]*weights[1]*g[1]+weights[1]**2*g[2])
    variance_reward=second-mean*mean;variance_pgf=weighted_z2-weighted_z**2
    raw=variance_reward if mean<=.5 else variance_pgf
    conservation=abs(mean+weighted_z-1.)
    tolerance=2e-12
    if (state.min() < -tolerance or not -tolerance<=mean<=1+tolerance
            or not -tolerance<=second<=mean+tolerance or not -tolerance<=raw<=.25+tolerance
            or conservation>tolerance):
        raise FloatingPointError('coupled moment invariants outside numeric tolerance')
    return dict(mean=mean,second_moment=second,variance=max(0.,raw),
        raw_variance_reward=variance_reward,raw_variance_pgf=variance_pgf,
        variance_formula='reward' if mean<=.5 else 'pgf',variance_clamped=raw<0,
        cross_pgf=float(g[1]),marginal_pgf=z_mean.tolist(),conservation_error=conservation,
        lifted_state=state.tolist(),weights=weights.tolist(),eta=eta.tolist(),initial=initial.tolist(),
        segments=[dict(duration=d,hazards=h.tolist()) for d,h in schedule],
        payoff_interval=[0.,1.],payoff='sum_i w_i(1-exp(-eta_i*N_i))',
        recovery_rates=[.5,.5],state_dimension=30,numerical_tolerance=tolerance,
        certified_roundoff_bound=None,production_adoption=False)
