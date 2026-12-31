"""Frozen financial five-moment, algebra, and actual-field qualification.

This driver shares one 120-second science budget, prepares each field once,
performs four registered solves, and never invokes the older R14 ODE solver.
"""
import time
ENTRY_STARTED=time.monotonic()
from fractions import Fraction as Q
from pathlib import Path
from types import MappingProxyType,ModuleType
import argparse,hashlib,importlib.util,json,os,resource,stat,struct,sys,traceback,uuid
HERE=Path(__file__).resolve().parent
REPO=HERE.parents[3]
R14="tools/hcsn/parameter_taylor_field_20261231_r14"
R15="tools/hcsn/clock_shape_operator_20261231_r15"
SOURCE_NAMES=(R14+"/error_kernels.py",R14+"/jet_core.py",R15+"/clock_shape.py",
 R15+"/financial_v1/five_moment_core.py",R15+"/financial_v1/multi_target_edit.py",
 R15+"/financial_v1/algebra_controls.py",R15+"/financial_v1/qualify.py")
INPUT_PINS={
"COMPACT_FIELD.json":(1003249,"7871f2217a41c5f855de1645ea0c172acc7560f6071bc800e75afc18fb8288eb"),
"VERIFICATION_RESULT.json":(11081,"b1196aa544f094d0b4a9c5fdff5735ab82ef4fddd42523e27e3399664891db52"),
"R11_RESULTS.json":(179016,"3adad43f9fd0fddd808657c9c45320b4ec0b6b6ef095cc9a9d2b4cdf06f8f3fa"),
"DOMAIN_RESULTS.json":(597456,"38028d60ff7bf162b5291ac9eeff89909b67d6df3bcf313ef1b6edaa4c27e30d")}
FILE_LIMIT=3*(1<<20)-8192
TOTAL_LIMIT=30*(1<<20)
MAX_JOURNAL_PARTS=9
MAX_JOURNAL_EVENTS=1500
REQUEST_ID="hcsn-r15-financial-five-moment-20261231-v1"
CHECK_NAMES=("source_and_resource_preflight","four_fixed_input_identities",
 "saved_model_and_DOMAIN_premises","two_integer_fraction_polynomial_controls",
 "three_constant_closed_moment_controls","financial_five_moment_field",
 "saved_R11_m0_V00_compatibility","three_inverses_and_eighteen_actual_fields",
 "exact_registered_operation_counts","stored_fields_final_identities","full_journal_and_output_budget",
 "source_and_input_postflight","scientific_120_seconds")
def need(value,message):
    if not value: raise ValueError(message)
def wire(value):
    if type(value) is Q:return str(value)
    if isinstance(value,(dict,MappingProxyType)):
        return {str(k):wire(v) for k,v in value.items()}
    if isinstance(value,(tuple,list)):return [wire(v) for v in value]
    return value
def strict(raw):
    def pairs(items):
        d={}
        for k,v in items:
            need(k not in d,"Duplicate JSON key");d[k]=v
        return d
    def bad(value):raise ValueError("Nonfinite JSON: "+value)
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=bad)
def identity(path):
    h=hashlib.sha256();count=0
    with path.open("rb") as stream:
        while True:
            chunk=stream.read(65536)
            if not chunk:break
            count+=len(chunk);h.update(chunk)
    return {"bytes":count,"sha256":h.hexdigest()}
def error_record(error):
    return {"type":type(error).__name__,"message":str(error),
            "traceback":traceback.format_exc()}

