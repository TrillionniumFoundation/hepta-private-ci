"""Exact Fraction witness for conditional asynchronous Circuit theorems."""
from fractions import Fraction as Q
from pathlib import Path
import hashlib,json,platform,time

ROOT=Path(__file__).resolve().parent
A=((Q(0),Q(3,5)),(Q(1,5),Q(0)))
v=(Q(3),Q(2))
q=Q(2,5)
b=(Q(1,7),Q(-1,11))
delta=(Q(1,100),Q(-1,200))
d=tuple(abs(x) for x in delta)
D,B,SLOTS=2,3,125
initial=(Q(-4),Q(3))
schedule=(0,1,0)

def mv(matrix,x):
    return tuple(sum((entry*value for entry,value in zip(row,x)),Q(0)) for row in matrix)

def mm(left,right):
    return tuple(tuple(sum((left[i][k]*right[k][j] for k in range(2)),Q(0))
                       for j in range(2)) for i in range(2))

def add(x,y):
    return tuple(a+b for a,b in zip(x,y))

def sub(x,y):
    return tuple(a-b for a,b in zip(x,y))

def weighted(x):
    return max(abs(a)/weight for a,weight in zip(x,v))

def affine(x,offset=b):
    return add(mv(A,x),offset)

def encode(value):
    if isinstance(value,Q):return str(value)
    if isinstance(value,dict):return {k:encode(v) for k,v in value.items()}
    if isinstance(value,(list,tuple)):return [encode(v) for v in value]
    return value

def inverse_two(matrix):
    a,b=matrix[0];c,d=matrix[1]
    determinant=a*d-b*c
    assert determinant!=0
    return ((d/determinant,-b/determinant),(-c/determinant,a/determinant))

