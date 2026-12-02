"""One phase-I LP; exact positive/negative certificates on stored H49."""
from pathlib import Path
from fractions import Fraction as F
from io import BytesIO
import gzip,hashlib,importlib,json,math,os,resource,shutil,sys,time,traceback,warnings,zipfile
C0,W0=time.process_time(),time.monotonic()
import numpy as np
import scipy
from scipy import sparse
from scipy.optimize import linprog
IMPORT_CPU,IMPORT_WALL=time.process_time()-C0,time.monotonic()-W0
LEDGER={"solver_calls":0,"exact_margin_rows":0,"exact_dual_identities_checked":0,"exact_dual_identities_satisfied":0,"new_model_forwards":0,"neural_backend_head_forward_calls":0,"new_neural_checkpoints":0}

def sha(b):return hashlib.sha256(b).hexdigest()
def write(p,x):
    raw=(json.dumps(x,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
    with p.open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
    return sha(raw)
def finite(x):
    return x is not None and math.isfinite(float(x))
def finite_float_or_none(x):
    try:v=float(x)
    except OverflowError:return None
    return v if math.isfinite(v) else None
def dot_exact(row,weights):
    terms=[]
    for h,(wn,we) in zip(row,weights):
        hn,hd=float(h).as_integer_ratio()
        terms.append((hn*wn,hd.bit_length()-1+we))
    power=max(e for _,e in terms)
    return F(sum(n<<(power-e) for n,e in terms),1<<power)
def rref_solution(columns, proportions, budget):
    n=len(columns)
    rows=[[columns[c][r] for c in range(n)]+[F(int(r==49))] for r in range(50)]
    pivot_columns=[];rank=0
    for c in range(n):
        budget()
        p=next((r for r in range(rank,50) if rows[r][c]),None)
        if p is None:continue
        rows[rank],rows[p]=rows[p],rows[rank]
        v=rows[rank][c]
        rows[rank]=[x/v for x in rows[rank]]
        for r in range(50):
            if r!=rank and rows[r][c]:
                factor=rows[r][c]
                rows[r]=[a-factor*b for a,b in zip(rows[r],rows[rank])]
        pivot_columns.append(c);rank+=1
        if rank==50:break
    if any(all(x==0 for x in row[:n]) and row[n]!=0 for row in rows):
        return None,{"consistent":False,"exact_rank":rank}
    free=[c for c in range(n) if c not in pivot_columns]
    answer=[F(0)]*n
    for c in free:answer[c]=proportions[c]
    for r,c in enumerate(pivot_columns):
        answer[c]=rows[r][n]-sum((rows[r][j]*answer[j] for j in free),F(0))
    return answer,{"consistent":True,"exact_rank":rank,"free_variables":len(free),"negative_coefficients":sum(x<0 for x in answer)}

def run(root):
    source=Path(__file__).resolve().parent
    out=root/"execution_v1";out.mkdir(exist_ok=False)
    protocol=json.loads((source/"PROTOCOL.json").read_text())
    def budget():
        assert time.process_time()-C0<=protocol["resources"]["cpu_seconds"],"CPU budget"
        assert time.monotonic()-W0<=protocol["resources"]["wall_seconds"],"wall budget"
        assert shutil.disk_usage(root).free>=protocol["resources"]["min_free_bytes"],"disk reserve"
    phase="source_and_runtime"
    try:
        assert sys.flags.optimize==0 and sys.byteorder=="little"
        seal=json.loads((root/"SOURCE_FREEZE.json").read_text())
        for n,pin in seal["files"].items():assert sha((source/n).read_bytes())==pin
        env=protocol["runtime"]
        assert sys.version==env["python"] and np.__version__==env["numpy"] and scipy.__version__==env["scipy"]
        for name,pin in env["modules"].items():
            module=importlib.import_module(name);assert sha(Path(module.__file__).read_bytes())==pin["file"]["sha256"]
        assert all(os.environ.get(k)=="1" for k in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"))
        capsule=(root/protocol["input_capsule"]).resolve()
        manifest_path=(root/protocol["input_manifest"]).resolve()
        assert capsule.stat().st_size==protocol["input_capsule_bytes"]
        with capsule.open("rb") as f:assert hashlib.file_digest(f,"sha256").hexdigest()==protocol["input_capsule_sha256"]
        mb=manifest_path.read_bytes();assert sha(mb)==protocol["input_manifest_sha256"]
        manifest=json.loads(mb)
        phase="immutable_labels_and_matrix"
        hidden=[];ys=[];identities=[];tied=0;count=0;per_world=[]
        with zipfile.ZipFile(capsule) as z:
            def member(name):
                b=z.read(name);pin=manifest["members"][name]
                assert len(b)==pin["bytes"] and sha(b)==pin["sha256"]
                return b
            observations=[json.loads(x) for x in member("repair/confirmation/OBSERVATIONS.jsonl").decode().splitlines()]
            assert len(observations)==128
            for w in range(128):
                budget()
                prefix=f"repair/confirmation/world_{w:03}/"
                raw=gzip.decompress(member(prefix+"graph.private.json.gz"))
                assert sha(raw)==observations[w]["graph_sha256"]
                g=json.loads(raw)
                with np.load(BytesIO(member(prefix+"arrays.private.npz")),allow_pickle=False) as f:
                    H=f["hidden"].copy()
                assert H.shape==(len(g["states"]),49) and H.dtype==np.dtype("float64")
                assert np.isfinite(H).all() and (np.abs(H)<=1).all() and np.all(H[:,-1]==1)
                local=0;nt=0
                for s,p in enumerate(g["posterior"]):
                    assert finite(p) and 0<=p<=1
                    count+=1
                    if p==.5:tied+=1;nt+=1;continue
                    y=1 if p>.5 else -1
                    hidden.append(H[s].copy());ys.append(y)
                    identities.append({"world":w,"state":s,"y":y,"posterior_hex":float(p).hex()})
                    local+=1
                per_world.append({"world":w,"states":len(H),"retained":local,"tied":nt,"domain":observations[w]["domain"]})
        assert count==59256
        H=np.asarray(hidden,dtype=np.float64);del hidden
        y=np.asarray(ys,dtype=np.int8);N=len(y);assert N>49
        assert N+tied==59256 and H.shape==(N,49)
        matrix=sparse.csc_array(np.column_stack([-y[:,None]*H,-np.ones(N)]))
        matrix.sort_indices()
        rhs=-np.ones(N);objective=np.r_[np.zeros(49),1.]
        bounds=[(None,None)]*49+[(0.,None)]
        np.savez_compressed(out/"SOLVER_INPUT.private.npz",matrix_data=matrix.data,matrix_indices=matrix.indices,
                            matrix_indptr=matrix.indptr,rhs=rhs,objective=objective)
        with (out/"LABELS.private.json.gz").open("xb") as f:
            f.write(gzip.compress(json.dumps(identities,separators=(",",":")).encode(),mtime=0))
        write(out/"INPUT_RECEIPT.json",{"states":count,"retained_oracle_labels":N,"ties_omitted":tied,
              "positive":int(np.count_nonzero(y==1)),"negative":int(np.count_nonzero(y==-1)),
              "per_world":per_world,"matrix_shape":list(matrix.shape),
              "matrix_data_sha256":sha(matrix.data.tobytes()),"matrix_indices_sha256":sha(matrix.indices.tobytes()),
              "matrix_indptr_sha256":sha(matrix.indptr.tobytes()),"second_solve_allowed":False})
        budget();phase="one_phaseI_LP";LEDGER["solver_calls"]+=1
        before_cpu,before_wall=time.process_time(),time.monotonic()
        with warnings.catch_warnings(record=True) as ws:
            warnings.simplefilter("always")
            sol=linprog(objective,A_ub=matrix,b_ub=rhs,bounds=bounds,
                        method=protocol["solver"]["method"],options=protocol["solver"]["options"])
        solver={"status":int(sol.status),"success":bool(sol.success),"message":str(sol.message),
                "objective":float(sol.fun) if finite(sol.fun) else None,"iterations":int(sol.nit),
                "CPU_seconds":time.process_time()-before_cpu,"wall_seconds":time.monotonic()-before_wall,
                "warnings":[str(w.message) for w in ws],"numeric_status_is_proof":False}
        write(out/"SOLVER_RESULT.json",solver)
        arrays={}
        if sol.x is not None:arrays["x"]=np.asarray(sol.x)
        if sol.ineqlin.marginals is not None:arrays["inequality_marginals"]=np.asarray(sol.ineqlin.marginals)
        np.savez_compressed(out/"SOLVER_RETURNED.private.npz",**arrays)
        positive=False;negative=False;primal=None;dual=None
        budget();phase="exact_existing_endpoint"
        if "x" in arrays and arrays["x"].shape==(50,) and np.isfinite(arrays["x"]).all():
            w=arrays["x"][:49]
            wr=[(n,d.bit_length()-1) for n,d in (float(v).as_integer_ratio() for v in w)]
            minimum=None;violations=0;worst=None
            for s in range(N):
                if s%128==0:budget()
                margin=int(y[s])*dot_exact(H[s],wr)
                LEDGER["exact_margin_rows"]+=1
                if minimum is None or margin<minimum:minimum=margin;worst=s
                violations+=int(margin<=0)
            positive=violations==0
            gamma=F(100,2**53-100);sumabs=sum((abs(F(float(v))) for v in w),F(0))
            enclosure=gamma*sumabs+100*(1+gamma)*F(1,2**1074)
            domain=(1+gamma)*sumabs<F(2)**1023
            primal={"all_signed_margins_strictly_positive":positive,"exact_nonpositive_rows":violations,
                    "minimum_signed_margin_exact":str(minimum),"minimum_signed_margin_float":finite_float_or_none(minimum),
                    "minimum_row":identities[worst],"weights_f64_hex":[float(v).hex() for v in w],
                    "L1_exact":str(sumabs),"L2_squared_exact":str(sum((F(float(v))**2 for v in w),F(0))),
                    "conditional_readout_roundoff_bound_exact":str(enclosure),
                    "readout_finite_sum_domain":domain,
                    "strict_margin_exceeds_conditional_readout_roundoff":domain and minimum>enclosure,
                    "actual_sigmoid_or_native_profile_qualified":False,
                    "norm_constrained_model_edit_qualified":False}
            write(out/"EXACT_SEPARATOR_CHECK.private.json",primal)
        budget();phase="exact_existing_dual_support"
        if not positive and "inequality_marginals" in arrays and arrays["inequality_marginals"].shape==(N,) and np.isfinite(arrays["inequality_marginals"]).all():
            dual_values=-arrays["inequality_marginals"]
            indices=np.flatnonzero(dual_values>0)
            dual={"numerically_positive_support":len(indices),"exact_recovery_attempts":0,
                  "maximum_recovery_support":128,"exact_certificate_valid":False}
            if 0<len(indices)<=128:
                columns=[[int(y[s])*F(float(v)) for v in H[s]]+[F(1)] for s in indices]
                numerical=[F(float(dual_values[s])) for s in indices]
                total=sum(numerical,F(0));assert total>0
                proportions=[v/total for v in numerical]
                dual["exact_recovery_attempts"]=1
                weights,recovery=rref_solution(columns,proportions,budget)
                dual["recovery"]=recovery
                if weights is not None and all(v>=0 for v in weights):
                    # Rebuild all coordinates from original arrays, not the RREF.
                    sums=[sum((weight*int(y[s])*F(float(H[s,j])) for s,weight in zip(indices,weights)),F(0)) for j in range(49)]
                    unit_sum=sum(weights,F(0))
                    LEDGER["exact_dual_identities_checked"]=50
                    LEDGER["exact_dual_identities_satisfied"]=int(unit_sum==1)+sum(v==0 for v in sums)
                    negative=unit_sum==1 and all(v==0 for v in sums)
                    dual["exact_certificate_valid"]=negative
                    dual["coefficient_sum_exact"]=str(unit_sum)
                    dual["coordinate_sums_exact"]=[str(v) for v in sums]
                    dual["support"]=[{"row":int(s),"identity":identities[int(s)],"lambda_exact":str(v)} for s,v in zip(indices,weights) if v]
            write(out/"EXACT_DUAL_RECOVERY.private.json",dual)
        assert not(positive and negative),"contradictory exact certificates"
        status="STRICT_REAL_AFFINE_SEPARATOR_CERTIFIED" if positive else "NO_STRICT_REAL_AFFINE_SEPARATOR_CERTIFIED" if negative else "UNPROVEN"
        budget()
        with capsule.open("rb") as f:assert hashlib.file_digest(f,"sha256").hexdigest()==protocol["input_capsule_sha256"]
        result={"schema":"hepta.belief-oracle-affine-separability.result.v1","status":status,
                "source_commit":seal["commit"],"input_capsule_sha256":protocol["input_capsule_sha256"],
                "states":count,"retained_oracle_labels":N,"ties_omitted":tied,"solver":solver,
                "exact_separator":None if primal is None else {k:v for k,v in primal.items() if k!="weights_f64_hex"},
                "exact_dual_certificate":None if dual is None else {k:v for k,v in dual.items() if k!="support"},
                "counts":LEDGER.copy(),"phase":phase,
                "CPU_seconds":time.process_time()-C0,"wall_seconds":time.monotonic()-W0,
                "numpy_scipy_import_CPU_seconds":IMPORT_CPU,"numpy_scipy_import_wall_seconds":IMPORT_WALL,
                "max_rss_kib":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                "new_worlds":0,"fresh512_accessed":False,"final1024_accessed":False,
                "scope":"Unrestricted real affine oracle-direction separability on archived H49; no F64-program exclusion, norm-limited edit, checkpoint inference, continuation/NDU or future-data qualification.",
                "production_adoption":False}
        assert sum(p.stat().st_size for p in out.rglob("*") if p.is_file())<=protocol["resources"]["artifact_bytes"]
        write(out/"RESULT.json",result)
    except BaseException:
        result={"status":"FAILED_PREFIX_PRESERVED","phase":phase,"error":traceback.format_exc(),
                "counts":LEDGER.copy(),"CPU_seconds":time.process_time()-C0,"wall_seconds":time.monotonic()-W0}
        write(out/"FAILURE.json",result)
    manifest={str(p.relative_to(out)):{"bytes":p.stat().st_size,"sha256":sha(p.read_bytes())}
              for p in sorted(out.rglob("*")) if p.is_file()}
    write(out/"MANIFEST.json",manifest)
    print(json.dumps(result,sort_keys=True,allow_nan=False),flush=True)
if __name__=="__main__":
    os.umask(0o077)
    run(Path(sys.argv[1]).resolve())
