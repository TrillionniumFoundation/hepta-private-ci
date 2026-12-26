"""Independent dense marked-count, score, convexity and monotonicity checks."""
import hashlib
import json
import os
from pathlib import Path
import platform
from time import perf_counter
import numpy as np
import scipy
from scipy.linalg import expm, expm_frechet
from persistent import Grid, Observation, PersistentWrite
from check import reference_rates
from em import expected_event_counts, surrogate_value_gradient, em_step


def dense_count_reference(model, weights):
    """Full CTMC marked derivative: each direction is Lambda*S_c, including self marks."""
    counts = np.empty((model.n,model.steps,3))
    evidence = np.empty(model.n)
    cells, size = model.grid.cells, 2*model.grid.cells
    reset = np.zeros((size,size))
    for symbol in range(2):
        reset[symbol*cells:(symbol+1)*cells,symbol*cells+model.grid.reset_index] = 1
    for sample in range(model.n):
        transitions, directions = [], []
        for j in range(model.steps):
            up,down,_,_ = reference_rates(model.grid,model.X[sample,j]@weights)
            upper,lower = np.zeros((size,size)),np.zeros((size,size))
            for symbol in range(2):
                for i in range(cells):
                    source = symbol*cells+i
                    upper[source,symbol*cells+min(i+1,cells-1)] = 1
                    target = symbol*cells+i-1 if i else model.match[sample,j+1]*cells+model.grid.reset_index
                    lower[source,target] = 1
            q = up*upper+down*lower-(up+down)*np.eye(size)
            marked = [up*upper,down*lower,(model.grid.uniform_rate-up-down)*np.eye(size)]
            time = model.durations[sample,j]
            before = reset if model.memory == "restart" and j else np.eye(size)
            transitions.append(before@expm(time*q))
            directions.append([before@expm_frechet(time*q,time*s,compute_expm=False) for s in marked])
        forward = [np.eye(size)[model.match[sample,0]*cells+model.grid.reset_index]]
        for transition in transitions:
            forward.append(forward[-1]@transition)
        backward = [None]*model.steps+[np.r_[np.zeros(cells),np.ones(cells)]]
        for j in range(model.steps-1,-1,-1):
            backward[j] = transitions[j]@backward[j+1]
        evidence[sample] = forward[-1]@backward[-1]
        for j in range(model.steps):
            for c in range(3):
                counts[sample,j,c] = forward[j]@directions[j][c]@backward[j+1]/evidence[sample]
    return counts,evidence


def fixture():
    rng = np.random.default_rng(2026122570)
    features = rng.uniform(-.35,.35,(4,3,2))
    durations = rng.uniform(.12,.6,(4,3))
    symbols = np.array([[-1,1,-1,1],[1,-1,1,-1],[-1,-1,1,-1],[1,1,-1,1]])
    labels = np.array([1,1,-1,-1])
    return Observation(features,durations,symbols,labels)


def finite_difference(function, weights, step=1e-4):
    result = np.empty_like(weights)
    for j in range(len(weights)):
        d = np.eye(len(weights))[j]*step
        result[j] = (-function(weights+2*d)+8*function(weights+d)
                     -8*function(weights-d)+function(weights-2*d))/(12*step)
    return result