def trajectory(fixed,perturbed=False):
    history={t:initial for t in range(-D,1)}
    E0=weighted(sub(initial,fixed))
    beta=max(di/vi for di,vi in zip(d,v))
    radius=beta/(1-q) if perturbed else Q(0)
    overage=max(Q(0),E0-radius)
    rows=[]
    for t in range(SLOTS+1):
        current=history[t]
        errors=tuple(abs(a-z) for a,z in zip(current,fixed))
        observed=max(e/vi for e,vi in zip(errors,v))
        bound=radius+q**(t//(D+B))*overage
        assert observed<=bound,(t,observed,bound)
        row=dict(state_index=t,state=current,coordinate_errors=errors,
                 weighted_error=observed,bound=bound,passed=True)
        if t>0:
            slot=t-1
            row.update(origin_slot=slot,updated_block=schedule[slot%3],
                       read_state_indices=[slot-((slot+2*j)%3) for j in range(2)],
                       perturbation_sign=(1 if slot%2==0 else -1) if perturbed else 0)
        rows.append(row)
        if t==SLOTS:break
        chosen=schedule[t%3]
        reads=[t-((t+2*j)%3) for j in range(2)]
        assert all(t-D<=s<=t for s in reads)
        updated=list(current)
        updated[chosen]=sum((A[chosen][j]*history[reads[j]][j] for j in range(2)),Q(0))+b[chosen]
        if perturbed:
            updated[chosen]+=(1 if t%2==0 else -1)*delta[chosen]
        assert all(-4<=value<=4 for value in updated)
        history[t+1]=tuple(updated)
    return dict(slots=SLOTS,states_checked=SLOTS+1,delay=D,fairness_window=B,
                initial_history={str(t):initial for t in range(-D,1)},E0=E0,
                radius=radius,all_bounds_passed=True,rows=rows)

def main():
    started=time.perf_counter()
    Av=mv(A,v)
    assert all(a<=q*vi for a,vi in zip(Av,v)) and q<1
    # Exact invariant product domain for F and both perturbed versions.
    domain_images=tuple(4*sum(row,Q(0))+abs(bi)+di for row,bi,di in zip(A,b,d))
    assert all(bound<=4 for bound in domain_images)
    IminusA=((1-A[0][0],-A[0][1]),(-A[1][0],1-A[1][1]))
    inverse=inverse_two(IminusA)
    identity=((Q(1),Q(0)),(Q(0),Q(1)))
    assert mm(IminusA,inverse)==identity
    xf=mv(inverse,b)
    xg=mv(inverse,add(b,delta))
    assert affine(xf)==xf and affine(xg,add(b,delta))==xg
    actual=tuple(abs(x-y) for x,y in zip(xf,xg))
    component_bound=mv(inverse,d)
    assert all(e<=bound for e,bound in zip(actual,component_bound))
    beta=max(di/vi for di,vi in zip(d,v))
    radius=beta/(1-q)
    assert weighted(sub(xf,xg))<=radius
    for start in range(SLOTS-B+1):
        assert set(schedule[t%3] for t in range(start,start+B))=={0,1}
    exact=trajectory(xf)
    noisy=trajectory(xf,perturbed=True)
    matrices=(((Q(0),Q(2)),(Q(0),Q(0))),((Q(0),Q(0)),(Q(2),Q(0))))
    zero=((Q(0),Q(0)),(Q(0),Q(0)))
    assert all(mm(m,m)==zero for m in matrices)
    x=(Q(1),Q(1));switch_rows=[dict(step=0,state=x,infinity_norm=max(map(abs,x)))]
    for t in range(12):
        x=mv(matrices[t%2],x)
        assert max(map(abs,x))==2**(t+1)
        switch_rows.append(dict(step=t+1,matrix_index=t%2,state=x,infinity_norm=max(map(abs,x))))
    # Same-domain/shared-contraction error envelope need not imply a limit.
    unit=Q(1,100)
    bounded_cycle=[unit if t%2==0 else -unit for t in range(12)]
    assert all(abs(x)==unit for x in bounded_cycle)
    results=dict(schema="hepta.circuit-conditional-theorems.fraction-check.v1",
        python=platform.python_version(),source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        exact_arithmetic=True,production_contract_claimed=False,finite_checks_are_not_global_lipschitz_proof=True,
        parameters=dict(A=A,v=v,q=q,b=b,delta=delta,d=d,domain=[[-4,4],[-4,4]],Av=Av,
                        perturbed_domain_absolute_image_bounds=domain_images),
        fixed_points=dict(F=xf,G=xg,I_minus_A_inverse=inverse,absolute_difference=actual,
                          component_bound=component_bound,weighted_difference=weighted(sub(xf,xg)),
                          beta=beta,weighted_bound=radius,all_exact_checks_passed=True),
        asynchronous_unperturbed=exact,asynchronous_alternating_perturbation=noisy,
        no_common_weight_switching_counterexample=dict(matrices=matrices,each_matrix_square_zero=True,
            each_individual_weights=[(3,1),(1,3)],each_individual_contraction_factor=Q(2,3),
            common_weights_would_require="4 <= q^2, impossible for q<1",rows=switch_rows),
        bounded_nonconvergence_counterexample=dict(domain=[-unit,unit],maps=["constant +1/100","constant -1/100"],
            A=0,q=0,fixed_reference=0,uniform_error=unit,radius=unit,observed_values=bounded_cycle,
            analytic_infinite_period=2,scope="bounded common error contract; not a claim inferred only from 12 samples"),
        all_checks_passed=True,elapsed_seconds=time.perf_counter()-started)
    (ROOT/"FRACTION_RESULTS.json").write_text(json.dumps(encode(results),indent=2)+"\n")
    summary=dict(all_checks_passed=True,source_sha256=results["source_sha256"],
        fixed_points=results["fixed_points"],unperturbed_states=exact["states_checked"],
        perturbed_states=noisy["states_checked"],initial_error=exact["E0"],
        unperturbed_final_error=exact["rows"][-1]["weighted_error"],
        unperturbed_final_bound=exact["rows"][-1]["bound"],
        perturbed_final_error=noisy["rows"][-1]["weighted_error"],
        perturbed_final_bound=noisy["rows"][-1]["bound"],
        switching_final_norm=switch_rows[-1]["infinity_norm"],
        elapsed_seconds=results["elapsed_seconds"])
    print(json.dumps(encode(summary)))

if __name__=="__main__":main()
