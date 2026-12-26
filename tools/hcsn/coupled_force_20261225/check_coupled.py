"""Independent dense source-count and force-coupled filter checks."""
import hashlib
import json
from pathlib import Path
import platform
from time import perf_counter
import numpy as np
import scipy
from scipy.linalg import expm, expm_frechet
from coupled import CoupledWrite, Grid, Observation, PersistentWrite, load_curves
from em import expected_event_counts
from check import reference_rates

LOWER=np.array([0.,-.5,-.5,0.,0.])
UPPER=np.array([.8,.5,.5,1.,1.])


def fixture():
    rng=np.random.default_rng(2026122580)
    x=np.concatenate((np.ones((4,3,1)),rng.uniform(-.35,.35,(4,3,2))),axis=-1)
    symbols=np.array([[-1,1,-1,1],[1,-1,1,-1],[-1,-1,1,-1],[1,1,-1,1]])
    return Observation(x,rng.uniform(.12,.6,(4,3)),symbols,np.array([1,1,-1,-1]))


def dense(model, weights):
    cells,size=model.grid.cells,2*model.grid.cells
    values=np.zeros((model.n,size))
    derivative=np.zeros((model.n,model.dim))
    counts=np.empty((model.n,model.steps,cells,3))
    for n in range(model.n):
        transitions,marks,directions=[],[],[]
        reset=np.zeros((size,size))
        for symbol in range(2):
            reset[symbol*cells:(symbol+1)*cells,symbol*cells+model.grid.reset_index]=1.
        for j in range(model.steps):
            q=np.zeros((size,size))
            dq=np.zeros((model.dim,size,size))
            tilted=np.zeros((cells,3,size,size))
            for i in range(cells):
                feature=np.r_[model.X[n,j,:model.input_dim],-model.call[i],-model.put[i]]
                u,d,du,dd=reference_rates(model.grid,feature@weights)
                for symbol in range(2):
                    source=symbol*cells+i
                    destinations=[symbol*cells+min(i+1,cells-1),
                        symbol*cells+i-1 if i else model.match[n,j+1]*cells+model.grid.reset_index,source]
                    q[source,source]-=u+d
                    dq[:,source,source]-=(du+dd)*feature
                    for c,(destination,rate) in enumerate(zip(destinations,[u,d,model.grid.uniform_rate-u-d])):
                        tilted[i,c,source,destination]+=rate
                        if c < 2:
                            q[source,destination]+=rate
                            dq[:,source,destination]+=(du if c==0 else dd)*feature
            dt=model.durations[n,j]
            before=reset if model.memory=="restart" and j else np.eye(size)
            transitions.append(before@expm(dt*q))
            directions.append([before@expm_frechet(dt*q,dt*t,compute_expm=False) for t in dq])
            marks.append([[before@expm_frechet(dt*q,dt*t,compute_expm=False) for t in row] for row in tilted])
        forward=[np.eye(size)[model.match[n,0]*cells+model.grid.reset_index]]
        for p in transitions:
            forward.append(forward[-1]@p)
        backward=[None]*model.steps+[np.r_[np.zeros(cells),np.ones(cells)]]
        for j in range(model.steps-1,-1,-1):
            backward[j]=transitions[j]@backward[j+1]
        values[n]=forward[-1]
        evidence=forward[-1]@backward[-1]
        for j in range(model.steps):
            for d in range(model.dim):
                derivative[n,d]+=forward[j]@directions[j][d]@backward[j+1]
            for i in range(cells):
                for c in range(3):
                    counts[n,j,i,c]=forward[j]@marks[j][i][c]@backward[j+1]/evidence
    evidence=values[:,cells:].sum(axis=1)
    gradient=-(derivative/evidence[:,None]).sum(axis=0)+model.lam*weights
    return values.reshape(model.n,2,cells),gradient,counts


def fd(function, weights):
    answer=np.empty_like(weights)
    for j in range(len(weights)):
        e=np.eye(len(weights))[j]*1e-4
        answer[j]=(-function(weights+2*e)+8*function(weights+e)-8*function(weights-e)+function(weights-2*e))/12e-4
    return answer


