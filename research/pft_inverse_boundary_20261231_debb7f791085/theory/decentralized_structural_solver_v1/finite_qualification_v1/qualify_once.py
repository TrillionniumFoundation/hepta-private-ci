"""One frozen, bounded qualification. No model, network or native calls."""
import os,sys,json,hashlib,time,resource,signal,math,struct,types
from pathlib import Path
from fractions import Fraction as F
from math import isqrt
ROOT=Path(__file__).resolve().parent
def require(ok,message):
    if not ok:raise AssertionError(message)
def frac(x):return {"numerator":str(x.numerator),"denominator":str(x.denominator)}
def root_bound(x,bits=100):
    require(x>=0,"nonnegative square-root argument")
    n=isqrt((x.numerator<<(2*bits))//x.denominator)
    lo=F(n,1<<bits);hi=lo if lo*lo==x else F(n+1,1<<bits)
    require(lo*lo<=x<=hi*hi,"exact root enclosure")
    return lo,hi
def flat(x):return [v for row in x for v in row]
def distance(a,b):return max((abs(x-y) for x,y in zip(a,b,strict=True)),default=0.0)
def write_once(path,raw):
    require(len(raw)<=262144,"artifact cap")
    with path.open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
def suite(api,case):
    def dual_inside():
        s=[.1,.2];u=[[.2,0.0],[0.0,.1]]
        ss,uu,info=api.project_dual(s,u)
        require(ss==s and uu==u and info["bisections"]==0,"inside unchanged")
        return {"unchanged":True,"bisections":0}
    case("dual_inside",dual_inside)
    def dual_case(s,u,es,eu):
        ss,uu,info=api.project_dual(s,u)
        error=max(distance(ss,es),distance(flat(uu),flat(eu)))
        require(error<1e-13 and info["bisections"]==80,"known dual projection")
        return {"max_error":error,"bisections":info["bisections"]}
    case("dual_scalar",lambda:dual_case([2.0],[[0.0,0.0]],[1.0],[[0.0,0.0]]))
    case("dual_vector",lambda:dual_case([0.0],[[3.0,4.0]],[0.0],[[.6,.8]]))
    case("dual_joint_budget",lambda:dual_case([2.0,-2.0],[[1.0,0.0],[0.0,1.0]],
                                            [.5,-.5],[[.5,0.0],[0.0,.5]]))
    def margin_floor(floor,expected):
        got=api.project_margin([0.0,2.0,3.0],0,floor,[0.0,1.0,1.0])
        error=distance(got,expected);require(error<1e-13,"known margin projection")
        return {"projected":got,"max_error":error}
    case("margin_interior",lambda:margin_floor(1.0,[7/3,4/3,4/3]))
    case("margin_floor",lambda:margin_floor(5.0,[5.0,2.0,3.0]))
    def operator_adjoint():
        g=[1.,2.,3.];b=[1.,-.5,0.];X=[[1.,.5],[0.,-.25],[.5,1.]]
        W=[[.25,-.5,.75],[-1.,.125,.25]]
        p=api.Problem(g,b,X,2,[(0,2),(1,)])
        q=api.Problem(g,b,X,2,[(0,1,2)])
        s=[.3,-.2,.4];u=[[.5,.1,-.2],[.7,.8,.9],[-.4,.2,.1]]
        Y=[[.1,.2],[-.3,.4]]
        a,v,z=p.apply(W);aa,vv,zz=q.apply(W)
        require(max(distance(a,aa),distance(flat(v),flat(vv)),distance(flat(z),flat(zz)))<1e-13,"owner partition equality")
        # Independently materialized rows of the full linear map A.
        A=[];pair_roster=[(1,0),(2,0),(2,1)]
        for i,j in pair_roster:
            ar=[(1. if r==i-1 else 0.)-(1. if j and r==j-1 else 0.) for r in range(2)]
            A.append([ar[r]*b[t] for r in range(2) for t in range(3)])
            for h in range(3):
                A.append([ar[r]*math.sqrt(3)*((1. if h==t else 0.)-1/3)*g[t]
                          for r in range(2) for t in range(3)])
        dense=[math.fsum(x*y for x,y in zip(row,flat(W),strict=True)) for row in A]
        observed=[x for i in range(3) for x in [a[i],*v[i]]]
        require(distance(dense,observed)<1e-13,"independent dense operator")
        dense_z=[[math.fsum(W[i][r]*X[r][t] for r in range(3)) for t in range(2)] for i in range(2)]
        require(distance(flat(z),flat(dense_z))<1e-13,"dense endpoint")
        dual=[x for i in range(3) for x in [s[i],*u[i]]]
        want=[math.fsum(A[t][r]*dual[t] for t in range(12))+
              math.fsum(Y[r//3][t]*X[r%3][t] for t in range(2)) for r in range(6)]
        actual=flat(p.adjoint(s,u,Y))
        lhs=math.fsum(x*y for x,y in zip(observed,dual,strict=True))+math.fsum(x*y for x,y in zip(flat(z),flat(Y),strict=True))
        rhs=math.fsum(x*y for x,y in zip(flat(W),actual,strict=True))
        error=max(distance(want,actual),abs(lhs-rhs))
        require(error<1e-12,"adjoint identity including non-centered dual vectors")
        return {"max_error":error,"owner_counts":[2,1],"dense_matrix_shape":[12,6]}
    case("operator_adjoint_and_partition",operator_adjoint)
    def partition_refusals():
        count=0
        for bad in ([(0,1)],[(0,1),(1,2)],[(0,True,2)]):
            try:api.partition(3,bad)
            except ValueError:count+=1
            else:raise AssertionError("invalid owner partition admitted")
        require(count==3,"three refusal cases")
        return {"refused":count}
    case("partition_refusals",partition_refusals)
    p=api.Problem([1.,1.,1.],[1.,0.,0.],[[1.,1.5],[0.,-.5],[0.,0.]],1,[(0,),(1,),(2,)])
    def bad_steps():
        try:api.run_fixed_endpoint(p,[[0.,1.]],1,1.,1.)
        except ValueError:return {"rejected_before_iteration":True}
        raise AssertionError("invalid steps admitted")
    case("strict_step_refusal",bad_steps)
    def toy():
        result=api.run_fixed_endpoint(p,[[0.,1.]],4096,.25,.25)
        require(result["iterations"]==4096 and result["step_upper"]==10.5,"frozen trajectory")
        error=distance(result["W"][0],[0.,-2.,-1.])
        require(error<5e-8,"frozen primal coordinate tolerance")
        # Repair the two toy affine constraints exactly, then round the stored candidate.
        stored=struct.pack("<3f",0.,-2.,result["W"][0][2])
        wf=tuple(F.from_float(x) for x in struct.unpack("<3f",stored))
        require(wf[0]==0 and F(3,2)*wf[0]-wf[1]/2==1,"stored F32 hard endpoint")
        q=F(6)+2*(wf[2]+1)**2
        _,upper=root_bound(q)
        s=F.from_float(result["dual_scalars"][0])
        u=[F.from_float(x) for x in result["dual_vectors"][0]]
        scale=max(F(1),abs(s),sum(x*x for x in u))
        s/=scale;u=[x/scale for x in u]
        require(abs(s)<=1 and sum(x*x for x in u)<=1,"exact rational dual membership")
        mean=sum(u)/3;v=[x-mean for x in u];lo3,hi3=root_bound(F(3))
        yy=[F.from_float(x) for x in result["Y"][0]]
        xf=((F(1),F(3,2)),(F(0),F(-1,2)),(F(0),F(0)))
        intervals=[];squares=[]
        for r in range(3):
            products=(lo3*v[r],hi3*v[r])
            atom_lo=(s if r==0 else 0)+min(products)
            atom_hi=(s if r==0 else 0)+max(products)
            base=-sum(yy[t]*xf[r][t] for t in range(2))
            el,eh=base-atom_hi,base-atom_lo
            intervals.append([frac(el),frac(eh)]);squares.append(max(abs(el),abs(eh))**2)
        _,residual=root_bound(sum(squares))
        # Sylvester's criterion gives C0 >= I/4: minors 11/4, 61/16, 11/64.
        lower=max(F(0),-yy[1])/(1+2*residual)
        require(lower*lower<=6 and upper*upper>=6,"bounds contain analytic optimum sqrt(6)")
        gap=upper-lower
        require(F(0)<=gap<=F(1,10**7),"frozen exact primal dual gap tolerance")
        result.update({"max_coordinate_error":error,"stored_f32_sha256":hashlib.sha256(stored).hexdigest(),
          "stored_f32_values":[frac(x) for x in wf],"exact_primal_squared_radius":frac(q),
          "exact_dual_rescale":frac(scale),"stationarity_intervals":intervals,
          "stationarity_norm_upper":frac(residual),"lower_bound":frac(lower),"upper_bound":frac(upper),
          "gap_upper":frac(gap),"gap_upper_float":float(gap),"sqrt_coercivity_lower":frac(F(1,2)),
          "affine_repairs":1,"F32_candidate_roundings":1,"exact_dual_repairs":1})
        return result
    case("one_fixed_4096_step_toy_and_exact_bounds",toy)
def read_bounded(path,cap=65536):
    with path.open("rb") as f:raw=f.read(cap+1)
    require(len(raw)<=cap,"read cap")
    return raw
def canonical(x):return json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
def identity(raw):return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def child(output,expected_protocol_sha):
    started=time.monotonic();cpu=time.process_time();events=[];ledger=None
    result={"status":"STARTED","cases":[],"model_calls":0,"native_calls":0,"network_calls":0}
    raw=read_bounded(ROOT/"protocol.json")
    require(hashlib.sha256(raw).hexdigest()==expected_protocol_sha,"external protocol SHA")
    protocol=json.loads(raw)
    require(canonical(protocol)==raw and protocol["schema"]=="pft.finite-pdhg-qualification.v1","canonical frozen protocol")
    require(sys.version==protocol["python_full"] and list(sys.version_info[:3])==protocol["python_version"],"exact runtime")
    for key,limit in ((resource.RLIMIT_CPU,(6,7)),(resource.RLIMIT_AS,(268435456,268435456)),
                      (resource.RLIMIT_FSIZE,(2097152,2097152)),(resource.RLIMIT_NOFILE,(64,64)),
                      (resource.RLIMIT_CORE,(0,0))):
        require(resource.getrlimit(key)==limit,"actual child resource limit")
    require(len(os.sched_getaffinity(0))==1 and os.getpriority(os.PRIO_PROCESS,0)==15,"one CPU at nice15")
    before={}
    for name,spec in protocol["sources"].items():
        data=read_bounded(ROOT/name);require(identity(data)==spec,"source SHA "+name);before[name]=data
    def timeout(signum,frame):raise TimeoutError("ten second child wall")
    signal.signal(signal.SIGALRM,timeout);signal.setitimer(signal.ITIMER_REAL,10)
    ledger=(output/"EVENTS.jsonl").open("xb")
    def emit(value):
        line=canonical(value)+b"\n";require(len(line)<=4096 and len(events)<20,"event budget")
        ledger.write(line);ledger.flush();os.fsync(ledger.fileno());events.append(value)
    def case(name,fn):
        emit({"case":name,"phase":"start"})
        detail=fn()
        result["cases"].append({"case":name,"status":"PASS","detail":detail})
        emit({"case":name,"phase":"pass"})
    code=1
    try:
        api=types.ModuleType("frozen_pdhg_finite")
        exec(compile(before["pdhg_finite.py"],str(ROOT/"pdhg_finite.py"),"exec"),api.__dict__)
        suite(api,case)
        require([x["case"] for x in result["cases"]]==protocol["case_ids"] and len(events)==20,"complete ordered finite suite")
        require(not any(x in sys.modules for x in ("numpy","torch","scipy","sympy","cvxpy")),"no numerical framework")
        for name,data in before.items():require(read_bounded(ROOT/name)==data,"source bookend")
        require(read_bounded(ROOT/"protocol.json")==raw,"protocol bookend")
        result.update(status="PASS",source_bookends_match=True,protocol_bookend_match=True)
        code=0
    except BaseException as e:
        result.update(status="FAIL",error_type=type(e).__name__,error=str(e)[:2048])
    finally:
        signal.setitimer(signal.ITIMER_REAL,0)
        if ledger is not None:ledger.close()
        result["case_events"]=len(events)
        result["cost"]={"entry_cpu_seconds":time.process_time()-cpu,
                        "entry_wall_seconds":time.monotonic()-started,
                        "max_rss_bytes":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024}
        result["protocol_sha256"]=expected_protocol_sha
        write_once(output/"RESULT.json",canonical(result)+b"\n")
        print(json.dumps({"status":result["status"],"cases":len(result["cases"]),"events":len(events),"cost":result["cost"]}),flush=True)
    return code
def launch(expected_protocol_sha):
    import subprocess
    started=time.monotonic();cpu=time.process_time()
    initial=resource.getrusage(resource.RUSAGE_CHILDREN)
    raw=read_bounded(ROOT/"protocol.json")
    require(hashlib.sha256(raw).hexdigest()==expected_protocol_sha,"launch protocol pin")
    p=json.loads(raw)
    require(sys.version==p["python_full"],"launch runtime")
    for name,spec in p["sources"].items():require(identity(read_bounded(ROOT/name))==spec,"launch source pin")
    output=ROOT/"actual_attempt1";output.mkdir(mode=0o700)
    def limits():
        for key,lim in ((resource.RLIMIT_CPU,(6,7)),(resource.RLIMIT_AS,(268435456,268435456)),
                        (resource.RLIMIT_FSIZE,(2097152,2097152)),(resource.RLIMIT_NOFILE,(64,64)),
                        (resource.RLIMIT_CORE,(0,0))):resource.setrlimit(key,lim)
        os.sched_setaffinity(0,{min(os.sched_getaffinity(0))});os.setpriority(os.PRIO_PROCESS,0,15)
    status={"status":"UNCONFIRMED","protocol_sha256":expected_protocol_sha,"child_created":False}
    with (output/"STDOUT.txt").open("xb") as out,(output/"STDERR.txt").open("xb") as err:
        proc=subprocess.Popen([sys.executable,"-I","-B",str(Path(__file__).resolve()),
            "--child",str(output),expected_protocol_sha],stdin=subprocess.DEVNULL,stdout=out,stderr=err,
            close_fds=True,preexec_fn=limits,env={"PATH":"/usr/bin:/bin","LANG":"C.UTF-8"})
        status.update(child_created=True,pid=proc.pid)
        try:
            code=proc.wait(timeout=12);status.update(exit_code=code,timed_out=False,status="REAPED")
        except subprocess.TimeoutExpired:
            proc.kill();code=proc.wait(timeout=2)
            status.update(exit_code=code,timed_out=True,status="REAPED_AFTER_TIMEOUT")
        out.flush();err.flush();os.fsync(out.fileno());os.fsync(err.fileno())
    final=resource.getrusage(resource.RUSAGE_CHILDREN)
    status.update(child_user_cpu_seconds=final.ru_utime-initial.ru_utime,
                  child_system_cpu_seconds=final.ru_stime-initial.ru_stime,
                  supervisor_cpu_seconds=time.process_time()-cpu,
                  launch_wall_seconds=time.monotonic()-started)
    valid=False
    try:
        result_raw=read_bounded(output/"RESULT.json",262144);result=json.loads(result_raw)
        events_raw=read_bounded(output/"EVENTS.jsonl",131072)
        events=[json.loads(x) for x in events_raw.splitlines()]
        require(result["status"]=="PASS" and result["case_events"]==20,"child result")
        require([x["case"] for x in result["cases"]]==p["case_ids"],"parent ordered cases")
        require(len(events)==20 and all(events[2*i]=={"case":name,"phase":"start"} and
              events[2*i+1]=={"case":name,"phase":"pass"} for i,name in enumerate(p["case_ids"])),"parent ledger")
        for name,spec in p["sources"].items():require(identity(read_bounded(ROOT/name))==spec,"parent source bookend")
        require(read_bounded(ROOT/"protocol.json")==raw,"parent protocol bookend")
        status.update(result_identity=identity(result_raw),events_identity=identity(events_raw),bookends_match=True)
        valid=code==0 and not status["timed_out"]
    except BaseException as e:status["validation_error"]={"type":type(e).__name__,"message":str(e)[:2048]}
    status["accepted"]=valid
    write_once(output/"PROCESS_STATUS.json",canonical(status)+b"\n")
    print(json.dumps(status),flush=True)
    return 0 if valid else 1
if __name__=="__main__":
    if len(sys.argv)==4 and sys.argv[1]=="--child":
        raise SystemExit(child(Path(sys.argv[2]),sys.argv[3]))
    require(len(sys.argv)==2,"external frozen protocol SHA required")
    raise SystemExit(launch(sys.argv[1]))