class Journal:
    def __init__(self,run):
        self.run=run;self.parts=[];self.stream=None
        self.events=0;self.append_attempts=0;self.bytes_written=0
    def summary(self):
        return {"parts":self.parts,"events_completed":self.events,
                "append_attempts":self.append_attempts,"bytes_written":self.bytes_written,
                "stream_open":self.stream is not None}
    def append(self,kind,record):
        self.append_attempts+=1
        need(self.append_attempts<=MAX_JOURNAL_EVENTS,"Journal event limit")
        body=(json.dumps(wire({"index":self.events,"kind":kind,"record":record}),
                         separators=(",",":"),sort_keys=True,allow_nan=False)+"\n").encode()
        need(len(body)<=FILE_LIMIT,"Single journal event size")
        if self.stream is None or self.parts[-1]["bytes"]+len(body)>FILE_LIMIT:
            if self.stream is not None:
                self.stream.flush();os.fsync(self.stream.fileno());self.stream.close()
            need(len(self.parts)<MAX_JOURNAL_PARTS,"Journal part limit")
            name="JOURNAL_%02d.ndjson"%len(self.parts)
            self.parts.append({"name":name,"bytes":0,"events":0,"status":"opening"})
            self.stream=(self.run.output/name).open("xb")
            self.parts[-1]["status"]="open"
        self.run.reserve_extra(len(body))
        returned=self.stream.write(body);need(returned==len(body),"Journal full write")
        self.stream.flush();os.fsync(self.stream.fileno())
        self.events+=1;self.bytes_written+=len(body)
        self.parts[-1]["bytes"]+=len(body);self.parts[-1]["events"]+=1
        if kind=="tail_initial":
            self.run.metrics["source_exponential_records"]+=1
        if kind=="panel_completed":
            r=record["record"];bounds=r["error_bounds"]
            self.run.metrics["panel_records"]+=1
            self.run.metrics["source_exponential_records"]+=1
            self.run.metrics["kernel_records"]+=len(bounds["kernels_by_time"])
            self.run.metrics["nonzero_kernel_records"]+=sum(
                key!="0" for key in bounds["kernels_by_time"])
            self.run.metrics["readout_records"]+=r["readout"] is not None
        self.run.result["journal"]=self.summary()
        self.run.snapshot()
        self.run.save_result()
    def finish(self):
        if self.stream is not None:
            self.stream.flush();os.fsync(self.stream.fileno());self.stream.close();self.stream=None
        for row in self.parts:
            found=identity(self.run.output/row["name"])
            need(found["bytes"]==row["bytes"],"Journal byte readback")
            row.update(found,status="closed_verified")
        self.run.result["journal"]=self.summary()

