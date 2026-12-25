"""Independent projection/oracle checks and minimax regressions; no training benchmark."""
import itertools
import json
from pathlib import Path
import sys
from time import perf_counter
import types
import torch
from conserved_write import ConservedGuard, SumBox
from guarded_write import Guard, basis
from guarded_check import check as existing_check

def expect_failure(fn):
    try:
        fn()
    except (ValueError, ArithmeticError):
        return 1
    raise AssertionError("invalid input was accepted")

def reference(y, lo, hi, total, k, linear=False):
    """Enumerate faces (projection) or vertices (linear oracle), independently."""
    best, best_value = None, float("inf")
    for status in itertools.product((-1, 0, 1), repeat=k):
        free = [j for j, flag in enumerate(status) if flag == 0]
        if linear and len(free) > 1:
            continue
        z = [max(a, min(b, v)) for v, a, b in zip(y, lo, hi)]
        if linear:
            z = [a if v > 0 else b for v, a, b in zip(y, lo, hi)]
        fixed = 0.0
        for j, flag in enumerate(status):
            if flag:
                z[j] = lo[j] if flag < 0 else hi[j]
                fixed += z[j]
        if free:
            multiplier = (sum(y[j] for j in free) + fixed - total) / len(free)
            for j in free:
                z[j] = total - fixed if linear else y[j] - multiplier
        elif abs(fixed - total) > 1e-12:
            continue
        if any(z[j] < lo[j] - 1e-12 or z[j] > hi[j] + 1e-12 for j in range(k)):
            continue
        objective = sum(a*b for a,b in zip(y,z)) if linear else sum((a-b)**2 for a,b in zip(y,z))
        if objective < best_value:
            best, best_value = z, objective
    if best is None:
        raise AssertionError("reference found no feasible face")
    return best, best_value

