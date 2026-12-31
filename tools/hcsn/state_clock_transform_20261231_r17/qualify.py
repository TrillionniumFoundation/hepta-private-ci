"""Fixed R17 real-axis qualification; no run occurs at import."""
import time
ENTRY_STARTED=time.monotonic()
import argparse,ctypes,hashlib,importlib.util,json,math,os,resource,stat,struct,sys,traceback,uuid
from fractions import Fraction as F
from pathlib import Path

REQUEST="hcsn-state-clock-transform-r17-20261231-v1"
DIRECTORY="tools/hcsn/state_clock_transform_20261231_r17"
SOURCE_PATHS=(
    "tools/hcsn/state_generator_20261230_r5/arithmetic.py",
    DIRECTORY+"/real_transform.py",DIRECTORY+"/qualify.py",
    DIRECTORY+"/JOINT_TRANSFORM_ZH.md",DIRECTORY+"/CORE_PROTOCOL_ZH.md",
    DIRECTORY+"/QUALIFICATION_PROTOCOL_ZH.md",
)
ROOT=Path(__file__).resolve().parents[3]
SECONDS=60
FILE_MAX=(3<<20)-8192
TOTAL_MAX=30<<20
OUTPUT_LIMIT=F(1,10**12)
INTERVAL_LIMIT=F(1,10**20)
QS=(F(1,4),F(1),F(4))
SHAPES=(F(-1,2),F(0),F(1,2))
XS=(F(0),F(1,4),F(17,20),F(5,4))
LOGICAL={
    "sqrt_calls":108,"sqrt_integer_roots":216,"sqrt_bracket_checks":432,
    "exp_calls":81,"exp_point_calls":162,"exp_terms":6300,"exp_squares":630,
    "hypergeom_calls":222,"hypergeom_terms":14430,
    "hypergeom_harmonic_terms":4992,"hypergeom_tail_bounds":222,
    "family_calls":72,"transform_calls":47,"renewal_calls":12,
    "exp_series_term":49,"exp_square":9,
    "reference_trig_calls":2,"reference_trig_terms":68,
    "encoded_vectors":45,"encoded_components":270,
    "negative_controls":14,"transform_panels":36,"renewal_panels":9,
    "hypergeom_controls":6,"robin_comparisons":36,
}
CAPS={**LOGICAL,"interval_add":100000,"interval_sub":50000,
      "interval_mul":100000,"interval_div":100000,"endpoint_roundings":500000}
CHECKS={
    "actual_resource_and_arithmetic_ABI","six_source_identities",
    "independent_six_special_function_controls","fourteen_domain_rejections",
    "thirty_six_transforms_and_full_records","thirty_six_robin_comparisons",
    "nine_physical_renewal_readouts","forty_five_actual_vectors",
    "fixed_logical_counts","source_postflight","bounded_complete_artifacts",
    "original_sixty_second_scientific_clock",
}

def need(ok,message):
    if not ok:raise ValueError(message)
def digest(raw):return hashlib.sha256(raw).hexdigest()
def identity(raw):return {"bytes":len(raw),"sha256":digest(raw)}
def wire(obj):
    if isinstance(obj,F):return str(obj)
    if isinstance(obj,dict):return {str(k):wire(v) for k,v in obj.items()}
    if isinstance(obj,(list,tuple)):return [wire(x) for x in obj]
    return obj
