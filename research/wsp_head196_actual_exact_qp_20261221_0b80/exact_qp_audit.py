"""Exact audit of already sealed quadratic head objectives; no fitting or inference."""
from fractions import Fraction as F
from pathlib import Path
import argparse, hashlib, json, math, os, resource, signal, stat, struct, sys, time, traceback

FLOOR = F(1, 2048)
ARMS = ("direct_q147", "direct_belief49", "direct_joint196", "pgd20", "pgd100", "pgd500", "pgd2000")
ACTIVE = {"direct_q147": (0, 1, 2), "direct_belief49": (3,), "direct_joint196": (0, 1, 2, 3)}
def digest(b): return hashlib.sha256(b).hexdigest()
def packed(x):
    return {"numerator_hex": hex(x.numerator), "denominator_hex": hex(x.denominator),
            "display_float": float(x)}
def canonical(x): return (json.dumps(x, sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n").encode()
def pinned(path, rec):
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC)
    try:
        before=os.fstat(fd)
        assert stat.S_ISREG(before.st_mode) and before.st_nlink==1
        assert before.st_size==rec["bytes"] and before.st_size<=4*1024**2
        with os.fdopen(os.dup(fd),"rb") as stream: raw=stream.read(4*1024**2+1)
        after=os.fstat(fd)
        assert all(getattr(before,k)==getattr(after,k) for k in
                   ("st_dev","st_ino","st_size","st_mtime_ns","st_ctime_ns"))
    finally: os.close(fd)
    assert len(raw)==rec["bytes"] and digest(raw)==rec["sha256"]
    return raw
def dyadic(raw, count):
    assert len(raw)==count*8
    values=struct.unpack("<"+"d"*count,raw)
    assert all(math.isfinite(x) for x in values)
    return [F(x) for x in values]
def reshape(flat, rows, cols):
    assert len(flat)==rows*cols
    return [flat[i*cols:(i+1)*cols] for i in range(rows)]
def bareiss_spd(matrix, lower=FLOOR):
    """Sylvester criterion on the exact dyadic matrix minus a fixed lower bound."""
    n=len(matrix);assert n and all(len(r)==n for r in matrix)
    assert all(matrix[i][j]==matrix[j][i] for i in range(n) for j in range(n))
    q=[[matrix[i][j]-(lower if i==j else 0) for j in range(n)] for i in range(n)]
    assert all(x.denominator & (x.denominator-1)==0 for row in q for x in row)
    bits=max(x.denominator.bit_length()-1 for row in q for x in row)
    s=[[x.numerator << (bits-(x.denominator.bit_length()-1)) for x in row] for row in q]
    previous=1;pivots=[]
    for k in range(n):
        pivot=s[k][k]
        if pivot<=0: raise ArithmeticError("FIXED_SPECTRAL_LOWER_BOUND_NOT_VERIFIED")
        pivots.append(pivot)
        if k==n-1: break
        for i in range(k+1,n):
            for j in range(i,n):
                numerator=pivot*s[i][j]-s[i][k]*s[k][j]
                value,remainder=divmod(numerator,previous)
                assert remainder==0
                s[i][j]=value;s[j][i]=value
        for i in range(k+1,n):s[i][k]=0;s[k][i]=0
        previous=pivot
    return {"dimension":n,"dyadic_scale_bits":bits,"all_leading_principal_minors_positive":True,
            "principal_minors_scaled_integer_hex":[hex(x) for x in pivots],
            "fixed_spectral_lower_bound":packed(lower)}
def matvec(a,x):return [sum((v*w for v,w in zip(row,x)),F(0)) for row in a]
def dot(a,b):return sum((v*w for v,w in zip(a,b)),F(0))
def objective_increment(a,g,delta):
    return sum((dot(delta[j],matvec(a[j],delta[j]))/2-dot(g[j],delta[j])
                for j in range(len(a))),F(0))
def primal_dual(a,g,delta,radius2,mu,active):
    assert mu>=0 and radius2>0
    assert all(all(v==0 for v in delta[j]) for j in range(len(a)) if j not in active)
    norm2=sum((dot(x,x) for x in delta),F(0));assert norm2<=radius2
    residual2=F(0)
    for j in active:
        r=[av-gv+mu*dv for av,gv,dv in zip(matvec(a[j],delta[j]),g[j],delta[j])]
        residual2+=dot(r,r)
    upper=residual2/(2*(FLOOR+mu))+mu*(radius2-norm2)/2
    assert upper>=0
    primal=objective_increment(a,g,delta)
    return {"objective_increment":packed(primal),"exact_norm_squared":packed(norm2),
            "radius_squared":packed(radius2),"nonnegative_multiplier":packed(mu),
            "stationarity_residual_squared":packed(residual2),
            "suboptimality_upper_bound":packed(upper),
            "dual_lower_bound_on_objective_increment":packed(primal-upper)}
def audit(raws):
    a_flat=dyadic(raws["A.f64le"],4*49*49)
    a=[reshape(a_flat[j*49*49:(j+1)*49*49],49,49) for j in range(4)]
    g=reshape(dyadic(raws["G_RHS.f64le"],4*49),4,49)
    old=reshape(dyadic(raws["THETA0.f64le"],4*49),4,49)
    seal=json.loads(raws["SEALED_PARAMETERS.json"]);solvers=json.loads(raws["SOLVER_REPORTS.json"])
    assert set(seal["candidates"])==set(ARMS) and seal["fit_worlds"]==177
    assert seal["audit_worlds_used_for_fitting"]==0 and seal["shared_Gram_and_RHS"] is True
    radius2=F(seal["rho_squared_exact"])
    expected=sum((x*x for row in old[:3] for x in row),F(0))/4
    assert radius2==expected and radius2>0
    spectral=[bareiss_spd(block) for block in a]
    candidates={};increments={};joint_lower=None
    for name in ARMS:
        raw=raws[name+"/THETA.f64le"]
        assert digest(raw)==seal["candidates"][name]["parameters"]["sha256"]
        new=reshape(dyadic(raw,4*49),4,49)
        delta=[[u-v for u,v in zip(n,o)] for n,o in zip(new,old)]
        norm2=sum((dot(row,row) for row in delta),F(0));assert norm2<=radius2
        increment=objective_increment(a,g,delta);increments[name]=increment
        item={"actual_parameter_word_difference_used":True,"objective_increment":packed(increment),
              "exact_norm_squared":packed(norm2),"exact_ball_feasible":True}
        if name in ACTIVE:
            assert seal["candidates"][name]["active_heads"]==[j in ACTIVE[name] for j in range(4)]
            mu=F(solvers[name]["solver"]["mu"])
            bound=primal_dual(a,g,delta,radius2,mu,ACTIVE[name]);item["optimality"]=bound
            if name=="direct_joint196":
                joint_lower=increment-F(int(bound["suboptimality_upper_bound"]["numerator_hex"],16),
                                        int(bound["suboptimality_upper_bound"]["denominator_hex"],16))
        candidates[name]=item
    assert joint_lower is not None
    comparison={}
    for name in ARMS[3:]:
        gap=increments[name]-joint_lower;assert gap>=0
        comparison[name]={"objective_minus_direct_joint196":packed(increments[name]-increments["direct_joint196"]),
                          "suboptimality_upper_bound_from_same_joint_dual":packed(gap)}
    return {"status":"EXACT_STORED_QUADRATIC_AUDIT_PASSED","spectral_checks":spectral,
            "candidates":candidates,"joint_PGD_comparison":comparison,
            "scope":"Exact dyadic stored A/g and serialized parameter-word differences; not a proof for the unsaved real-data least-squares objective, model action quality, NDU, or global nonlinear weights.",
            "new_fit":0,"new_model_forward":0,"new_optimizer_steps":0,"new_worlds":0}


def qualification():
    cases=[]
    for matrix in ([[F(2)]],[[F(2),F(1)],[F(1),F(2)]],
                   [[F(4),F(1),F(1)],[F(1),F(3),F(0)],[F(1),F(0),F(2)]]):
        evidence=bareiss_spd(matrix);n=len(matrix);q=[[matrix[i][j]-(FLOOR if i==j else 0) for j in range(n)] for i in range(n)]
        if n==1: determinant=q[0][0]
        elif n==2: determinant=q[0][0]*q[1][1]-q[0][1]*q[1][0]
        else: determinant=(q[0][0]*(q[1][1]*q[2][2]-q[1][2]*q[2][1])
                            -q[0][1]*(q[1][0]*q[2][2]-q[1][2]*q[2][0])
                            +q[0][2]*(q[1][0]*q[2][1]-q[1][1]*q[2][0]))
        assert int(evidence["principal_minors_scaled_integer_hex"][-1],16)==determinant*2**(n*evidence["dyadic_scale_bits"])
        cases.append("positive_matrix_"+str(n))
    for matrix in ([[FLOOR]],[[F(1),F(2)],[F(2),F(1)]]):
        try:bareiss_spd(matrix)
        except ArithmeticError:cases.append("nonpositive_shift_rejected")
        else:raise AssertionError("bad SPD accepted")
    a=[[[F(2)]]];g=[[F(1)]]
    interior=primal_dual(a,g,[[F(1,2)]],F(1),F(0),(0,))
    boundary=primal_dual(a,g,[[F(1,4)]],F(1,16),F(2),(0,))
    assert interior["suboptimality_upper_bound"]["numerator_hex"]=="0x0"
    assert boundary["suboptimality_upper_bound"]["numerator_hex"]=="0x0"
    nonoptimal=primal_dual(a,g,[[F(0)]],F(1,16),F(2),(0,))
    exact_optimum=F(-3,16)
    upper=F(int(nonoptimal["suboptimality_upper_bound"]["numerator_hex"],16),
            int(nonoptimal["suboptimality_upper_bound"]["denominator_hex"],16))
    assert objective_increment(a,g,[[F(0)]])-exact_optimum<=upper
    cases.extend(("interior_zero_gap","active_ball_zero_gap","nonoptimal_gap_encloses_known_optimum"))
    for radius,mu,active,delta in [(F(1,64),F(0),(0,),[[F(1,4)]]),
                                 (F(1),F(-1),(0,),[[F(0)]]),
                                 (F(1),F(0),(),[[F(1,4)]])]:
        try:primal_dual(a,g,delta,radius,mu,active)
        except AssertionError:cases.append("invalid_primal_or_dual_rejected")
        else:raise AssertionError("bad primal/dual accepted")
    theta0=float(2**53);planned=1.;theta1=theta0+planned
    assert F(theta1)-F(theta0)==0 and planned!=0
    cases.append("serialized_parameter_difference_is_not_planned_delta")
    return {"status":"SYNTHETIC_QUALIFICATION_PASSED","checks":cases,"count":len(cases),
            "actual_Hepta_inputs_read":0,"model_calls":0,"fit_calls":0}

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--qualify",action="store_true")
    parser.add_argument("--protocol");parser.add_argument("--protocol-sha")
    args=parser.parse_args()
    resource.setrlimit(resource.RLIMIT_CPU,(60,61))
    resource.setrlimit(resource.RLIMIT_AS,(256*1024**2,256*1024**2))
    resource.setrlimit(resource.RLIMIT_FSIZE,(4*1024**2,4*1024**2))
    resource.setrlimit(resource.RLIMIT_NOFILE,(64,64))
    os.nice(15)
    if hasattr(os,"sched_getaffinity"):os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    signal.signal(signal.SIGALRM,lambda _s,_f:(_ for _ in ()).throw(TimeoutError("WALL_90")))
    signal.alarm(90)
    start=time.monotonic();cpu=time.process_time();out=None
    try:
        if args.qualify:
            result=qualification()
        else:
            assert args.protocol and args.protocol_sha
            p_raw=Path(args.protocol).read_bytes();assert digest(p_raw)==args.protocol_sha
            p=json.loads(p_raw);assert p["status"]=="FROZEN_EXACT_STORED_QP_AUDIT"
            assert digest(Path(__file__).read_bytes())==p["source_sha256"]
            root=Path(p["input_root"]).resolve();out=Path(p["output_root"])
            out.mkdir(mode=0o700,exist_ok=False)
            wanted={"A.f64le","G_RHS.f64le","THETA0.f64le","SEALED_PARAMETERS.json","SOLVER_REPORTS.json"}
            wanted.update(name+"/THETA.f64le" for name in ARMS)
            assert set(p["inputs"])==wanted
            raws={name:pinned(root/name,p["inputs"][name]) for name in sorted(wanted)}
            result=audit(raws)
            result["input_manifest"]=p["inputs"];result["protocol_sha256"]=args.protocol_sha
    except BaseException as exc:
        result={"status":"AUDIT_FAILED","error":{"type":type(exc).__name__,"message":str(exc),"traceback":traceback.format_exc()}}
    finally:signal.alarm(0)
    result.update(source_sha256=digest(Path(__file__).read_bytes()),cpu_seconds=time.process_time()-cpu,
                  wall_seconds=time.monotonic()-start,maxrss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                  runtime={"python":sys.version,"executable":sys.executable,
                           "affinity":sorted(os.sched_getaffinity(0)) if hasattr(os,"sched_getaffinity") else None,
                           "nice":os.nice(0),"numpy_imported":"numpy" in sys.modules,"torch_imported":"torch" in sys.modules})
    raw=canonical(result);assert len(raw)<=4*1024**2
    if out is not None:
        with (out/"RESULT.json").open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
    print(raw.decode(),end="")
    return 0 if result["status"] in ("SYNTHETIC_QUALIFICATION_PASSED","EXACT_STORED_QUADRATIC_AUDIT_PASSED") else 1
if __name__=="__main__":raise SystemExit(main())