def run():
    out = Path(__file__).with_name("CHECKS_EM.json")
    if out.exists():
        raise FileExistsError("fresh EM evidence destination required")
    started = perf_counter()
    rows, traces, convex = [], [], []
    rng = np.random.default_rng(2026122571)
    for mode in ("persistent","restart"):
        model = PersistentWrite(fixture(),Grid(.1,8,.3,.4,.8),memory=mode)
        for weights in [np.array([.3,-.2]),np.array([-.4,.6]),np.zeros(2)]:
            moment = expected_event_counts(model,weights)
            reference,evidence = dense_count_reference(model,weights)
            error = float(np.max(abs(moment["counts"]-reference)))
            evidence_error = float(np.max(abs(moment["evidence"]-evidence)))
            assert error < 2e-10 and evidence_error < 2e-12
            _,complete_score = surrogate_value_gradient(model,weights,moment["counts"])
            _,observed_score = model.objective_gradient(weights)
            fisher = float(np.max(abs(complete_score-observed_score)))
            fd = finite_difference(model.objective,weights)
            fd_error = float(np.max(abs(fd-observed_score)))
            assert fisher < 2e-10 and fd_error < 2e-8
            qfd = finite_difference(lambda w:surrogate_value_gradient(model,w,moment["counts"])[0],weights)
            qfd_error = float(np.max(abs(qfd-complete_score)))
            assert qfd_error < 2e-8
            rows.append(dict(memory=mode,weights=weights.tolist(),count_error=error,
                evidence_error=evidence_error,fisher_score_error=fisher,observed_fd_error=fd_error,
                surrogate_fd_error=qfd_error,expected_total_count=float(moment["counts"].sum())))
            for _ in range(4):
                candidate = rng.uniform(-.9,.9,2)
                step = 1e-5
                columns = []
                for j in range(2):
                    d = np.eye(2)[j]*step
                    plus = surrogate_value_gradient(model,candidate+d,moment["counts"])[1]
                    minus = surrogate_value_gradient(model,candidate-d,moment["counts"])[1]
                    columns.append((plus-minus)/(2*step))
                hessian = np.column_stack(columns)
                asymmetry = float(np.max(abs(hessian-hessian.T)))
                eigenvalues = np.linalg.eigvalsh((hessian+hessian.T)/2)
                assert asymmetry < 2e-8 and eigenvalues[0] >= model.lam-2e-7
                convex.append(dict(memory=mode,weights=candidate.tolist(),
                                   eigenvalues=eigenvalues.tolist(),asymmetry=asymmetry))
        for initial in [np.zeros(2),np.array([-.9,.9])]:
            weights = initial.copy()
            objectives = [model.objective(weights)]
            updates = []
            for _ in range(20):
                weights,audit = em_step(model,weights,-np.ones(2),np.ones(2))
                updates.append(audit)
                objectives.append(model.objective(weights))
            assert np.max(np.diff(objectives)) <= 0 and objectives[-1] < objectives[0]-1e-5
            traces.append(dict(memory=mode,initial=initial.tolist(),final=weights.tolist(),
                               objectives=objectives,updates=updates))
    model = PersistentWrite(fixture(),Grid(.1,8,.3,.4,.8))
    _,limited = em_step(model,np.array([-.9,.9]),-np.ones(2),np.ones(2),maxiter=1)
    assert not limited["m_step_solver_success"] and not limited["m_step_converged"]
    _,fixed = em_step(model,np.zeros(2),np.zeros(2),np.zeros(2))
    assert fixed["step_norm"] == 0 and fixed["m_step_iterations"] == 0
    rejected = []
    for name,call in {
        "box_outside_fixed_Lambda_contract":lambda:em_step(model,np.zeros(2),-np.ones(2)*4,np.ones(2)*4),
        "negative_counts":lambda:surrogate_value_gradient(model,np.zeros(2),-np.ones((4,3,3))),
        "nonfinite_weights":lambda:expected_event_counts(model,np.array([np.nan,0.])),
    }.items():
        try:
            call()
        except (ValueError,ArithmeticError):
            rejected.append(name)
        else:
            raise AssertionError(name)
    result = dict(status="passed",scope="fixed_marked_maps_and_truncated_finite_CTMC",
        dense_reference="untruncated dense expm_frechet; differences include declared Poisson tail",
        scalar_rows=rows,convexity_rows=convex,monotone_traces=traces,
        limited_M_step_status=limited,fixed_box_status=fixed,rejected=rejected,
        source_sha256={p.name:hashlib.sha256(p.read_bytes()).hexdigest()
            for p in [Path(__file__).with_name(n) for n in ("check_em.py","em.py","persistent.py","check.py")]},
        environment=dict(python=platform.python_version(),numpy=np.__version__,scipy=scipy.__version__,
            platform=platform.platform(),affinity=sorted(os.sched_getaffinity(0))),
        seconds=perf_counter()-started)
    out.write_text(json.dumps(result,indent=2,sort_keys=True,allow_nan=False)+"\n")
    print(json.dumps(dict(status=result["status"],rows=len(rows),hessians=len(convex),
        em_updates=sum(len(t["updates"]) for t in traces),seconds=result["seconds"],
        max_count_error=max(r["count_error"] for r in rows),
        max_fisher_error=max(r["fisher_score_error"] for r in rows)),indent=2))


if __name__ == "__main__":
    run()