def run(legacy_source=None):
    started = perf_counter()
    torch.set_num_threads(1)
    gen = torch.Generator().manual_seed(20261225)
    rand = lambda *shape: torch.randn(*shape, dtype=torch.float64, generator=gen)
    eye = torch.eye(2, dtype=torch.float64)
    guard = Guard(eye, eye[:, :0])
    lo = torch.zeros(2, 1, dtype=torch.float64)
    hi = torch.ones_like(lo)
    center = (lo+hi)/2
    valid_delta = torch.zeros_like(lo)
    rejected = 0
    for bad in (float("nan"), float("inf"), -float("inf")):
        rejected += expect_failure(lambda b=bad: guard.evaluate(torch.full_like(valid_delta,b),lo,hi,center,center))
        rejected += expect_failure(lambda b=bad: Guard(eye,torch.full((2,1),b,dtype=torch.float64)))
    for columns in (eye[:, :1]*2, eye.float(), eye[:1], eye[0]):
        rejected += expect_failure(lambda c=columns: Guard(eye,c))
    for delta in (valid_delta.float(), torch.zeros(1,1,dtype=torch.float64), valid_delta[:,0]):
        rejected += expect_failure(lambda d=delta: guard.evaluate(d,lo,hi,center,center))
    rejected += expect_failure(lambda: guard.evaluate(valid_delta,lo,hi,center[:1],center))
    rejected += expect_failure(lambda: guard.evaluate(valid_delta,lo,hi,center,center.float()))
    locked = Guard(eye,eye[:,:1])
    rejected += expect_failure(lambda: locked.evaluate(eye[:,:1],lo,hi,center,center))
    for kwargs in ({"tol":float("nan")},{"tol":-1},{"maxiter":-1},{"maxiter":0.5}):
        rejected += expect_failure(lambda kw=kwargs: guard.project(lo,hi,**kw))
    domain = SumBox(lo,hi,torch.ones(2,dtype=torch.float64),1)
    rejected += expect_failure(lambda: SumBox(lo,hi,torch.full((2,),2.,dtype=torch.float64),1))
    rejected += expect_failure(lambda: SumBox(lo,hi,torch.ones(2,dtype=torch.float32),1))
    rejected += expect_failure(lambda: SumBox(lo,hi,torch.ones(2,dtype=torch.float64),0))
    rejected += expect_failure(lambda: domain.project(torch.full_like(lo,float("nan"))))
    devices = {"cuda_available":torch.cuda.is_available(),"device_cases":0}
    if devices["cuda_available"]:
        rejected += expect_failure(lambda: Guard(eye,eye[:,:0].cuda()))
        rejected += expect_failure(lambda: guard.evaluate(valid_delta.cuda(),lo,hi,center,center))
        devices["device_cases"] = 2
    x = torch.tensor([[1.,0.],[-.8,.6]],dtype=torch.float64)
    limited = Guard(x,x[:,:0])
    low = torch.tensor([[1.],[0.]],dtype=torch.float64)
    high = torch.tensor([[2.],[3.]],dtype=torch.float64)
    rejected += expect_failure(lambda: limited.protected(low,high,maxiter=0))
    assert limited.last_solve["converged"] is False
    update,target,_,returned_gap,fallback = limited.protected(low,high,maxiter=0,require_convergence=False)
    verified = limited.evaluate(update,low,high,target,(low+high)/2)
    assert abs(returned_gap-verified["gap"]) < 1e-12 and fallback
    assert not update.count_nonzero()
    owned_x,owned_basis = eye.clone(),eye[:,:1].clone()
    snapshot = Guard(owned_x,owned_basis)
    saved = snapshot.gain.clone()
    owned_x.fill_(4); owned_basis.fill_(9)
    assert torch.equal(snapshot.gain,saved) and torch.equal(snapshot.x,eye)
    projection_error,oracle_error,sum_error = 0.,0.,0.
    for case in range(36):
        l = rand(1,4)*.2
        u = l + rand(1,4).abs()+.01
        truth = l+torch.rand(1,4,dtype=torch.float64,generator=gen)*(u-l)
        total = truth[:,:3].sum(1)
        if case == 0: total = l[:,:3].sum(1)
        if case == 1: total = u[:,:3].sum(1)
        if case == 2:
            u[:,1] = l[:,1]
            total = ((l+u)/2)[:,:3].sum(1)
        obj = rand(1,4)
        cell = SumBox(l,u,total,3)
        projected,vertex = cell.project(obj),cell.linear(obj)
        ref,_ = reference(obj[0].tolist(),l[0].tolist(),u[0].tolist(),float(total[0]),3)
        _,optimum = reference(obj[0].tolist(),l[0].tolist(),u[0].tolist(),float(total[0]),3,True)
        projection_error = max(projection_error,float((projected-torch.tensor([ref],dtype=torch.float64)).abs().max()))
        oracle_error = max(oracle_error,abs(float((obj*vertex).sum())-optimum))
        sum_error = max(sum_error,cell.check(projected),cell.check(vertex))
    assert projection_error < 5e-12 and oracle_error < 5e-12
    x = torch.ones(1,1,dtype=torch.float64)
    solver = ConservedGuard(x,x[:,:0],lam=.25)
    l = torch.zeros(1,2,dtype=torch.float64)
    u = torch.ones_like(l)
    base,*_ = solver.protected(l,u)
    d,target,analytic = solver.solve(l,u,torch.ones(1,dtype=torch.float64),2)
    assert not base.count_nonzero()
    assert torch.allclose(d,torch.full_like(d,.4),atol=1e-14,rtol=0)
    assert abs(analytic["worst"]-.4) < 1e-13
    # Huge redundant bounds cannot relax target membership or certify zero.
    wide_lo = torch.full((1,2),-1e100,dtype=torch.float64)
    wide_hi = -wide_lo
    wide = SumBox(wide_lo,wide_hi,torch.ones(1,dtype=torch.float64),2)
    wide_zero = torch.zeros_like(wide_lo)
    adversarial_rejected = expect_failure(lambda: wide.check(wide_zero))
    adversarial_rejected += expect_failure(
        lambda: solver.evaluate_set(wide_zero,wide,wide_zero,torch.full_like(wide_zero,.5)))
    wide_projection = wide.project(wide_zero)
    assert torch.equal(wide_projection,torch.full_like(wide_projection,.5))
    wide_tie = wide.linear(torch.ones_like(wide_zero))
    assert torch.equal(wide_tie,wide_projection)
    adversarial_rejected += expect_failure(
        lambda: wide.linear(torch.tensor([[1.,0.]],dtype=torch.float64)))
    adversarial_rejected += expect_failure(
        lambda: wide.project(torch.full_like(wide_zero,1e100)))
    wide_d,wide_t,wide_report = solver.solve(
        wide_lo,wide_hi,torch.ones(1,dtype=torch.float64),2)
    assert torch.allclose(wide_d,torch.full_like(wide_d,.4),atol=1e-14,rtol=0)
    assert abs(wide_report["worst"]-.4) < 1e-13 and wide_report["gap"] < 1e-13
    cancelled = torch.tensor([[1e16,1.,-1e16]],dtype=torch.float64)
    point = SumBox(cancelled,cancelled,torch.ones(1,dtype=torch.float64),3)
    assert point.check(cancelled) == 0
    unrelated = SumBox(torch.tensor([[0.,0.,-1e100]],dtype=torch.float64),
                       torch.tensor([[1.,1.,1e100]],dtype=torch.float64),
                       torch.ones(1,dtype=torch.float64),2)
    adversarial_rejected += expect_failure(lambda: unrelated.check(torch.zeros(1,3,dtype=torch.float64)))
    adversarial = dict(rejected=adversarial_rejected,wide_projection=wide_projection.tolist(),
        tied_oracle=wide_tie.tolist(),wide_minimax=wide_report,compensated_point_error=point.check(cancelled))
    records = []
    for seed in range(6):
        x,memory = rand(5,9),rand(2,9)
        solver = ConservedGuard(x,basis(memory))
        w0 = rand(9,20)*.03
        probability = rand(5,20).softmax(1)
        a,b = probability.chunk(2,1)
        signal = torch.cat([a+b,a-b],1)/(2.**.5)
        old = x@w0
        actual = signal-old
        required = 1/(2.**.5)-old[:,:10].sum(1)
        for width in (.02,.1,.4):
            l,u = actual-width,actual+width
            start = perf_counter()
            box_d,box_t,*_ = solver.protected(l,u,maxiter=4096,tol=1e-12)
            box_seconds = perf_counter()-start
            box_result = solver.evaluate(box_d,l,u,box_t,actual)
            start = perf_counter()
            d,t,info = solver.solve(l,u,required,10,maxiter=4096,tol=1e-12)
            elapsed = perf_counter()-start
            info = solver.evaluate_set(d,SumBox(l,u,required,10),t,actual) | {
                "steps":solver.last_solve["steps"],"converged":solver.last_solve["converged"]}
            assert info["worst"] >= box_result["worst"]-2e-9
            assert info["gap"] < 2e-9 and info["protection_error"] < 1e-11
            assert float((memory@d).abs().max()) < 1e-10
            records.append(dict(seed=seed,width=width,box=box_result,conserved=info,
                                box_seconds=box_seconds,conserved_seconds=elapsed))
    full = ConservedGuard(eye,eye)
    d,_,full_result = full.solve(lo,hi,torch.ones(2,dtype=torch.float64),1)
    assert not d.count_nonzero() and full_result["worst"] == 0
    parity = {"executed":False}
    if legacy_source is not None:
        legacy = types.ModuleType("legacy_guard")
        exec(compile(legacy_source,"legacy_guarded_write.py","exec"),legacy.__dict__)
        max_delta,max_target = 0.,0.
        for _ in range(16):
            x,m = rand(6,9),rand(2,9)
            m = torch.cat([m,m[-1:]])
            columns = basis(m)
            z,radius = rand(6,3),rand(6,3).abs()*.5
            l,u = z-radius,z+radius
            old = legacy.Guard(x,columns).protected(l,u)
            new = Guard(x,columns).protected(l,u)
            max_delta = max(max_delta,float((old[0]-new[0]).abs().max()))
            max_target = max(max_target,float((old[1]-new[1]).abs().max()))
            assert old[4] == new[4]
        assert max_delta < 1e-12 and max_target < 1e-12
        parity = dict(executed=True,cases=16,max_delta=max_delta,max_target=max_target)
    existing = existing_check()
    return dict(synthetic_only=True,torch=torch.__version__,**devices,rejected=rejected,
        projection_cases=36,projection_error=projection_error,oracle_error=oracle_error,
        sum_error=sum_error,two_class=analytic,full_protection=full_result,adversarial=adversarial,
        exhausted=verified,legacy_parity=parity,existing_guarded_check=existing,
        minimax_cases=records,elapsed_seconds=perf_counter()-started)

if __name__ == "__main__":
    legacy = Path(sys.argv[1]).read_text() if len(sys.argv)>1 else None
    print(json.dumps(run(legacy),allow_nan=False,indent=2))
