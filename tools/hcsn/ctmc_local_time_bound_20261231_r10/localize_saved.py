"""R10: frozen rational localization of complete saved R9 bounds.
No model, transform, exponential, trigonometric or trajectory call.
The original R9 result is read-only and remains scientifically rejected.
"""
import argparse
from contextlib import contextmanager
from fractions import Fraction as Q
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import sys
from time import monotonic
from uuid import uuid4

HERE=Path(__file__).resolve().parent
REQUEST="hcsn-ctmc-local-time-r10-20261231-v1"
INPUT_BYTES=4624366
INPUT_SHA="a56cefea86d7c21bb3e9d45b73f08982b003c2cb1b17b8c2c9730c0a542b746f"
INPUT_EXECUTION="8e74fdd6-8eae-4e2d-8980-3dddb5b58ebc"
R9_MANIFEST="e4fd6841c2438b2f9dffee08eab9280f0e38e768573dceafc2cb17c44032ac92"
SOURCE_NAMES={"localize_saved.py","THEORY_ZH.md","PROTOCOL_ZH.md"}
GRID=1<<192
GATE=Q(1,50)
STEP,RADIUS,QSHIFT=Q(3,320),Q(3,640),Q(1,2)
FACTOR_DENOMINATOR=1-QSHIFT*RADIUS
SCIENCE_SECONDS=15.0
CHANNELS=("fresh","mixed")
EXPECTED={
    "input_read":2,"source_manifest_read":2,"source_file_read":6,
    "row_admission":3,"channel_preparation":6,"cell":768,
    "exact_product":6,"ratio_down":6,"ratio_up":774,
    "product_up":2304,"sum_up":1536,"minimum":2304,
}
LIMITS={**EXPECTED,"exact_parse":100000,"snapshot":128}
OLD_R9_COUNTS={"input_admission":1,"input_row":6,"input_node":1252,
    "configuration":3,"context":3,"refine_parent":233,"refine_leaf":466,
    "jet":466,"time_cell":384,"frequency_cell":59648,"phase":119296,
    "setup":1,"pi_term":80,"coefficient":66}

def require(test,message):
    if not test: raise ValueError(message)

def wire(value):
    if type(value) is Q: return str(value)
    if isinstance(value,dict): return {str(k):wire(v) for k,v in value.items()}
    if isinstance(value,(list,tuple)): return [wire(v) for v in value]
    return value

def strict_json(raw):
    def pairs(items):
        out={}
        for key,value in items:
            require(key not in out,"Duplicate JSON key")
            out[key]=value
        return out
    def bad(value): raise ValueError("Nonfinite JSON: "+value)
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=bad)

class Budget:
    def __init__(self):
        self.started=monotonic()
        self.counts={}
        self.events=[]
        self.failures=[]

    def begin(self,kind):
        row=self.counts.setdefault(kind,{"started":0,"completed":0,"failed":0})
        row["started"]+=1
        try:
            require(kind in LIMITS and row["started"]<=LIMITS[kind],
                    "Frozen request cap: "+kind)
            if monotonic()-self.started>SCIENCE_SECONDS:
                raise TimeoutError("Fixed R10 scientific deadline")
        except BaseException as error:
            row["failed"]+=1
            self.failures.append({"kind":kind,"phase":"admission","error":repr(error)})
            raise

    def call(self,kind,fn):
        self.begin(kind)
        try: answer=fn()
        except BaseException as error:
            self.counts[kind]["failed"]+=1
            self.failures.append({"kind":kind,"phase":"operation","error":repr(error)})
            raise
        self.counts[kind]["completed"]+=1
        return answer

    @contextmanager
    def request(self,kind,detail):
        event={"kind":kind,"detail":detail,"status":"started"}
        self.events.append(event)
        begun=False
        start=monotonic()
        try:
            self.begin(kind);begun=True
            yield event
        except BaseException as error:
            if begun:
                self.counts[kind]["failed"]+=1
                self.failures.append({"kind":kind,"phase":"request","error":repr(error)})
            event.update(status="failed",error=repr(error))
            raise
        else:
            self.counts[kind]["completed"]+=1
            event["status"]="completed"
        finally: event["elapsed_seconds"]=monotonic()-start

    def snapshot(self):
        return {"limits":LIMITS,"counts":self.counts,"events":self.events,
                "failures":self.failures,"elapsed_seconds":monotonic()-self.started}