class Run:
    def __init__(self,args):
        self.args=args;self.started=ENTRY_STARTED;self.output=Path(args.output).resolve()
        self.input_dir=Path(args.inputs).resolve();self.manifest_path=Path(args.manifest).resolve()
        self.budget=None;self.field_budget=None;self.clock_budget=None
        self.core=None;self.field=None;self.clock=None;self.kernels=None
        self.editor=None;self.algebra=None
        self.metrics={"panel_records":0,"kernel_records":0,"nonzero_kernel_records":0,
            "readout_records":0,"source_exponential_records":0,
            "constant_reference_attempts":0,"constant_references_completed":0,
            "R11_compatibility_attempts":0,"final_field_identity_reads":0}
        self.io={"atomic_write_attempts":0,"atomic_writes_completed":0,
                 "bytes_submitted_to_atomic_writes":0,"current_write":None}
        self.result={"schema":"hepta.hcsn.r15.financial-five-moment-qualification.v1",
            "request_id":REQUEST_ID,"execution_id":str(uuid.uuid4()),"provider":args.provider,
            "status":"started","accepted":False,"checks":{},"failures":[],
            "stage":"initialization","constants":[],"metrics":self.metrics,"io":self.io,
            "runtime_adopted":False,"global_fields_qualified":0,
            "new_raw_HX_evaluations":0,"new_stochastic_paths":0,"finite_difference_calls":0,
            "optimizer_calls":0,"gradient_descent_steps":0,"BP_calls":0,
            "repeated_old_kernel_controls":0,"old_R14_ODE_calls":0,
            "scope":"Fixed financial field and exponential reward; no task or network generalization claim",
            "residual_units_semantics":"Q192 units of width times physical polynomial residual; forcing residual added separately",
            "completed_counter_semantics":"Attempt counters plus saved progress prefixes; a failed operation is not relabeled unexecuted"}
        need(not self.output.exists(),"Exclusive scientific output; recover existing identity")
        self.output.mkdir(parents=True)
        self.journal=Journal(self)
        self.save_result()
    def files_now(self):
        rows=[]
        for path in self.output.rglob("*"):
            if path.is_file():
                need(not path.is_symlink(),"No output symlink")
                rows.append((path,path.stat().st_size))
        return rows
    def reserve_extra(self,amount):
        need(type(amount) is int and amount>=0,"Nonnegative output reserve")
        need(sum(size for path,size in self.files_now())+amount<=TOTAL_LIMIT,
             "Fixed scientific artifact total including temporary copy")
    def save(self,name,value):
        body=(json.dumps(wire(value),sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
        need(len(body)<=FILE_LIMIT,"Individual scientific artifact cap: "+name)
        self.reserve_extra(len(body))
        path=self.output/name;pending=self.output/(name+".pending")
        need(not pending.exists(),"Unreconciled pending write")
        self.io["atomic_write_attempts"]+=1
        self.io["bytes_submitted_to_atomic_writes"]+=len(body)
        self.io["current_write"]={"name":name,"bytes":len(body),"status":"attempted"}
        with pending.open("xb") as stream:
            count=stream.write(body);self.io["current_write"]["bytes_returned_by_write"]=count
            need(count==len(body),"Complete artifact write")
            stream.flush();os.fsync(stream.fileno())
        os.replace(pending,path)
        self.io["atomic_writes_completed"]+=1
        self.io["current_write"]["status"]="completed"
    def save_result(self):
        self.save("RESULTS.json",self.result)
    def gate(self,name,value):
        need(name in CHECK_NAMES,"Registered qualification gate")
        self.result["checks"][name]=bool(value);self.save_result()
        need(value,name)
    def phase(self,name):
        self.result["stage"]=name;self.save_result()
    def snapshot(self):
        if self.budget is not None:
            self.result["budget"]={"counts":dict(self.budget.counts),
                "limits":dict(self.core.LIMITS),"seconds_limit":self.budget.seconds,
                "elapsed":time.monotonic()-self.budget.started,"runs":self.budget.runs,
                "rejections":self.budget.rejections}
        if self.field_budget is not None:
            self.result["factory_budget"]={"counts":dict(self.field_budget.counts),
                "limits":dict(self.field.LIMITS),"runs":self.field_budget.runs,
                "rejections":self.field_budget.rejections}
        if self.clock_budget is not None:
            self.result["clock_budget"]={"counts":dict(self.clock_budget.counts),
                "attempts":dict(self.clock_budget.attempts),"limits":dict(self.editor.LIMITS),
                "started_equals_core":self.clock_budget.started==self.budget.started,
                "seconds_limit":self.clock_budget.seconds}
    def checked_identity(self,path):
        info=path.lstat()
        need(stat.S_ISREG(info.st_mode) and info.st_nlink==1,"Ordinary unaliased pinned file")
        return identity(path)
    def input_identities(self):
        return {name:self.checked_identity(self.input_dir/name) for name in INPUT_PINS}
    def source_identities(self):
        return {name:self.checked_identity(REPO/name) for name in SOURCE_NAMES}
    def import_sources(self):
        # Exact source tree namespaces; no undeclared package initializer executes.
        packages=("tools","tools.hcsn","tools.hcsn.parameter_taylor_field_20261231_r14",
                  "tools.hcsn.clock_shape_operator_20261231_r15",
                  "tools.hcsn.clock_shape_operator_20261231_r15.financial_v1")
        for name in packages:
            need(name not in sys.modules,"Unexpected preimported scientific namespace")
            package=ModuleType(name);package.__path__=[str(REPO/Path(*name.split(".")))]
            package.__package__=name;sys.modules[name]=package
            if "." in name:
                parent,child=name.rsplit(".",1);setattr(sys.modules[parent],child,package)
        imported=[]
        for path in SOURCE_NAMES[:-1]:
            name=path[:-3].replace("/",".")
            need(name not in sys.modules,"Unexpected preimported scientific module")
            spec=importlib.util.spec_from_file_location(name,REPO/path)
            need(spec is not None and spec.loader is not None,"Explicit source loader")
            module=importlib.util.module_from_spec(spec);sys.modules[name]=module
            spec.loader.exec_module(module)
            parent,child=name.rsplit(".",1);setattr(sys.modules[parent],child,module)
            need(Path(module.__file__).resolve()==(REPO/path).resolve(),"Imported exact source path")
            imported.append(module)
        self.kernels,self.field,self.clock,self.core,self.editor,self.algebra=imported
        self.result["source_imports"]={m.__name__:str(m.__file__) for m in imported}
    def preflight(self):
        self.phase("preflight")
        raw=self.manifest_path.read_bytes();manifest=strict(raw)
        self.result["manifest_identity"]={"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
        self.result["environment"]={"python":sys.version,"platform":sys.platform,
            "uname":dict(zip(("sysname","nodename","release","version","machine"),os.uname())),
            "affinity":sorted(os.sched_getaffinity(0)),"rlimit_as":resource.getrlimit(resource.RLIMIT_AS),
            "rlimit_fsize":resource.getrlimit(resource.RLIMIT_FSIZE),"float_mant_dig":sys.float_info.mant_dig}
        before=self.source_identities();self.result["source_before"]=before
        self.gate("source_and_resource_preflight",
            manifest["schema"]=="hepta.hcsn.r15.financial-science-sources.v1"
            and set(manifest["sources"])==set(SOURCE_NAMES) and before==manifest["sources"]
            and len(os.sched_getaffinity(0))==1 and sys.flags.isolated==1 and sys.dont_write_bytecode
            and resource.getrlimit(resource.RLIMIT_AS)==(768*(1<<20),768*(1<<20))
            and sys.float_info.mant_dig==53 and struct.calcsize("<2d")==16
            and struct.calcsize("<2f")==8 and bool(self.args.provider.strip()))
        inputs=self.input_identities();self.result["input_before"]=inputs
        expected={n:{"bytes":v[0],"sha256":v[1]} for n,v in INPUT_PINS.items()}
        self.gate("four_fixed_input_identities",inputs==expected==manifest["inputs"])
        self.import_sources()
        self.budget=self.core.Budget(hook=self.journal.append);self.budget.started=self.started
        self.field_budget=self.field.Budget(hook=self.journal.append)
        self.field_budget.started=self.started;self.field_budget.seconds=120
        self.clock_budget=self.editor.Budget(self.budget)
        need(self.budget.seconds==120 and self.clock_budget.seconds==120,"One shared 120-second budget")
        old=strict((self.input_dir/"R11_RESULTS.json").read_bytes())
        domain_source=strict((self.input_dir/"DOMAIN_RESULTS.json").read_bytes())
        d=domain_source["domain"];query=old["financial"]["query"]
        premise=(old["accepted"] is True and old["status"]=="completed"
            and len(old["checks"])==12 and all(v is True for v in old["checks"].values())
            and old["budget"]["counts"]["solves"]==4 and old["budget"]["counts"]["queries"]==13
            and old["budget"]["counts"]["observations"]==4
            and old["inputs"]["field_sha256"]==self.field.FIELD_SHA
            and Q(old["inputs"]["original_c"])==self.core.CENTRE
            and Q(query["c"])==self.core.CENTRE and Q(query["x"])==self.core.RESET
            and domain_source["accepted"] is True and domain_source["status"]=="completed"
            and d["accepted"] is True and d["status"]=="completed"
            and len(d["gates"])==10 and all(v is True for v in d["gates"].values())
            and Q(d["original_c"])==self.core.CENTRE and Q(d["fixed_radius"])==self.field.RADIUS
            and Q(d["uniform_J_lower"])>0)
        self.old_query=query
        self.result["saved_premises"]={"same_observable":premise,
            "R11_execution_id":old["execution_id"],"DOMAIN_execution_id":domain_source["execution_id"],
            "original_c":self.core.CENTRE,"field_sha256":self.field.FIELD_SHA,
            "saved_c_domain":d["drift_domain"],"saved_normalized_target_domain":d["normalized_target_domain"],
            "new_theta_branch_is_independently_checked":True,"old_c_domain_used_to_admit_theta_targets":False}
        self.gate("saved_model_and_DOMAIN_premises",premise)
        self.result["preflight_seconds"]=time.monotonic()-self.started
        self.snapshot();self.save_result()
    def algebra_controls(self):
        self.phase("two_synthetic_polynomial_controls")
        record={}
        def checkpoint():
            self.save("ALGEBRA_CONTROLS.json",record)
            self.result["algebra"]={"status":record.get("status"),"accepted":record.get("accepted"),
                "counts":record.get("counts"),"checks":record.get("checks"),
                "new_ODE_solves":0,"product_slots_separate_from_model":27060}
            self.snapshot();self.save_result()
        self.algebra.qualify(self.core,self.budget,record,checkpoint)
        self.result["algebra"]["artifact"]=identity(self.output/"ALGEBRA_CONTROLS.json")
        self.gate("two_integer_fraction_polynomial_controls",
            record.get("accepted") is True and len(record["checks"])==3
            and all(v is True for v in record["checks"].values())
            and record["counts"]==self.algebra.LIMITS and not any(self.budget.counts.values())
            and not any(self.field_budget.counts.values()) and not any(self.clock_budget.counts.values()))
    def constant_controls(self,prepared):
        self.phase("three_constant_five_moment_controls")
        for index,c in enumerate(self.core.CONSTANTS):
            row={"index":index,"centre":c,"status":"solve_started","references":[]}
            self.result["constants"].append(row);self.save_result()
            solution=self.core.solve(prepared,self.field_budget,c,self.budget)
            name="CONSTANT_FIVE_MOMENTS_%02d.json"%index
            self.save(name,self.core.record_solution(solution))
            row["solution_artifact"]={"name":name,**identity(self.output/name)}
            moments=self.core.moment_intervals(solution,self.budget)
            row["status"]="closed_reference_started";self.snapshot();self.save_result()
            reference=self.clock.five_moments(beta=-c,alpha=Q(1),a=self.core.RESET,
                D=self.core.D,error_kernels=self.kernels,budget=self.clock_budget)
            row["closed_reference"]=reference
            for key in self.core.NAMES:
                self.metrics["constant_reference_attempts"]+=1
                actual=moments[key];closed=reference["moments"][key]
                overlap=(max(actual[0],closed[0]),min(actual[1],closed[1]))
                item={"name":key,"numeric_interval":actual,"closed_interval":closed,
                      "intersection":overlap,"compatible":overlap[0]<=overlap[1],"status":"completed"}
                row["references"].append(item);self.metrics["constant_references_completed"]+=1
                self.snapshot();self.save_result()
            row["passed"]=(solution["field"]=="constant" and solution["centre"]==c
                and solution["prepared_panels"]==solution["completed_panels"]==64
                and all(v>=0 for v in solution["numeric_readout_l1"])
                and all(v==0 for v in solution["field_errors"])
                and len(row["references"])==5 and all(x["compatible"] for x in row["references"]))
            row["status"]="completed";self.snapshot();self.save_result()
            need(row["passed"],"Closed constant-control interval compatibility")
        self.gate("three_constant_closed_moment_controls",
            len(self.result["constants"])==3 and all(r["passed"] for r in self.result["constants"])
            and self.metrics["constant_reference_attempts"]==self.metrics["constant_references_completed"]==15
            and self.clock_budget.counts["five_moment_constructions"]==3
            and self.budget.counts["moment_table_reads"]==3)
    def financial_field(self,prepared):
        self.phase("financial_five_moment_field")
        solution=self.core.solve(prepared,self.field_budget,self.core.CENTRE,self.budget)
        self.save("FINANCIAL_FIVE_MOMENTS.json",self.core.record_solution(solution))
        moments=self.core.moment_intervals(solution,self.budget)
        self.result["financial_field"]={"name":"FINANCIAL_FIVE_MOMENTS.json",
            **identity(self.output/"FINANCIAL_FIVE_MOMENTS.json"),
            "numeric_readout_l1":solution["numeric_readout_l1"],
            "field_errors":solution["field_errors"],"moment_intervals":moments,
            "alpha":solution["alpha"],"eta":solution["eta"],"beta_saved":solution["beta_saved"]}
        self.gate("financial_five_moment_field",
            solution["field"]=="financial" and solution["centre"]==self.core.CENTRE
            and solution["source_FIELD"]==self.field.FIELD_SHA
            and solution["compact_sha256"]==self.field.COMPACT_SHA
            and solution["independent_verification_sha256"]==self.field.VERIFICATION_SHA
            and solution["prepared_panels"]==solution["completed_panels"]==157
            and solution["alpha"]==1 and solution["D"]==self.core.D
            and solution["reset"]==self.core.RESET and solution["saturation"]==16
            and solution["beta_saved"]>0 and tuple(moments)==self.core.NAMES
            and all(v>=0 for v in solution["numeric_readout_l1"])
            and all(v>=0 for v in solution["field_errors"])
            and all(pair[0]<=pair[1] for pair in moments.values())
            and self.budget.runs[-1]["status"]=="constructed")
        self.phase("saved_R11_m0_V00_compatibility")
        record={"scope":"Interval compatibility with fixed saved results; current residual bounds remain independent",
            "same_observable_premise":self.result["saved_premises"]["same_observable"],
            "rows":[],"new_ODE_calls":0}
        self.result["saved_compatibility"]=record;self.save_result()
        for old_key,new_key in (("r","m0"),("w","V00")):
            self.metrics["R11_compatibility_attempts"]+=1
            current=moments[new_key]
            saved=tuple(Q(x) for x in self.old_query["ideal_intervals"][old_key])
            overlap=(max(current[0],saved[0]),min(current[1],saved[1]))
            record["rows"].append({"saved_key":old_key,"current_key":new_key,"current":current,
                                  "saved":saved,"intersection":overlap,"compatible":overlap[0]<=overlap[1]})
            self.save_result()
        self.gate("saved_R11_m0_V00_compatibility",record["same_observable_premise"]
            and self.metrics["R11_compatibility_attempts"]==2 and all(r["compatible"] for r in record["rows"]))
        return solution,moments
    def check_counts(self):
        counts=self.budget.counts
        dynamic={"readout_panels","readout_antiderivative_terms","readout_rounds",
            "readout_error_rounds","readout_error_calls","kernel_calls","kernel_terms","kernel_roundings"}
        p=counts["readout_panels"];n=self.metrics["nonzero_kernel_records"]
        source_exp=self.metrics["source_exponential_records"]
        factory_expected={k:0 for k in self.field.LIMITS}
        factory_expected.update(compact_loads=1,field_prepares=2,prepared_cells=221,field_transform_terms=51051)
        clock=self.clock_budget.counts
        identities={
            "fixed_core_exact_counts":all(counts[k]==v for k,v in self.core.LIMITS.items() if k not in dynamic),
            "within_all_core_limits":all(0<=counts[k]<=v for k,v in self.core.LIMITS.items()),
            "four_constructed_runs":len(self.budget.runs)==4
                and [r["completed_steps"] for r in self.budget.runs]==[64,64,64,157]
                and all(r["status"]=="constructed" for r in self.budget.runs),
            "journal_panel_count":self.metrics["panel_records"]==349,
            "source_exponential_count":source_exp==353==counts["exp_calls"],
            "five_squares_per_source_exponential":counts["exp_squares"]==5*source_exp
                and counts["exp_square_roundings"]==10*source_exp,
            "readout_count":p==self.metrics["readout_records"],
            "readout_antiderivative_count":counts["readout_antiderivative_terms"]==330*p,
            "readout_round_count":counts["readout_rounds"]==5*p and counts["readout_error_rounds"]==2*p,
            "readout_error_count":counts["readout_error_calls"]==p,
            "kernel_count":counts["kernel_calls"]==source_exp+self.metrics["kernel_records"],
            "kernel_term_count":counts["kernel_terms"]==50*(source_exp+n),
            "kernel_round_count":counts["kernel_roundings"]==508*(source_exp+n)+5*349+2*p,
            "only_four_table_reads":counts["moment_table_reads"]==4,
            "factories_only_no_old_ODE":self.field_budget.counts==factory_expected
                and not self.field_budget.runs and not self.field_budget.rejections,
            "constant_references":self.metrics["constant_reference_attempts"]==self.metrics["constant_references_completed"]==15,
            "saved_observations":self.metrics["R11_compatibility_attempts"]==2,
            "clock_exact_counts":all(clock[k]==v for k,v in self.editor.EXPECTED.items())
                and clock==self.clock_budget.attempts and clock["kernel_roundings"]==1524,
            "shared_scientific_clock":self.budget.started==self.field_budget.started
                ==self.clock_budget.started==self.started
                and self.budget.seconds==self.field_budget.seconds==self.clock_budget.seconds==120}
        products=sum(counts[k] for k in ("recurrence_h_products","recurrence_square_products",
                                        "residual_h_products","residual_square_products"))
        identities["registered_core_product_slots"]=products==3708474
        algebra=self.result["algebra"]["counts"]
        extra=sum(algebra[k] for k in ("residual_h_products","residual_square_products",
            "residual_source_products","reference_h_products","reference_square_products","reference_source_products"))
        identities["separate_algebra_product_slots"]=extra==27060
        self.result["count_identities"]=identities
        self.result["core_product_slots"]=products;self.result["extra_algebra_product_slots"]=extra
        self.result["additional_source_products"]=counts["recurrence_source_products"]+counts["residual_source_products"]
        self.snapshot()
        self.gate("exact_registered_operation_counts",all(identities.values()) and not self.budget.rejections)
    def execute(self):
        self.preflight()
        self.algebra_controls()
        self.phase("prepare_fixed_fields")
        constant=self.field.constant_field(self.field_budget)
        financial=self.field.compact_field((self.input_dir/"COMPACT_FIELD.json").read_bytes(),
            (self.input_dir/"VERIFICATION_RESULT.json").read_bytes(),self.field_budget)
        self.constant_controls(constant)
        solution,moments=self.financial_field(financial)
        self.phase("fixed_three_shapes_nine_targets_two_formats")
        editing={};self.result["editing"]=editing;self.save_result()
        def checkpoint():
            self.snapshot();self.save_result()
        self.editor.compile_targets(solution,moments,self.clock_budget,self.output/"parameters",editing,checkpoint)
        self.gate("three_inverses_and_eighteen_actual_fields",
            editing.get("accepted") is True and editing.get("actual_fields_qualified")==18
            and editing.get("runtime_adopted") is False and len(editing["checks"])==6
            and all(v is True for v in editing["checks"].values()))
        self.check_counts()
        self.result["status"]="computed";self.save_result()
    def finish(self):
        self.result["stage"]="postflight"
        try:
            self.snapshot()
            if self.budget is not None and self.budget.progress:
                self.save("LAST_SCIENTIFIC_PREFIX.json",self.budget.progress)
            if self.field_budget is not None and self.field_budget.progress:
                self.save("LAST_FACTORY_PREFIX.json",self.field_budget.progress)
            self.journal.finish()
        except BaseException as error:
            self.result["failures"].append({"phase":"journal_or_prefix_postflight",**error_record(error)})
        try:
            after=self.source_identities();inputs=self.input_identities()
            self.result["source_after"]=after;self.result["input_after"]=inputs
            manifest_after=identity(self.manifest_path);self.result["manifest_after"]=manifest_after
            self.result["checks"]["source_and_input_postflight"]=(
                manifest_after==self.result.get("manifest_identity") and
                after==self.result.get("source_before") and inputs==self.result.get("input_before"))
        except BaseException as error:
            self.result["checks"]["source_and_input_postflight"]=False
            self.result["failures"].append({"phase":"source_input_postflight",**error_record(error)})
        try:
            final_fields=[];self.result["stored_field_postflight"]=final_fields
            editing=self.result.get("editing",{})
            for case in editing.get("cases",[]):
                for fmt in case.get("formats",[]):
                    for row in fmt.get("fields",[]):
                        if "write" not in row:continue
                        expected=row["write"]
                        self.metrics["final_field_identity_reads"]+=1
                        found=identity(self.output/"parameters"/expected["name"])
                        final_fields.append({"name":expected["name"],"expected":expected,
                            "actual":found,"matched":found=={"bytes":expected["bytes"],"sha256":expected["sha256"]}})
            self.result["checks"]["stored_fields_final_identities"]=(len(final_fields)==18
                and self.metrics["final_field_identity_reads"]==18
                and sum(x["actual"]["bytes"] for x in final_fields)==216
                and all(x["matched"] for x in final_fields))
        except BaseException as error:
            self.result["checks"]["stored_fields_final_identities"]=False
            self.result["failures"].append({"phase":"actual_field_postflight",**error_record(error)})
        try:
            files=self.files_now()
            stable=[{"name":str(p.relative_to(self.output)),**identity(p)}
                    for p,size in files if p.name not in ("RESULTS.json","ARTIFACT_INDEX.json")]
            self.save("ARTIFACT_INDEX.json",{"scope":"All stable scientific files; RESULTS and this index bound by wrapper",
                                           "files":stable})
            files=self.files_now()
            total=sum(size for p,size in files)
            bounded=(len(self.journal.parts)<=MAX_JOURNAL_PARTS
                and self.journal.events<=MAX_JOURNAL_EVENTS
                and all(size<=FILE_LIMIT and not p.name.endswith(".pending") for p,size in files)
                and total<=TOTAL_LIMIT and self.journal.stream is None
                and all(row.get("status")=="closed_verified" for row in self.journal.parts))
            self.result["output_budget"]={"file_limit":FILE_LIMIT,"total_limit":TOTAL_LIMIT,
                "file_count":len(files),"bytes_before_final_result":total,
                "journal_part_limit":MAX_JOURNAL_PARTS,"journal_event_limit":MAX_JOURNAL_EVENTS}
            self.result["checks"]["full_journal_and_output_budget"]=bounded
        except BaseException as error:
            self.result["checks"]["full_journal_and_output_budget"]=False
            self.result["failures"].append({"phase":"artifact_postflight",**error_record(error)})
        elapsed=None if self.budget is None else time.monotonic()-self.budget.started
        self.result["scientific_seconds_through_final_checks"]=elapsed
        self.result["checks"]["scientific_120_seconds"]=(elapsed is not None and elapsed<=120)
        complete=(set(self.result["checks"])==set(CHECK_NAMES)
                  and all(v is True for v in self.result["checks"].values()))
        accepted=self.result["status"]=="computed" and complete and not self.result["failures"]
        self.result["accepted"]=accepted
        self.result["status"]="completed" if accepted else "failed"
        self.result["stage"]="terminal"
        editing=self.result.get("editing")
        if editing is not None:
            editing["edit_stage_original_acceptance"]=editing.get("accepted") is True
            editing["global_qualification_accepted"]=accepted
            editing["edit_stage_fields_qualified"]=editing.get("actual_fields_qualified",0)
            editing["actual_fields_qualified"]=18 if accepted else 0
            for case in editing.get("cases",[]):
                for fmt in case.get("formats",[]):
                    for row in fmt.get("fields",[]):
                        row["edit_stage_original_field_qualification"]=row.get("qualified_for_this_panel") is True
                        row["global_qualified"]=accepted and row.get("individual_pass") is True
                        row["qualified_for_this_panel"]=row["global_qualified"]
            # These are qualified artifacts, never fields installed in a runtime.
            self.result["global_fields_qualified"]=18 if accepted else 0
        self.result["new_five_moment_solves"]=0 if self.budget is None else self.budget.counts["solves"]
        self.result["scientific_acceptance_requires_outer_terminal_and_lifecycle_receipts"]=True
        self.result["worker_observed_seconds_before_final_write"]=time.monotonic()-self.started
        self.result["worker_rusage"]={"user_seconds":resource.getrusage(resource.RUSAGE_SELF).ru_utime,
            "system_seconds":resource.getrusage(resource.RUSAGE_SELF).ru_stime,
            "max_rss_platform_units":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
        self.result["io_snapshot_scope"]="Atomic IO counters describe prior writes; the enclosing final write is checked by wrapper readback"
        self.save_result()
        return accepted

def main():
    sys.set_int_max_str_digits(200000)
    parser=argparse.ArgumentParser()
    parser.add_argument("--inputs",required=True);parser.add_argument("--output",required=True)
    parser.add_argument("--manifest",required=True);parser.add_argument("--provider",required=True)
    args=parser.parse_args()
    run=None
    try:
        run=Run(args)
        try:run.execute()
        except BaseException as error:
            run.result["status"]="failed"
            run.result["failures"].append({"phase":run.result.get("stage"),**error_record(error)})
            try:run.snapshot();run.save_result()
            except BaseException as save_error:
                run.result["failures"].append({"phase":"failure_checkpoint",**error_record(save_error)})
        accepted=run.finish()
        print(json.dumps({"execution_id":run.result["execution_id"],"accepted":accepted,
                          "result":str(run.output/"RESULTS.json")},sort_keys=True),flush=True)
        return 0 if accepted else 2
    except BaseException as error:
        print(json.dumps({"accepted":False,"type":type(error).__name__,"message":str(error),
                          "scope":"Outer wrapper must preserve all existing scientific prefixes"}),flush=True)
        return 3
if __name__=="__main__":raise SystemExit(main())
