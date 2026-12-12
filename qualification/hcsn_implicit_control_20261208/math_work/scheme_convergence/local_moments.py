"""Check exact one-step identities and a killed-chain occupation identity.

This is an algebra/finite-matrix audit, not a PDE convergence experiment.
The proof is in README.md. It reads no Torch model and trains nothing.
"""
import hashlib
import json
from pathlib import Path

import numpy as np


def killed_transition(h,dt,velocity,length=2.,drift=-.5,volatility=.25):
    N=round(length/h)
    if N<3 or abs(N*h-length)>1e-12:
        raise ValueError("Uniform finite grid required")
    D=volatility**2/2
    beta=drift-velocity
    up=D/h**2+beta/(2*h)
    down=D/h**2-beta/(2*h)
    kill=2*D/h**2
    Q=np.zeros((N,N))
    for k in range(N):
        if k+1<N:
            Q[k,k+1]+=up
            Q[k,k]-=up
        if k>0:
            Q[k,k-1]+=down
            Q[k,k]-=down
    Q[0,0]-=kill
    Q[-1,-1]-=kill
    P=np.eye(N)+dt*Q
    if P.min()<-1e-14:
        raise ValueError("Rate/CFL domain violated")
    return P,up,down,kill,beta,D


def main():
    rows=[]
    for h in (.05,.025,.0125):
        dt=5*h*h
        for velocity in (-.6,0.,.6):
            P,up,down,kill,beta,D=killed_transition(h,dt,velocity)
            N=len(P)
            edge=np.zeros(N);edge[[0,-1]]=1.
            # Total expected time in either endpoint until eventual absorption.
            occupation=np.linalg.solve(np.eye(N)-P,dt*edge)
            target=h*h/(2*D)
            occupation_error=float(np.max(np.abs(occupation-target)))
            assert occupation_error<2e-11
            location_rows=[]
            for k in (0,N//2,N-1):
                y=(k+.5)*h
                increments=[];probabilities=[]
                if k+1<N:
                    increments.append(h);probabilities.append(dt*up)
                if k>0:
                    increments.append(-h);probabilities.append(dt*down)
                if k==0:
                    increments.append(-h/2);probabilities.append(dt*kill)
                if k==N-1:
                    increments.append(h/2);probabilities.append(dt*kill)
                increments.append(0.);probabilities.append(1-sum(probabilities))
                dy=np.array(increments);prob=np.array(probabilities)
                dx=dy+velocity*dt
                mean=float(prob@dx)
                variance=float(prob@(dx-mean)**2)
                expected_mean=(-.5 if 0<k<N-1 else (-.5+velocity)/2)*dt
                if k==0:
                    expected_var=(1.5*D+beta*h/2)*dt-beta*beta*dt*dt/4
                elif k==N-1:
                    expected_var=(1.5*D-beta*h/2)*dt-beta*beta*dt*dt/4
                else:
                    expected_var=2*D*dt-beta*beta*dt*dt
                assert abs(mean-expected_mean)<1e-14
                assert abs(variance-expected_var)<1e-14
                location_rows.append(dict(relative_position=y,physical_drift=mean/dt,
                     variance_rate=variance/dt,mean_identity_error=abs(mean-expected_mean),
                     variance_identity_error=abs(variance-expected_var)))
            rows.append(dict(h=h,dt=dt,velocity=velocity,
                exact_expected_endpoint_occupation=target,
                dense_occupation_maximum_error=occupation_error,
                minimum_transition_probability=float(P.min()),locations=location_rows))
    root=Path(__file__).parent
    model=root.parent/'qvi_temporal_network/neuron.py'
    out=dict(schema='hcsn.actual-scheme-local-moment-audit.v1',
             scope='Exact transition algebra and finite killed-chain occupation identity; not a proof by simulation',
             cases=len(rows),maximum_occupation_identity_error=max(r['dense_occupation_maximum_error'] for r in rows),
             rows=rows,source_sha256={'local_moments.py':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                                     'neuron.py':hashlib.sha256(model.read_bytes()).hexdigest()})
    dest=root/'LOCAL_MOMENTS.json'
    if dest.exists():raise FileExistsError('Preserve previous audit before rerunning')
    dest.write_text(json.dumps(out,indent=2)+'\n')
    print(json.dumps({k:out[k] for k in ('cases','maximum_occupation_identity_error','source_sha256')},indent=2))


if __name__=='__main__':main()