def exact(value,budget):
    def parse():
        require(type(value) in (str,int,Q),"Exact rational string or native integer required")
        out=Q(value)
        require(out.numerator.bit_length()<=65536 and out.denominator.bit_length()<=65536,
                "Bounded saved rational representation")
        return out
    return budget.call("exact_parse",parse)

def interval(value,budget,nonnegative=True):
    require(type(value) in (tuple,list) and len(value)==2,"Saved interval shape")
    lo,hi=(exact(v,budget) for v in value)
    require(lo<=hi and (not nonnegative or lo>=0),"Ordered nonnegative saved interval")
    return lo,hi

def up(value):
    return Q(-((-value.numerator*GRID)//value.denominator),GRID)

def down(value):
    return Q((value.numerator*GRID)//value.denominator,GRID)

def ratio_up(a,b,budget):
    require(a>=0 and b>0,"Positive upper-division domain")
    return budget.call("ratio_up",lambda:up(a/b))

def ratio_down(a,b,budget):
    require(a>0 and b>0,"Strict positive lower-division domain")
    return budget.call("ratio_down",lambda:down(a/b))

def product_up(a,b,budget):
    require(a>=0 and b>=0,"Nonnegative upper product")
    return budget.call("product_up",lambda:up(a*b))

def sum_up(values,budget):
    require(all(v>=0 for v in values),"Nonnegative upper sum")
    return budget.call("sum_up",lambda:up(sum(values,Q(0))))

def minimum(a,b,budget):
    require(a>=0 and b>=0,"Nonnegative bound intersection")
    return budget.call("minimum",lambda:min(a,b))

def file_bytes(path,cap):
    require(path.is_file() and not path.is_symlink(),"Regular non-symlink source/input")
    before=path.stat()
    require(0<=before.st_size<=cap,"Bounded file size")
    raw=path.read_bytes()
    after=path.stat()
    require((before.st_ino,before.st_size,before.st_mtime_ns)==
            (after.st_ino,after.st_size,after.st_mtime_ns) and len(raw)==after.st_size,
            "File changed during read")
    return raw

def source_binding(budget):
    raw=budget.call("source_manifest_read",lambda:file_bytes(HERE/"SOURCE_MANIFEST.json",32768))
    obj=strict_json(raw)
    require(obj["schema"]=="hepta.hcsn.ctmc-local-time-source.v1"
            and obj["request_id"]==REQUEST,"Frozen source manifest identity")
    require(len(obj["files"])==3 and {x["path"] for x in obj["files"]}==SOURCE_NAMES,
            "Exact three-file scientific source set")
    rows=[]
    for item in obj["files"]:
        body=budget.call("source_file_read",lambda p=HERE/item["path"]:file_bytes(p,1048576))
        row={"path":item["path"],"bytes":len(body),"sha256":hashlib.sha256(body).hexdigest()}
        require(row==item,"Frozen scientific bytes: "+item["path"])
        rows.append(row)
    return {"manifest_sha256":hashlib.sha256(raw).hexdigest(),"files":rows}

def atomic_json(path,obj):
    raw=(json.dumps(wire(obj),indent=2,sort_keys=True)+"\n").encode()
    require(len(raw)<=16*1024**2,"Fixed JSON file size")
    temporary=path.with_name(path.name+".tmp."+uuid4().hex)
    with temporary.open("xb") as f:
        f.write(raw);f.flush();os.fsync(f.fileno())
    os.replace(temporary,path)
    fd=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY)
    try: os.fsync(fd)
    finally: os.close(fd)

def admit(path,budget,record):
    record.update(status="started",expected_bytes=INPUT_BYTES,expected_sha256=INPUT_SHA)
    raw=budget.call("input_read",lambda:file_bytes(path,INPUT_BYTES))
    record.update(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
    require(record["bytes"]==INPUT_BYTES and record["sha256"]==INPUT_SHA,"Complete fixed R9 input")
    obj=strict_json(raw)
    require(obj["schema"]=="hepta.hcsn.ctmc-signed-refined-bound.v1" and
            obj["execution_id"]==INPUT_EXECUTION and obj["status"]=="joint_bound_rejected"
            and obj["acceptance"] is False,"Preserved original scientific rejection")
    require(obj["sources"]["manifest_sha256"]==R9_MANIFEST and
            obj["sources_unchanged_after"] is True and not obj["postflight_failures"],
            "Original source and postflight evidence")
    require(obj["input"]["sha256"]=="4d5d766fe30ece76b08e901910fecafac04949df2bb659871425a3421476a612"
            and obj["prior_signed_input"]["sha256"]=="9bb02045eacf761508aa5c3f5320ea2946c7ec52009fc18a2e158408170a2d4f"
            and obj["input"]["unchanged_after"] is True
            and obj["prior_signed_input"]["unchanged_after"] is True,"Original two-input chain")
    expected_parameters={"q":"1/2","omega":"4096","internal_lambda":"256","T":"6/5",
        "time_cells":128,"time_step":"3/320","gate":"1/50","precision":48,
        "frequency_bisection_depth":1}
    require(obj["frozen_parameters"]==expected_parameters,"Unchanged model/quad/time constants")
    require(obj["new_transform_jets"]==obj["new_transform_jet_attempts"]==
            obj["completed_new_frequency_leaves"]==466 and obj["new_transform_jet_failed"]==0
            and obj["completed_time_cells"]==384 and obj["completed_channel_centers"]==768
            and obj["completed_signed_time_integral_outputs"]==1536,"All original local work completed")
    require(len(obj["primitive_checks"])==6 and all(v is True for v in obj["primitive_checks"].values())
            and not obj["budget"]["failures"],"Original actual arithmetic completion")
    for kind,count in OLD_R9_COUNTS.items():
        require(obj["budget"]["attempts"][kind]=={"started":count,"completed":count,"failed":0}
                and obj["structural_counts_verified"][kind]==obj["budget"]["attempts"][kind],
                "Original complete count: "+kind)
    require(all(v["started"]==v["completed"] and v["failed"]==0
                and v["started"]<=obj["budget"]["limits"][k]
                for k,v in obj["budget"]["attempts"].items()),"Original primitive caps")
    require([r["name"] for r in obj["rows"]]==["mu0_coarse","mu1_coarse","mu2_coarse"],
            "Three original coarse rows")
    record.update(status="completed",execution_id=obj["execution_id"],
                  original_acceptance=False,original_science_seconds=obj["science_seconds"],
                  original_status=obj["status"])
    return obj


def admit_row(source,index,budget,record):
    with budget.request("row_admission",{"row":index}):
        require(source["name"]=="mu%d_coarse"%index and
                exact(source["mu"],budget)==(Q(-1,5),Q(0),Q(1,5))[index] and
                exact(source["delta"],budget)==Q(1,8),"Original physical row")
        require(source["status"] in ("completed","joint_bound_rejected")
                and len(source["cells"])==128,"Complete original row")
        require(set(source["channel_gates"])==set(CHANNELS) and
                all(source["channel_gates"][ch] is (index!=0) for ch in CHANNELS),
                "Preserve original four-pass/two-reject result")
        require(len(source["new_leaves"])==(150,152,164)[index] and
                all(n["status"]=="completed" for n in source["new_leaves"]),
                "All original new center jets completed")
        for j,cell in enumerate(source["cells"]):
            require(cell["index"]==j and cell["status"]=="completed" and
                    exact(cell["left"],budget)==j*STEP and
                    exact(cell["right"],budget)==(j+1)*STEP and
                    exact(cell["center"],budget)==(Q(j)+Q(1,2))*STEP,
                    "Original complete closed-time coverage")
            require(cell["completed_frequency_cells"]==(150,152,164)[index]
                    and set(cell["channels"])==set(CHANNELS)
                    and all(cell["channels"][ch]["status"]=="completed" for ch in CHANNELS),
                    "Complete original cell inclusion")
        record.update(name=source["name"],mu=source["mu"],delta=source["delta"],
                      original_status=source["status"],
                      original_channel_gates=dict(source["channel_gates"]),
                      status="admitted",channels=[])

def prepare_channel(source,ch,budget,record):
    old=source["preparation"][ch]
    record.update(channel=ch,status="preparation_started",original_preparation=old,
                  rational_inputs={},cells=[],accepted=False)
    inp=record["rational_inputs"]
    inp["S0_exact"]=exact(old["S0_exact"],budget)
    require(inp["S0_exact"]>0,"Strict positive exact S0")
    require(exact(old["time_radius"],budget)==RADIUS,"Unchanged time radius")
    for key in ("middle_integral","middle_value_fee","time_quadratic_fee",
                "high_frequency_integral","upper_escape","high_tail_and_escape"):
        inp[key]=interval(old[key],budget)
    require(inp["middle_integral"][1]>0 and inp["middle_value_fee"][0]>0,
            "Strict positive lower-factor recovery inputs")
    lower=ratio_down(inp["middle_value_fee"][0],inp["middle_integral"][1],budget)
    record["F_T_lower"]=lower
    require(lower>0,"Downward Q192 factor lower bound remains positive")
    coefficient=ratio_up(inp["time_quadratic_fee"][1],lower,budget)
    record["quadratic_coefficient_upper"]=coefficient
    require(FACTOR_DENOMINATOR==Q(1277,1280)>0,"Fixed exponential inequality denominator")
    denominator=budget.call("exact_product",lambda:inp["S0_exact"]*FACTOR_DENOMINATOR)
    record["local_factor_denominator_exact"]=denominator
    record["status"]="prepared"
    return {"inputs":inp,"F_T_lower":lower,"quadratic_coefficient_upper":coefficient,
            "factor_denominator":denominator}

def localize_cell(source_cell,ch,context,budget,record):
    source=source_cell["channels"][ch]
    record.update(index=source_cell["index"],left=source_cell["left"],
                  right=source_cell["right"],center=source_cell["center"],
                  status="started",original=source,new={},selected={})
    inp=context["inputs"]
    c=exact(source["center_absolute_upper"],budget)
    require(c>=0,"Nonnegative center absolute upper bound")
    value_pair=interval(source["signed_value_interval"],budget,False)
    require(c>=max(abs(value_pair[0]),abs(value_pair[1])),"Saved center bound")
    freq=interval(source["frequency_value_remainder"],budget)
    linear=interval(source["time_linear_fee"],budget)
    quadratic=interval(source["time_quadratic_fee"],budget)
    middle=interval(source["middle_value_fee"],budget)
    tail=interval(source["high_tail_and_escape"],budget)
    old_total=exact(source["uniform_cell_total_upper"],budget)
    require(old_total>=0 and type(source["cell_gate"]) is bool and
            source["cell_gate"]==(old_total<=GATE),"Original gate relation")
    require(quadratic==inp["time_quadratic_fee"] and middle==inp["middle_value_fee"]
            and tail==inp["high_tail_and_escape"],"Original global fees agree with preparation")
    factor=ratio_up(freq[1],context["factor_denominator"],budget)
    record["new"]["F_cell_upper"]=factor
    qfee=product_up(factor,context["quadratic_coefficient_upper"],budget)
    record["new"]["time_quadratic_candidate_upper"]=qfee
    mfee=product_up(factor,inp["middle_integral"][1],budget)
    record["new"]["middle_candidate_upper"]=mfee
    high=product_up(factor,inp["high_frequency_integral"][1],budget)
    record["new"]["high_frequency_candidate_upper"]=high
    record["new"]["upper_escape_unchanged"]=inp["upper_escape"][1]
    zfee=sum_up((high,inp["upper_escape"][1]),budget)
    record["new"]["high_tail_and_escape_candidate_upper"]=zfee
    selected=record["selected"]
    selected["time_quadratic_upper"]=minimum(quadratic[1],qfee,budget)
    selected["middle_upper"]=minimum(middle[1],mfee,budget)
    selected["high_tail_and_escape_upper"]=minimum(tail[1],zfee,budget)
    total=sum_up((c,freq[1],linear[1],selected["time_quadratic_upper"],
                  selected["middle_upper"],selected["high_tail_and_escape_upper"]),budget)
    record.update(status="completed",center_absolute_upper_unchanged=c,
                  frequency_value_remainder_upper_unchanged=freq[1],
                  time_linear_fee_upper_unchanged=linear[1],
                  local_total_upper=total,gate=total<=GATE,
                  original_total_upper=old_total)
    return total

def verify_complete(budget,result):
    observed={}
    for kind,count in EXPECTED.items():
        value=budget.counts.get(kind,{"started":0,"completed":0,"failed":0})
        require(value=={"started":count,"completed":count,"failed":0},
                "Fixed completed R10 count: "+kind)
        observed[kind]=dict(value)
    require(all(v["started"]==v["completed"] and v["failed"]==0
                and v["started"]<=LIMITS[k] for k,v in budget.counts.items())
            and not budget.failures,"All actual operations completed within caps")
    result["structural_counts_verified"]=observed
    require(len(result["rows"])==3 and all(len(r["channels"])==2 for r in result["rows"])
            and sum(len(c["cells"]) for r in result["rows"] for c in r["channels"])==768,
            "Original full panel retained")
    require(all(cell["status"]=="completed" for r in result["rows"]
                for c in r["channels"] for cell in c["cells"]),"All cells completed")

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--input",required=True)
    parser.add_argument("--output",required=True)
    parser.add_argument("--provider",required=True)
    args=parser.parse_args()
    entry_started=monotonic()
    source_path=Path(args.input).resolve(strict=True)
    output=Path(args.output)
    output.mkdir(parents=False,exist_ok=False)
    budget=Budget()
    result={
        "schema":"hepta.hcsn.ctmc-local-time-bound.v1",
        "execution_id":str(uuid4()),"request_id":REQUEST,
        "provider":args.provider,"status":"started","acceptance":False,
        "original_R9_acceptance":False,"original_R9_rejection_preserved":True,
        "input":{"path":str(source_path),"status":"pending"},
        "rows":[],"postflight_failures":[],
        "frozen_parameters":{"q":"1/2","T":"6/5","omega":"4096",
            "internal_lambda":"256","time_cells":128,"time_step":str(STEP),
            "time_radius":str(RADIUS),"gate":str(GATE),"rounding_bits":192},
        "new_transform_jets":0,"new_transcendental_calls":0,
        "new_time_centers":0,"new_ode_solves":0,"new_financial_calls":0,
        "new_gaussian_reference_calls":0,"new_trajectory_simulations":0,
        "runtime_adopted":False,"parameter_fields_written":0,
        "scope":"Only six original coarse ideal-CTMC channels on their original closed time window.",
        "persistence_scope":"RAM operation prefixes plus fsynced stage/16-cell snapshots; "
            "an OS kill can leave newer unsaved in-memory prefixes unknown.",
        "runtime":{"python":sys.version,"implementation":platform.python_implementation(),
            "platform":platform.platform(),"pid":os.getpid(),
            "affinity":sorted(os.sched_getaffinity(0)),
            "address_space_limits":list(resource.getrlimit(resource.RLIMIT_AS)),
            "cpu_limits":list(resource.getrlimit(resource.RLIMIT_CPU)),
            "file_size_limits":list(resource.getrlimit(resource.RLIMIT_FSIZE))},
    }
    def checkpoint():
        result["budget"]=budget.snapshot()
        budget.call("snapshot",lambda:atomic_json(output/"PROGRESS.json",result))
    original=None
    before_binding=None
    result["decision_before_postflight"]="not_reached"
    try:
        checkpoint()
        before_binding=source_binding(budget)
        result["sources"]=before_binding
        original=admit(source_path,budget,result["input"])
        checkpoint()
        for index,source in enumerate(original["rows"]):
            row={"index":index,"status":"started","channels":[]}
            result["rows"].append(row)
            admit_row(source,index,budget,row)
            checkpoint()
            for channel in CHANNELS:
                record={"channel":channel,"status":"started","cells":[],"accepted":False}
                row["channels"].append(record)
                with budget.request("channel_preparation",{"row":index,"channel":channel}):
                    context=prepare_channel(source,channel,budget,record)
                checkpoint()
                worst=None
                for j,source_cell in enumerate(source["cells"]):
                    cell={"index":j,"status":"pending"}
                    record["cells"].append(cell)
                    with budget.request("cell",{"row":index,"channel":channel,"index":j}):
                        total=localize_cell(source_cell,channel,context,budget,cell)
                    if worst is None or total>worst[0]:
                        worst=(total,j)
                    record["completed_cells"]=j+1
                    record["maximum_local_total_upper"]=worst[0]
                    record["worst_cell_index"]=worst[1]
                    if (j+1)%16==0: checkpoint()
                record["accepted"]=all(x["gate"] is True for x in record["cells"])
                record["passing_cells"]=sum(x["gate"] is True for x in record["cells"])
                record["status"]="completed" if record["accepted"] else "localized_bound_rejected"
                checkpoint()
            row["accepted"]=all(x["accepted"] is True for x in row["channels"])
            row["status"]="completed" if row["accepted"] else "localized_bound_rejected"
            checkpoint()
        result["acceptance"]=all(r["accepted"] is True for r in result["rows"])
        result["status"]="completed" if result["acceptance"] else "localized_bound_rejected"
        result["decision_before_postflight"]=result["status"]
    except BaseException as error:
        result.update(status="failed",acceptance=False,error=repr(error))
        result["decision_before_postflight"]="failed"
    finally:
        input_post={"status":"started"}
        result["input_postflight"]=input_post
        try:
            raw=budget.call("input_read",lambda:file_bytes(source_path,INPUT_BYTES))
            input_post.update(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
            require(len(raw)==INPUT_BYTES and input_post["sha256"]==INPUT_SHA,
                    "Complete original input remains unchanged")
            input_post["status"]="completed"
        except BaseException as error:
            input_post.update(status="failed",error=repr(error))
            result["postflight_failures"].append({"kind":"input","error":repr(error)})
        source_post={"status":"started"}
        result["source_postflight"]=source_post
        try:
            after_binding=source_binding(budget)
            source_post["binding"]=after_binding
            require(before_binding is not None and after_binding==before_binding,
                    "All scientific source bytes unchanged")
            source_post["status"]="completed"
        except BaseException as error:
            source_post.update(status="failed",error=repr(error))
            result["postflight_failures"].append({"kind":"source","error":repr(error)})
        if result["postflight_failures"]:
            result.update(status="failed",acceptance=False)
        if result["status"] in ("completed","localized_bound_rejected"):
            try: verify_complete(budget,result)
            except BaseException as error:
                result.update(status="failed",acceptance=False,count_error=repr(error))
        result["science_seconds"]=monotonic()-budget.started
        if result["science_seconds"]>SCIENCE_SECONDS:
            result.update(status="failed",acceptance=False,scientific_deadline_failed=True)
        result["budget"]=budget.snapshot()
        result["started_channel_count"]=sum(len(row["channels"]) for row in result["rows"])
        result["completed_channel_count"]=sum(
            channel["status"] in ("completed","localized_bound_rejected")
            for row in result["rows"] for channel in row["channels"])
        result["completed_cell_count"]=sum(
            cell["status"]=="completed" for row in result["rows"]
            for channel in row["channels"] for cell in channel.get("cells",[]))
        result["process_peak_rss_bytes"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024
        result["elapsed_before_result_write_seconds"]=monotonic()-entry_started
        atomic_json(output/"RESULTS.json",result)
        body=(output/"RESULTS.json").read_bytes()
        receipt={"schema":"hepta.hcsn.ctmc-local-time-execution.v1",
            "request_id":REQUEST,"execution_id":result["execution_id"],
            "status":result["status"],"acceptance":result["acceptance"],
            "input_bytes":INPUT_BYTES,"input_sha256":INPUT_SHA,
            "result_bytes":len(body),"result_sha256":hashlib.sha256(body).hexdigest(),
            "science_seconds":result["science_seconds"],
            "entrypoint_seconds_before_receipt":monotonic()-entry_started,
            "new_core_calls":0,"saved_rational_arithmetic_only":True,
            "complete_result_written":True}
        atomic_json(output/"EXECUTION_RECEIPT.json",receipt)
        print(json.dumps(receipt,sort_keys=True),flush=True)
    return 0 if result["acceptance"] else 2

if __name__=="__main__":
    raise SystemExit(main())