def run():
    output=Path(__file__).with_name("CHECKS.json")
    if output.exists():
        raise FileExistsError("fresh evidence path required")
    started=perf_counter()
    curves=load_curves()
    rows,traces,hessians=[],[],[]
    rng=np.random.default_rng(2026122581)
    for memory in ["persistent","restart"]:
        model=CoupledWrite(fixture(),Grid(.1,8,.3,.4,2.),curves,memory=memory)
        for weights in [np.array([.52,.3,-.2,.4,.7]),np.array([.25,-.3,.2,.7,.4])]:
            actual,tangent,_=model.state(weights,gradient=True)
            reference,grad,counts=dense(model,weights)
            posterior=model.source_counts(weights)
            _,actual_grad=model.objective_gradient(weights)
            score=model.surrogate(weights,posterior["counts"])[1]
            errors=dict(probability=float(np.max(abs(actual-reference))),
                dense_gradient=float(np.max(abs(actual_grad-grad))),
                counts=float(np.max(abs(counts-posterior["counts"]))),
                fisher=float(np.max(abs(score-actual_grad))),
                finite_difference=float(np.max(abs(actual_grad-fd(model.objective,weights)))))
            assert max(errors.values()) < 2e-8 and errors["counts"] < 3e-10
            rows.append(dict(memory=memory,weights=weights.tolist(),errors=errors))
            for _ in range(3):
                point=rng.uniform(LOWER+.02,UPPER-.02)
                columns=[]
                for j in range(model.dim):
                    e=np.eye(model.dim)[j]*1e-5
                    plus=model.surrogate(point+e,posterior["counts"])[1]
                    minus=model.surrogate(point-e,posterior["counts"])[1]
                    columns.append((plus-minus)/2e-5)
                h=np.column_stack(columns)
                asym=float(np.max(abs(h-h.T)))
                eigen=np.linalg.eigvalsh((h+h.T)/2)
                assert asym < 2e-8 and eigen[0] >= model.lam-2e-7
                hessians.append(dict(memory=memory,eigenvalues=eigen.tolist(),asymmetry=asym))
        for initial in [np.array([.4,0.,0.,.3,.3]),np.array([.7,-.4,.4,.8,.8])]:
            weights=initial.copy()
            trace=[model.objective(weights)]
            updates=[]
            for _ in range(20):
                weights,audit=model.em_step(weights,LOWER,UPPER)
                updates.append(audit)
                trace.append(model.objective(weights))
            assert max(np.diff(trace)) <= 0 and trace[-1] < trace[0]-1e-5
            traces.append(dict(memory=memory,initial=initial.tolist(),objectives=trace,updates=updates,
                               final_parameters=weights.tolist()))
        baseline=PersistentWrite(fixture(),model.grid,lam=model.lam,memory=memory)
        weights=np.array([.3,.2,-.1])
        coupled_weights=np.r_[weights,0.,0.]
        a,_,_=model.state(coupled_weights)
        b,_,_=baseline.state(weights)
        count_error=float(np.max(abs(model.source_counts(coupled_weights)["counts"].sum(axis=2)
                                -expected_event_counts(baseline,weights)["counts"])))
        state_error=float(np.max(abs(a-b)))
        assert max(count_error,state_error)<3e-11
        rows.append(dict(memory=memory,constant_field_reduction=dict(count_error=count_error,state_error=state_error)))
    result=dict(status="passed",scope="frozen_financial_curves_source_dependent_truncated_finite_CTMC",
        rows=rows,hessians=hessians,monotone_traces=traces,
        source_sha256={p.name:hashlib.sha256(p.read_bytes()).hexdigest()
            for p in [Path(__file__).with_name(n) for n in ["check_coupled.py","coupled.py","CURVES.json"]]},
        environment=dict(python=platform.python_version(),numpy=np.__version__,scipy=scipy.__version__),
        seconds=perf_counter()-started)
    output.write_text(json.dumps(result,indent=2,sort_keys=True,allow_nan=False)+"\n")
    print(json.dumps(dict(status=result["status"],dense_rows=4,hessians=len(hessians),
        em_updates=sum(len(t["updates"]) for t in traces),seconds=result["seconds"],
        max_count_error=max(r["errors"]["counts"] for r in rows if "errors" in r),
        max_fisher_error=max(r["errors"]["fisher"] for r in rows if "errors" in r)),indent=2))


if __name__=="__main__":
    run()