def json_bytes(obj):
    return (json.dumps(wire(obj),sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
def strict(raw):
    def pairs(items):
        out={}
        for key,value in items:
            need(key not in out,"Duplicate JSON key");out[key]=value
        return out
    def bad(value):raise ValueError("Nonfinite JSON constant")
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=bad)
def read_file(path,cap):
    path=Path(path)
    need(path.is_file() and not path.is_symlink(),"Regular source/artifact")
    for p in path.parents:need(not p.is_symlink(),"No symlink parent")
    first=path.stat()
    need(stat.S_ISREG(first.st_mode) and first.st_nlink==1
         and 0<=first.st_size<=cap,"Bounded unaliased file")
    raw=path.read_bytes();last=path.stat()
    need((first.st_dev,first.st_ino,first.st_size,first.st_mtime_ns)==
         (last.st_dev,last.st_ino,last.st_size,last.st_mtime_ns)
         and len(raw)==last.st_size,"Stable full read")
    return raw

class Budget:
    def __init__(self):
        self.started=ENTRY_STARTED
        self.counts={k:0 for k in CAPS}
        self.blocked=[]
    def tick(self,key,amount=1):
        need(key in CAPS and type(amount) is int and amount>=0,"Declared work")
        elapsed=time.monotonic()-self.started
        if elapsed>SECONDS or self.counts[key]+amount>CAPS[key]:
            self.blocked.append({"kind":key,"amount":amount,"prior":self.counts[key],
                                 "elapsed":elapsed})
            raise TimeoutError("Fixed R17 time or operation budget")
        self.counts[key]+=amount
    def receipt(self):
        return {"limits":CAPS,"logical_expected":LOGICAL,"counts":dict(self.counts),
                "blocked":list(self.blocked),"elapsed":time.monotonic()-self.started}

class Writer:
    def __init__(self,root):
        self.root=root
        self.attempts=0
        self.completed=0
        self.bytes_written=0
    def scan(self):
        rows=[]
        for p in self.root.iterdir():
            need(p.is_file() and not p.is_symlink(),"Flat regular artifact set")
            rows.append((p,p.stat().st_size))
        return rows
    def save(self,name,obj=None,raw=None):
        need(Path(name).name==name and not name.endswith(".pending"),"Artifact basename")
        need((obj is None)!=(raw is None),"One explicit artifact value")
        body=json_bytes(obj) if raw is None else raw
        need(type(body) is bytes and len(body)<=FILE_MAX,"Bounded complete artifact")
        self.attempts+=1
        existing=self.scan()
        need(len(existing)<158 and sum(n for _,n in existing)+len(body)<=TOTAL_MAX,
             "Whole output budget includes old file and pending replacement")
        target=self.root/name;pending=self.root/(name+".pending")
        with pending.open("xb") as out:
            need(out.write(body)==len(body),"Full artifact write")
            out.flush();os.fsync(out.fileno())
        os.replace(pending,target)
        fd=os.open(self.root,os.O_RDONLY|os.O_DIRECTORY)
        try:os.fsync(fd)
        finally:os.close(fd)
        need(read_file(target,FILE_MAX)==body,"Whole artifact readback")
        self.completed+=1;self.bytes_written+=len(body)
        return {"name":name,**identity(body)}

def source_snapshot():
    path=ROOT/DIRECTORY/"SOURCE_MANIFEST.json"
    raw=read_file(path,65536);manifest=strict(raw)
    need(manifest["schema"]=="hepta.hcsn.r17.science-sources.v1"
         and manifest["request_id"]==REQUEST,"Source manifest contract")
    rows=manifest["files"]
    need(len(rows)==6 and {r["path"] for r in rows}==set(SOURCE_PATHS),"Exact six-source set")
    observed=[]
    for row in rows:
        relative=Path(row["path"])
        need(not relative.is_absolute() and ".." not in relative.parts,"Confined source name")
        body=read_file(ROOT/relative,1<<20)
        actual={"path":row["path"],**identity(body)}
        need(actual==row,"Frozen source "+row["path"])
        observed.append(actual)
    return {"manifest":identity(raw),"files":observed}

def load_module(name,path):
    need(name not in sys.modules,"Fresh explicit library namespace")
    spec=importlib.util.spec_from_file_location(name,path)
    need(spec is not None and spec.loader is not None,"Explicit file loader")
    module=importlib.util.module_from_spec(spec)
    sys.modules[name]=module
    spec.loader.exec_module(module)
    return module

def environment():
    need(sys.platform.startswith("linux") and sys.implementation.name=="cpython"
         and sys.version_info.major==3 and 12<=sys.version_info.minor<=14,
         "Registered Linux CPython arithmetic")
    need(sys.flags.isolated==1 and sys.dont_write_bytecode and not sys.flags.optimize,
         "Isolated unoptimized no-bytecode process")
    need(len(os.sched_getaffinity(0))==1
         and resource.getrlimit(resource.RLIMIT_AS)==(256<<20,256<<20)
         and resource.getrlimit(resource.RLIMIT_CPU)==(75,80)
         and resource.getrlimit(resource.RLIMIT_FSIZE)==(4<<20,4<<20),
         "Actual single-process qualification resources")
    need(sys.float_info.radix==2 and sys.float_info.mant_dig==53
         and sys.float_info.max_exp==1024,"IEEE binary64")
    libc=ctypes.CDLL(None);libc.fegetround.restype=ctypes.c_int
    need(libc.fegetround()==0,"FE_TONEAREST")
    least=struct.unpack("<d",bytes.fromhex("0100000000000000"))[0]
    abi={"gradual_output":struct.pack("<d",float.fromhex("0x1p-1022")*.5).hex()=="0000000000000800",
         "subnormal_input":struct.pack("<d",least*1).hex()=="0100000000000000",
         "least_exact":F.from_float(least)==F(1,1<<1074),
         "tie_even":F.from_float(float(F(1)+F(1,1<<53)))==1}
    need(all(abi.values()),"Actual conversion ABI")
    return {"python":sys.version,"sys_platform":sys.platform,
            "uname":dict(zip(("sysname","nodename","release","version","machine"),os.uname())),
            "affinity":sorted(os.sched_getaffinity(0)),
            "AS":resource.getrlimit(resource.RLIMIT_AS),
            "CPU":resource.getrlimit(resource.RLIMIT_CPU),
            "FSIZE":resource.getrlimit(resource.RLIMIT_FSIZE),
            "abi":abi,"FE_TONEAREST":True,"pid":os.getpid()}

def intersects(a,b):
    return max(a[0],b[0])<=min(a[1],b[1])
def interval_width(a):
    need(len(a)==2 and type(a[0]) is F and type(a[1]) is F and a[0]<=a[1],
         "Exact ordered output interval")
    return a[1]-a[0]

def reference_trig(kind,budget,record):
    need(kind in ("sin","cos"),"Fixed exact trigonometric control")
    budget.tick("reference_trig_calls")
    x=F(1,2);term=x if kind=="sin" else F(1)
    total=F(0);upper=None
    record.update(status="started",kind=kind,x=x,terms=[])
    for n in range(34):
        budget.tick("reference_trig_terms")
        total+=term
        record["terms"].append({"n":n,"term":term,"sum":total})
        if n==32:upper=total
        if n<33:
            start=2*n+(2 if kind=="sin" else 1)
            term=-term*x*x/(start*(start+1))
    need(total<=upper,"Independent alternating Taylor enclosure")
    record.update(status="completed",interval=(total,upper),exact_fraction_arithmetic=True)
    return total,upper

def controls(core,reference,budget,record):
    record.update(status="started",reference_exponential={},reference_trig=[],cases=[])
    low,high=reference.exp_negative_interval(F(1,2),budget)
    e=(F(low,reference.POISSON_DEN),F(high,reference.POISSON_DEN))
    record["reference_exponential"]={"argument":F(1,2),"interval":e,
        "low_count":str(low),"high_count":str(high),"denominator":str(reference.POISSON_DEN),
        "source":SOURCE_PATHS[0],"rational_Taylor_terms":49,"outward_squares":9}
    trig={}
    for name in ("sin","cos"):
        row={};record["reference_trig"].append(row)
        trig[name]=reference_trig(name,budget,row)
    cosh=((1/e[1]+e[0])/2,(1/e[0]+e[1])/2)
    twice_sinh=(1/e[1]-e[1],1/e[0]-e[0])
    A=core.Arithmetic(budget)
    for b in (F(1,2),F(3,2)):
        for z in (F(-1,16),F(0),F(1,16)):
            budget.tick("hypergeom_controls")
            row={"b":b,"z":z,"core":{}}
            record["cases"].append(row)
            value,db=A.hypergeom(core.point(b),core.point(z),row["core"],True)
            if z==0:oracle=(F(1),F(1))
            elif z>0:oracle=cosh if b==F(1,2) else twice_sinh
            else:oracle=trig["cos"] if b==F(1,2) else (2*trig["sin"][0],2*trig["sin"][1])
            row.update(oracle=oracle,overlap=intersects(value,oracle),
                       width=interval_width(value),
                       zero_parameter_derivative=(db==(F(0),F(0))) if z==0 else None)
            row["accepted"]=(row["overlap"] and row["width"]<=INTERVAL_LIMIT
                             and (z!=0 or row["zero_parameter_derivative"]))
            need(row["accepted"],"Independent 0F1 exact-identity control")
    record.update(status="completed",accepted=True)
    return record

def robin_comparison(core,row,budget,record):
    budget.tick("robin_comparisons")
    A=core.Arithmetic(budget);p=row["parameters"]
    attenuation=row["primitives"]["state_attenuation"]["interval"]
    shape=A.scale(attenuation,abs(p["theta"]))
    lower_clock=A.sub(core.ONE,shape);upper_clock=A.add(core.ONE,shape)
    record.update(status="started",lower_clock=lower_clock,upper_clock=upper_clock,roots=[])
    bounds=[]
    for clock in (lower_clock,upper_clock):
        root={};record["roots"].append(root)
        discriminant=A.add(core.point(p["beta"]**2),
            A.scale(clock,4*p["D"]*p["s"]*p["q"]))
        gamma=A.sqrt(discriminant,root)
        bounds.append(A.scale(A.sub(gamma,core.point(p["beta"])),F(1)/(2*p["D"])))
    allowed=(bounds[0][0],bounds[1][1])
    need(allowed[0]>0 and row["robin"][0]>0,"Positive tail derivative")
    overlap=intersects(row["robin"],allowed)
    need(overlap,"Independent clock-comparison Robin range")
    record.update(status="completed",bounds=bounds,allowed=allowed,
                  actual_robin=row["robin"],accepted=overlap,
                  scope="Compatibility with analytic clock-comparison bound; full error is the stored interval.")
    return record

def reject_transform_inputs(core,budget,records):
    base={"beta":F(1,2),"diffusion":F(8,25),"alpha":F(1),"scale":F(1),
          "shape":F(0),"q":F(1,4),"x":F(1,4)}
    positive="Positive diffusion/drift/clock and real Laplace domain"
    cases=(
        ("zero_beta","beta",F(0),positive),("zero_D","diffusion",F(0),positive),
        ("zero_alpha","alpha",F(0),positive),("zero_scale","scale",F(0),positive),
        ("unit_shape","shape",F(1),positive),("zero_q","q",F(0),positive),
        ("negative_x","x",F(-1),positive),("float_q","q",.25,"Exact real scalar"),
        ("boolean_x","x",True,"Exact real scalar"),("string_q","q","1/4","Exact real scalar"),
        ("oversize_q","q",F(1,1<<257),"Coordinate bit limit"),
    )
    for name,key,value,message in cases:
        budget.tick("negative_controls")
        row={"name":name,"stage":"transform_input","status":"started","prefix":{}}
        records.append(row);params=dict(base);params[key]=value
        before=budget.counts["hypergeom_calls"]
        try:core.transform(**params,budget=budget,record=row["prefix"])
        except ValueError as error:
            row.update(error_type=type(error).__name__,error=str(error),
                       accepted=str(error)==message and budget.counts["hypergeom_calls"]==before)
        else:row["accepted"]=False
        need(row["accepted"],"Specific transform rejection before model work")
        row["status"]="completed"

def reject_renewal_inputs(core,budget,records,models):
    q=F(1,4)
    first=models[(q,F(-1,2),F(1,4))]
    reset=models[(q,F(-1,2),F(17,20))]
    wrong=models[(q,F(1,2),F(17,20))]
    boundary=models[(q,F(-1,2),F(0))]
    cases=(("zero_h",first,reset,F(0),"Completed transforms and positive physical refractory time"),
           ("different_shape",first,wrong,F(1,5),"One fixed dynamics and strictly positive reset"),
           ("zero_reset",first,boundary,F(1,5),"One fixed dynamics and strictly positive reset"))
    for name,f,r,h,message in cases:
        budget.tick("negative_controls")
        row={"name":name,"stage":"renewal_input","status":"started","prefix":{}}
        records.append(row);before=budget.counts["exp_calls"]
        try:core.renewal(f,r,h=h,budget=budget,record=row["prefix"])
        except ValueError as error:
            row.update(error_type=type(error).__name__,error=str(error),
                       accepted=str(error)==message and budget.counts["exp_calls"]==before)
        else:row["accepted"]=False
        need(row["accepted"],"Specific renewal rejection before exponential work")
        row["status"]="completed"

def encode_vector(name,fields,writer,budget,record):
    budget.tick("encoded_vectors")
    need(len(fields)==6,"Six registered readouts")
    record.update(status="started",components=[])
    values=[]
    for key,interval in fields:
        budget.tick("encoded_components")
        width=interval_width(interval)
        value=float((interval[0]+interval[1])/2)
        need(math.isfinite(value),"Finite binary64 output")
        values.append(value)
        record["components"].append({"name":key,"interval":interval,"width":width})
    body=struct.pack("<6d",*values)
    artifact=writer.save(name,raw=body)
    actual=read_file(writer.root/name,48)
    need(actual==body and len(actual)==48,"Exact stored six-vector bytes")
    decoded=struct.unpack("<6d",actual)
    for row,value in zip(record["components"],decoded):
        exact=F.from_float(value)
        error=max(abs(exact-row["interval"][0]),abs(exact-row["interval"][1]))
        row.update(float_hex=value.hex(),stored_exact=exact,error_upper=error,
            accepted=row["width"]<=INTERVAL_LIMIT and error<=OUTPUT_LIMIT)
        need(row["accepted"],"Stored binary64 full-interval error gate")
    record.update(status="completed",artifact=artifact,actual_bytes_hex=actual.hex(),
        accepted=True,global_qualification_requires_final_twelve_gates=True)
    return record

def thin_model(row):
    keys=("status","parameters","L","dx","dxx","dshape","dscale","robin")
    return {key:row[key] for key in keys}

def transform_checks(row):
    p=row["parameters"];x=p["x"]
    positive=(0<row["L"][0]<=row["L"][1]<=1 and row["robin"][0]>0)
    signs=(row["dx"][1]<0 and (x==0 or
        (row["dshape"][1]<0 and row["dscale"][1]<0)))
    residual=(row["ode_residual"][0]<=0<=row["ode_residual"][1]
              and interval_width(row["ode_residual"])<=INTERVAL_LIMIT)
    boundary=(x!=0 or (row["L"]==(F(1),F(1))
        and row["dshape"][0]<=0<=row["dshape"][1]
        and row["dscale"][0]<=0<=row["dscale"][1]))
    degeneration=(p["theta"]!=0 or
        intersects(row["L"],row["primitives"]["spatial_prefactor"]["interval"]))
    result={"positive_probability_and_robin":positive,
            "analytic_monotonicity":signs,"ODE_residual":residual,
            "boundary_identities":boundary,"constant_clock_limit":degeneration}
    need(all(result.values()),"Transform sign, boundary or ODE control")
    return result

class Run:
    def __init__(self,args):
        self.args=args
        self.output=Path(args.output).resolve()
        need(not self.output.exists() and self.output.parent.is_dir(),"Exclusive scientific output")
        self.output.mkdir(mode=0o700)
        self.writer=Writer(self.output)
        self.budget=Budget()
        self.current=None
        self.core=None
        self.reference=None
        self.models={}
        self.model_artifacts={}
        self.result={"schema":"hepta.hcsn.r17.real-axis-qualification.v1",
            "request_id":REQUEST,"execution_id":str(uuid.uuid4()),
            "provider":args.provider,"status":"started","accepted":False,
            "checks":{},"failures":[],"transforms":[],"renewals":[],
            "negative_controls":[],"source_snapshot_attempts":0,
            "source_snapshots_completed":0,"library_import_attempts":0,
            "library_imports_completed":0,"current_stage":"initial",
            "new_ODE_solves":0,"new_stochastic_paths":0,"BP_calls":0,
            "gradient_descent_steps":0,"new_parameter_fields":0,
            "child_processes_started_by_qualification":0,"runtime_adopted":False,
            "scope":"Fixed real-axis mathematical operator outputs, not trained model weights",
            "global_qualification_requires_outer_terminal_and_full_archive":True}
        self.save()
    def save(self):
        self.result["budget"]=self.budget.receipt()
        self.result["io"]={"attempts_before_this_write":self.writer.attempts,
            "completed_before_this_write":self.writer.completed,
            "bytes_written_before_this_write":self.writer.bytes_written}
        return self.writer.save("RESULTS.json",obj=self.result)
    def stage(self,name,current=None):
        self.result["current_stage"]=name;self.current=current
        self.save()
    def sources(self):
        self.result["source_snapshot_attempts"]+=1
        observed=source_snapshot()
        self.result["source_snapshots_completed"]+=1
        return observed
    def execute(self):
        self.result["environment"]=environment()
        self.result["checks"]["actual_resource_and_arithmetic_ABI"]=True
        self.result["source_before"]=self.sources()
        self.result["checks"]["six_source_identities"]=True
        need(not any(n.startswith("r17_qualified_") for n in sys.modules),"No earlier model namespace")
        self.result["library_import_attempts"]+=1
        self.core=load_module("r17_qualified_core",ROOT/DIRECTORY/"real_transform.py")
        self.result["library_imports_completed"]+=1
        self.result["library_import_attempts"]+=1
        self.reference=load_module("r17_qualified_reference",ROOT/SOURCE_PATHS[0])
        self.result["library_imports_completed"]+=1
        need(set(self.core.COUNTERS)<=set(CAPS),"All primitive counters registered")
        self.stage("transform_domain_controls")
        reject_transform_inputs(self.core,self.budget,self.result["negative_controls"])
        self.current={}
        self.stage("independent_hypergeom_controls",self.current)
        controls(self.core,self.reference,self.budget,self.current)
        artifact=self.writer.save("INDEPENDENT_CONTROLS.json",obj=self.current)
        self.result["independent_controls"]={"artifact":artifact,"accepted":True,"cases":6}
        self.result["checks"]["independent_six_special_function_controls"]=True
        self.current=None
        self.transform_panel()
        self.renewal_panel()
        self.stage("renewal_domain_controls")
        reject_renewal_inputs(self.core,self.budget,self.result["negative_controls"],self.models)
        self.result["negative_artifact"]=self.writer.save("NEGATIVE_CONTROLS.json",
                                                        obj=self.result["negative_controls"])
        self.result["checks"]["fourteen_domain_rejections"]=(
            len(self.result["negative_controls"])==14
            and all(r["accepted"] is True for r in self.result["negative_controls"]))
        self.result["status"]="computed"

    def transform_panel(self):
        index=0
        for q in QS:
            for shape in SHAPES:
                for x in XS:
                    self.budget.tick("transform_panels")
                    current={"index":index,"q":q,"shape":shape,"x":x,
                             "status":"started","model":{},"robin":{},"encoding":{}}
                    self.stage("transform_%02d"%index,current)
                    model=self.core.transform(beta=F(1,2),diffusion=F(8,25),
                        alpha=F(1),scale=F(1),shape=shape,q=q,x=x,
                        budget=self.budget,record=current["model"])
                    current["checks"]=transform_checks(model)
                    robin_comparison(self.core,model,self.budget,current["robin"])
                    names=("L","dx","dxx","dshape","dscale","robin")
                    encoding=encode_vector("TRANSFORM_%02d.f64"%index,
                        [(name,model[name]) for name in names],self.writer,self.budget,current["encoding"])
                    current.update(status="completed",local_checks_accepted=True)
                    artifact=self.writer.save("TRANSFORM_%02d.json"%index,obj=current)
                    key=(q,shape,x)
                    self.models[key]=thin_model(model)
                    self.model_artifacts[key]=artifact
                    self.result["transforms"].append({"index":index,"q":q,"shape":shape,"x":x,
                        "artifact":artifact,"vector":encoding["artifact"],
                        "max_encoded_error":max(r["error_upper"] for r in encoding["components"]),
                        "max_interval_width":max(r["width"] for r in encoding["components"]),
                        "local_checks_accepted":True,"robin_accepted":current["robin"]["accepted"]})
                    self.current=None;self.save();index+=1
        self.result["checks"]["thirty_six_transforms_and_full_records"]=(
            len(self.result["transforms"])==36
            and all(r["local_checks_accepted"] is True for r in self.result["transforms"]))
        self.result["checks"]["thirty_six_robin_comparisons"]=(
            len(self.result["transforms"])==36
            and all(r["robin_accepted"] is True for r in self.result["transforms"]))

    def renewal_panel(self):
        index=0
        for q in QS:
            for shape in SHAPES:
                self.budget.tick("renewal_panels")
                fk=(q,shape,F(1,4));rk=(q,shape,F(17,20))
                current={"index":index,"q":q,"shape":shape,"status":"started",
                         "first_artifact":self.model_artifacts[fk],
                         "reset_artifact":self.model_artifacts[rk],"model":{},"encoding":{}}
                self.stage("renewal_%02d"%index,current)
                model=self.core.renewal(self.models[fk],self.models[rk],h=F(1,5),
                                       budget=self.budget,record=current["model"])
                fields=[(name,model[name]) for name in
                    ("event_measure_laplace","mean_count_laplace","second_count_moment_laplace")]
                fields.extend((("event_dshape",model["event_derivatives"]["dshape"]),
                               ("event_dscale",model["event_derivatives"]["dscale"]),
                               ("event_dh",model["event_refractory_derivative"])))
                need(model["denominator"][0]>0 and all(v[0]>0 for _,v in fields[:3])
                     and all(v[1]<0 for _,v in fields[3:]),"Renewal positivity and monotonicity")
                encoding=encode_vector("RENEWAL_%02d.f64"%index,fields,self.writer,self.budget,current["encoding"])
                current.update(status="completed",local_checks_accepted=True)
                artifact=self.writer.save("RENEWAL_%02d.json"%index,obj=current)
                self.result["renewals"].append({"index":index,"q":q,"shape":shape,
                    "artifact":artifact,"vector":encoding["artifact"],
                    "max_encoded_error":max(r["error_upper"] for r in encoding["components"]),
                    "max_interval_width":max(r["width"] for r in encoding["components"]),
                    "local_checks_accepted":True})
                self.current=None;self.save();index+=1
        self.result["checks"]["nine_physical_renewal_readouts"]=(
            len(self.result["renewals"])==9
            and all(r["local_checks_accepted"] is True for r in self.result["renewals"]))

    def finish(self):
        if self.current is not None:
            try:
                self.result["last_prefix"]=self.writer.save("LAST_PREFIX.json",obj=self.current)
            except BaseException as error:
                self.result["failures"].append({"phase":"save_last_prefix","type":type(error).__name__,
                                               "message":str(error)})
        try:
            after=self.sources()
            self.result["source_after"]=after
            paths={"r17_qualified_core":ROOT/DIRECTORY/"real_transform.py",
                   "r17_qualified_reference":ROOT/SOURCE_PATHS[0]}
            actual={}
            for name,path in paths.items():
                module=sys.modules.get(name)
                need(module is not None and Path(module.__file__).resolve()==path.resolve(),
                     "Actual qualified module source")
                actual[name]=str(Path(module.__file__).resolve())
            self.result["module_paths"]=actual
            self.result["environment_after"]=environment()
            self.result["checks"]["source_postflight"]=(after==self.result.get("source_before"))
        except BaseException as error:
            self.result["checks"]["source_postflight"]=False
            self.result["failures"].append({"phase":"source_postflight","type":type(error).__name__,
                                           "message":str(error)})
        try:
            completed=self.result["transforms"]+self.result["renewals"]
            readbacks=[]
            for row in completed:
                for kind in ("artifact","vector"):
                    pin=row[kind]
                    raw=read_file(self.output/pin["name"],FILE_MAX)
                    need(identity(raw)=={k:pin[k] for k in ("bytes","sha256")},
                         "Final complete numeric record/vector identity")
                    if kind=="vector":
                        need(len(raw)==48,"Final six-vector length")
                        need(all(math.isfinite(v) for v in struct.unpack("<6d",raw)),
                             "Final finite encoded values")
                        readbacks.append(dict(pin))
            self.result["final_vector_readbacks"]=readbacks
            self.result["checks"]["forty_five_actual_vectors"]=(
                len(completed)==45 and len(readbacks)==45
                and sum(r["bytes"] for r in readbacks)==2160)
        except BaseException as error:
            self.result["checks"]["forty_five_actual_vectors"]=False
            self.result["failures"].append({"phase":"final_artifact_readback",
                "type":type(error).__name__,"message":str(error)})
        identities={name:self.budget.counts[name]==expected for name,expected in LOGICAL.items()}
        self.result["logical_count_identities"]=identities
        self.result["checks"]["fixed_logical_counts"]=(all(identities.values())
                                                       and not self.budget.blocked)
        try:
            rows=[]
            for path,size in self.writer.scan():
                need(not path.name.endswith(".pending") and size<=FILE_MAX,
                     "No incomplete artifact and bounded member")
                if path.name not in ("RESULTS.json","ARTIFACT_INDEX.json","EXECUTION_RECEIPT.json"):
                    raw=read_file(path,FILE_MAX)
                    rows.append({"name":path.name,**identity(raw)})
            self.result["artifact_index"]=self.writer.save("ARTIFACT_INDEX.json",
                obj={"schema":"hepta.hcsn.r17.full-artifact-index.v1",
                     "request_id":REQUEST,"files":sorted(rows,key=lambda row:row["name"]),
                     "excludes_mutable_final":["RESULTS.json","ARTIFACT_INDEX.json","EXECUTION_RECEIPT.json"]})
            actual=self.writer.scan()
            self.result["artifact_totals_before_final_result"]={
                "files":len(actual),"bytes":sum(n for _,n in actual)}
            self.result["checks"]["bounded_complete_artifacts"]=(
                len(actual)<158 and sum(n for _,n in actual)<=TOTAL_MAX
                and self.writer.attempts==self.writer.completed)
        except BaseException as error:
            self.result["checks"]["bounded_complete_artifacts"]=False
            self.result["failures"].append({"phase":"complete_artifact_index",
                "type":type(error).__name__,"message":str(error)})
        elapsed=time.monotonic()-ENTRY_STARTED
        self.result["elapsed_before_final_result_write"]=elapsed
        self.result["checks"]["original_sixty_second_scientific_clock"]=elapsed<=SECONDS
        for key in CHECKS:self.result["checks"].setdefault(key,False)
        accepted=(self.result["status"]=="computed"
                  and set(self.result["checks"])==CHECKS
                  and all(value is True for value in self.result["checks"].values())
                  and not self.result["failures"])
        self.result["accepted"]=accepted
        self.result["status"]="accepted" if accepted else "failed"
        self.result["qualified_operator_vectors"]=45 if accepted else 0
        self.result["current_stage"]="finalized"
        result_pin=self.save()
        through_write=time.monotonic()-ENTRY_STARTED
        if through_write>SECONDS and accepted:
            self.result["accepted"]=False
            self.result["status"]="failed"
            self.result["qualified_operator_vectors"]=0
            self.result["checks"]["original_sixty_second_scientific_clock"]=False
            self.result["failures"].append({"phase":"final_result_write",
                "type":"TimeoutError","message":"Original scientific clock exceeded during final result persistence"})
            result_pin=self.save()
            through_write=time.monotonic()-ENTRY_STARTED
        receipt={"schema":"hepta.hcsn.r17.scientific-execution-receipt.v1",
            "request_id":REQUEST,"execution_id":self.result["execution_id"],
            "provider":self.args.provider,"pid":os.getpid(),
            "accepted_by_scientific_driver":self.result["accepted"],
            "result":result_pin,"elapsed_through_final_result_write":through_write,
            "source_before":self.result.get("source_before"),
            "source_after":self.result.get("source_after"),
            "actual_vectors_retained":len(self.result.get("final_vector_readbacks",[])),
            "qualified_operator_vectors":self.result["qualified_operator_vectors"],
            "child_processes_started_by_qualification":0,
            "runtime_adopted":False,
            "global_qualification_requires_outer_runpy_time_and_terminal_and_full_archive":True}
        self.writer.save("EXECUTION_RECEIPT.json",obj=receipt)
        return receipt

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--output",required=True)
    parser.add_argument("--provider",required=True,choices=("colab","kaggle","rog"))
    args=parser.parse_args()
    run=None
    try:
        run=Run(args)
        try:run.execute()
        except BaseException as error:
            run.result["failures"].append({"phase":run.result["current_stage"],
                "type":type(error).__name__,"message":str(error),
                "traceback":traceback.format_exc()})
        receipt=run.finish()
        print(json.dumps({"request_id":REQUEST,"execution_id":receipt["execution_id"],
            "accepted":receipt["accepted_by_scientific_driver"],"result":receipt["result"],
            "elapsed_through_receipt":time.monotonic()-ENTRY_STARTED},
            sort_keys=True,separators=(",",":")),flush=True)
        return 0 if receipt["accepted_by_scientific_driver"] else 2
    except BaseException as error:
        print(json.dumps({"request_id":REQUEST,"fatal_type":type(error).__name__,
            "fatal_message":str(error),"elapsed":time.monotonic()-ENTRY_STARTED,
            "completed_result_available":False,
            "output":str(run.output) if run is not None else None},sort_keys=True),flush=True)
        return 3

if __name__=="__main__":
    raise SystemExit(main())
