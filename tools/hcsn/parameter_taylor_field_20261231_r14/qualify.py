"""Fixed R14 four-solve, coefficient, and thirty-byte-field qualification.

All scientific runs and targets are registered before execution. Constant
controls inspect coefficients directly: they never call CORE.query.
"""
from fractions import Fraction as Q
from pathlib import Path
from types import MappingProxyType
import argparse,hashlib,importlib,json,math,os,platform,resource,struct,sys,time,traceback,uuid
HERE=Path(__file__).resolve().parent
REPO=HERE.parents[2]
SOURCE_NAMES=("error_kernels.py","jet_core.py","multi_target_edit.py",
              "algebra_controls.py","qualify.py")
INPUT_PINS={
"COMPACT_FIELD.json":(1003249,"7871f2217a41c5f855de1645ea0c172acc7560f6071bc800e75afc18fb8288eb"),
"VERIFICATION_RESULT.json":(11081,"b1196aa544f094d0b4a9c5fdff5735ab82ef4fddd42523e27e3399664891db52"),
"R11_RESULTS.json":(179016,"3adad43f9fd0fddd808657c9c45320b4ec0b6b6ef095cc9a9d2b4cdf06f8f3fa"),
"DOMAIN_RESULTS.json":(597456,"38028d60ff7bf162b5291ac9eeff89909b67d6df3bcf313ef1b6edaa4c27e30d")}
FILE_LIMIT=3*(1<<20)-8192
TOTAL_LIMIT=30*(1<<20)
MAX_JOURNAL_PARTS=9
MAX_JOURNAL_EVENTS=1500
REQUEST_ID="hcsn-r14-parameter-field-20261231-v1"
CHECK_NAMES=(
"source_and_resource_preflight","four_fixed_input_identities",
"two_integer_fraction_polynomial_controls","eight_initial_rejections_without_science",
"three_constant_closed_coefficient_controls","duplicate_solve_rejection_without_science",
"financial_full_residual_coefficient_field","saved_R11_coefficient_compatibility",
"five_fixed_inverses_and_thirty_actual_fields","exact_registered_operation_counts",
"full_journal_and_output_budget","source_and_input_postflight",
"scientific_300_seconds")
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
        if kind=="panel_completed":
            r=record["record"];bounds=r["error_bounds"]
            self.run.metrics["panel_records"]+=1
            self.run.metrics["kernel_records"]+=len(bounds["kernels_by_time"])
            self.run.metrics["nonzero_kernel_records"]+=sum(
                key!="0" for key in bounds["kernels_by_time"])
            self.run.metrics["readout_records"]+=r["readout"] is not None
        self.run.result["journal"]=self.summary()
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
        self.args=args;self.started=time.monotonic();self.output=Path(args.output).resolve()
        self.input_dir=Path(args.inputs).resolve();self.manifest_path=Path(args.manifest).resolve()
        self.budget=None;self.core=None;self.editor=None;self.algebra=None
        self.metrics={"panel_records":0,"kernel_records":0,"nonzero_kernel_records":0,
                      "readout_records":0,"constant_reference_attempts":0,
                      "constant_references_completed":0,"negative_attempts":0,
                      "negative_rejections":0,"R11_compatibility_attempts":0}
        self.io={"atomic_write_attempts":0,"atomic_writes_completed":0,
                 "bytes_submitted_to_atomic_writes":0,"current_write":None}
        self.result={"schema":"hepta.hcsn.r14.fixed-qualification.v1","request_id":REQUEST_ID,
            "execution_id":str(uuid.uuid4()),"provider":args.provider,"status":"started",
            "accepted":False,"checks":{},"failures":[],"stage":"initialization",
            "constants":[],"invalid_inputs":[],"metrics":self.metrics,"io":self.io,
            "runtime_adopted":False,"global_fields_qualified":0,
            "new_raw_HX_evaluations":0,"new_stochastic_paths":0,"finite_difference_calls":0,
            "optimizer_calls":0,"repeated_old_kernel_controls":0,
            "residual_units_semantics":"Q192 units of width times each physical residual coefficient; physical_l1 multiplies by 2**W",
            "completed_counter_semantics":"A time gate can reject a completed tick after its arithmetic. Saved row prefixes also report such computed work."}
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
            self.result["budget"]={"counts":dict(self.budget.counts),"limits":dict(self.core.LIMITS),
                "seconds_limit":self.budget.seconds,"elapsed":time.monotonic()-self.budget.started,
                "runs":self.budget.runs,"rejections":self.budget.rejections}
    def input_identities(self):
        return {name:identity(self.input_dir/name) for name in INPUT_PINS}
    def source_identities(self):
        return {name:identity(HERE/name) for name in SOURCE_NAMES}
    def preflight(self):
        self.phase("preflight")
        manifest_raw=self.manifest_path.read_bytes();manifest=strict(manifest_raw)
        self.result["manifest_identity"]={"bytes":len(manifest_raw),
            "sha256":hashlib.sha256(manifest_raw).hexdigest()}
        self.result["environment"]={"python":sys.version,"platform":platform.platform(),
            "affinity":sorted(os.sched_getaffinity(0)),
            "rlimit_as":resource.getrlimit(resource.RLIMIT_AS),
            "rlimit_fsize":resource.getrlimit(resource.RLIMIT_FSIZE),
            "float_mant_dig":sys.float_info.mant_dig}
        before=self.source_identities();self.result["source_before"]=before
        self.gate("source_and_resource_preflight",
            manifest["schema"]=="hepta.hcsn.r14.science-sources.v1"
            and set(manifest["sources"])==set(SOURCE_NAMES)
            and before==manifest["sources"]
            and len(os.sched_getaffinity(0))==1
            and resource.getrlimit(resource.RLIMIT_AS)==(768*(1<<20),768*(1<<20))
            and sys.float_info.mant_dig==53 and struct.calcsize("<2d")==16
            and struct.calcsize("<2f")==8 and bool(self.args.provider.strip()))
        inputs=self.input_identities();self.result["input_before"]=inputs
        expected={name:{"bytes":spec[0],"sha256":spec[1]} for name,spec in INPUT_PINS.items()}
        self.gate("four_fixed_input_identities",inputs==expected==manifest["inputs"])
        if str(REPO) not in sys.path:sys.path.insert(0,str(REPO))
        prefix="tools.hcsn.parameter_taylor_field_20261231_r14."
        self.core=importlib.import_module(prefix+"jet_core")
        self.editor=importlib.import_module(prefix+"multi_target_edit")
        self.algebra=importlib.import_module(prefix+"algebra_controls")
        self.result["preflight_seconds"]=time.monotonic()-self.started
        self.budget=self.core.Budget(hook=self.journal.append)
        self.save_result()

    def reject(self,name,call):
        self.metrics["negative_attempts"]+=1
        before=dict(self.budget.counts)
        row={"name":name,"status":"started","counts_before":before}
        self.result["invalid_inputs"].append(row);self.save_result()
        rejected=False
        try:call()
        except ValueError as error:
            rejected=True;row["error"]={"type":type(error).__name__,"message":str(error)}
        row.update(status="rejected" if rejected else "unexpected_return",
                   counts_after=dict(self.budget.counts),science_counts_unchanged=self.budget.counts==before)
        if rejected:self.metrics["negative_rejections"]+=1
        self.save_result()
        need(rejected and self.budget.counts==before,"Domain rejection without scientific operations")
    def initial_controls(self):
        self.phase("initial_input_controls")
        for name,value in (("bool",True),("binary64",.5),("complex",1+2j),
                           ("nonfinite_string","NaN"),("none",None),("list",[1,2])):
            self.reject(name,lambda value=value:self.core.exact(value))
        self.reject("unowned_field",lambda:self.core.solve(
            MappingProxyType({}),self.core.CENTRE,self.budget))
        self.reject("unowned_solution",lambda:self.core.query(
            MappingProxyType({"budget":self.budget}),self.core.CENTRE))
        self.gate("eight_initial_rejections_without_science",
            self.metrics["negative_attempts"]==self.metrics["negative_rejections"]==8
            and not any(self.budget.counts.values()))
        self.phase("two_synthetic_polynomial_controls")
        record={}
        def checkpoint():
            self.save("ALGEBRA_CONTROLS.json",record)
            self.result["algebra"]={"status":record.get("status"),"accepted":record.get("accepted"),
                "counts":record.get("counts"),"checks":record.get("checks"),
                "new_ODE_solves":0,"product_slots_separate_from_model":162360}
            self.save_result()
        self.algebra.qualify(self.core,self.budget,record,checkpoint)
        self.result["algebra"]["artifact"]=identity(self.output/"ALGEBRA_CONTROLS.json")
        self.gate("two_integer_fraction_polynomial_controls",
            record.get("accepted") is True and len(record["checks"])==3
            and all(v is True for v in record["checks"].values())
            and record["counts"]==self.algebra.LIMITS and not any(self.budget.counts.values()))
    def constant_controls(self,field):
        self.phase("three_constant_coefficient_fields")
        for index,c in enumerate(self.core.CONSTANTS):
            row={"index":index,"centre":c,"status":"started","references":[]}
            self.result["constants"].append(row);self.save_result()
            solution=self.core.solve(field,c,self.budget)
            name="CONSTANT_FIELD_%02d.json"%index
            self.save(name,self.core.record(solution))
            row["field_artifact"]={"name":name,**identity(self.output/name)}
            row["numeric_l1"]=solution["numeric_l1"]
            for kind,nominal,error in (("m",solution["m_nominal"],solution["numeric_l1"][0]),
                                        ("v",solution["v_nominal"],solution["numeric_l1"][1])):
                for k in range(7):
                    self.metrics["constant_reference_attempts"]+=1
                    control={"kind":kind,"k":k,"status":"started"}
                    row["references"].append(control)
                    if kind=="m":
                        reference=self.core.RESET*self.core.RADIUS**k/(-c)**(k+1)
                    else:
                        reference=(k+1)*(k+2)*self.core.D*self.core.RESET*self.core.RADIUS**k/(-c)**(k+3)
                    lower,upper=nominal[k]-error,nominal[k]+error
                    control.update(reference=reference,nominal=nominal[k],numeric_interval=(lower,upper),
                                   contained=lower<=reference<=upper,status="completed")
                    self.metrics["constant_references_completed"]+=1
                    self.save_result()
            row["passed"]=(solution["field"]=="constant" and solution["centre"]==c
                and solution["prepared_panels"]==solution["completed_panels"]==64
                and all(error>=0 for error in solution["numeric_l1"])
                and all(value==0 for vector in solution["field_coeff_error"] for value in vector)
                and len(row["references"])==14
                and all(x["contained"] is True for x in row["references"]))
            row["status"]="completed";self.snapshot();self.save_result()
        self.gate("three_constant_closed_coefficient_controls",
            len(self.result["constants"])==3
            and all(row["passed"] for row in self.result["constants"])
            and self.metrics["constant_reference_attempts"]==self.metrics["constant_references_completed"]==42
            and self.budget.counts["moment_query_calls"]==0)
        self.reject("duplicate_admitted_solve",lambda:self.core.solve(
            field,self.core.CONSTANTS[0],self.budget))
        self.gate("duplicate_solve_rejection_without_science",
            self.metrics["negative_attempts"]==self.metrics["negative_rejections"]==9
            and len(self.budget.runs)==3 and self.budget.counts["solves"]==3)

    def financial_field(self,prepared):
        self.phase("financial_coefficient_field")
        solution=self.core.solve(prepared,self.core.CENTRE,self.budget)
        self.save("PARAMETER_FIELD.json",self.core.record(solution))
        self.result["financial_field"]={"name":"PARAMETER_FIELD.json",
            **identity(self.output/"PARAMETER_FIELD.json"),"numeric_l1":solution["numeric_l1"],
            "field_coeff_error":solution["field_coeff_error"],
            "m_nominal":solution["m_nominal"],"v_nominal":solution["v_nominal"]}
        self.gate("financial_full_residual_coefficient_field",
            solution["field"]=="financial" and solution["centre"]==self.core.CENTRE
            and solution["source_FIELD"]==self.core.FIELD_SHA
            and solution["compact_sha256"]==self.core.COMPACT_SHA
            and solution["prepared_panels"]==solution["completed_panels"]==157
            and len(solution["m_nominal"])==len(solution["v_nominal"])==7
            and all(value>=0 for value in solution["numeric_l1"])
            and all(value>=0 for vector in solution["field_coeff_error"] for value in vector)
            and self.budget.runs[-1]["status"]=="constructed")
        self.phase("saved_R11_compatibility")
        old=strict((self.input_dir/"R11_RESULTS.json").read_bytes())
        query=old["financial"]["query"]
        premise=(old["accepted"] is True and old["status"]=="completed"
            and len(old["checks"])==12 and all(value is True for value in old["checks"].values())
            and old["budget"]["counts"]["solves"]==4 and old["budget"]["counts"]["queries"]==13
            and old["budget"]["counts"]["observations"]==4
            and old["inputs"]["field_sha256"]==self.core.FIELD_SHA
            and Q(old["inputs"]["original_c"])==self.core.CENTRE
            and Q(query["c"])==self.core.CENTRE and Q(query["x"])==self.core.RESET)
        record={"saved_execution_id":old["execution_id"],"saved_identity":INPUT_PINS["R11_RESULTS.json"],
                "same_observable_premise":premise,"rows":[],
                "scope":"Interval compatibility, not a replacement for current residual bounds",
                "new_ODE_calls":0}
        self.result["saved_compatibility"]=record;self.save_result()
        for key,kind,index in (("r",0,0),("z",0,1),("w",1,0),("t",1,1)):
            self.metrics["R11_compatibility_attempts"]+=1
            nominal=(solution["m_nominal"],solution["v_nominal"])[kind][index]
            radius=solution["numeric_l1"][kind]+solution["field_coeff_error"][kind][index]
            scale=1 if index==0 else self.core.RADIUS
            current=((nominal-radius)/scale,(nominal+radius)/scale)
            previous=tuple(Q(x) for x in query["ideal_intervals"][key])
            overlap=(max(current[0],previous[0]),min(current[1],previous[1]))
            record["rows"].append({"key":key,"current":current,"saved":previous,
                                   "intersection":overlap,"compatible":overlap[0]<=overlap[1]})
            self.save_result()
        self.gate("saved_R11_coefficient_compatibility",
            premise and self.metrics["R11_compatibility_attempts"]==4
            and all(row["compatible"] for row in record["rows"]))
        return solution
    def check_counts(self):
        counts=self.budget.counts
        dynamic={"readout_panels","readout_antiderivative_terms","readout_rounds","readout_error_rounds",
            "kernel_calls","kernel_terms","kernel_roundings","readout_error_calls",
            "moment_query_calls","horner_steps","field_error_terms","query_roundings"}
        fixed=all(counts[key]==limit for key,limit in self.core.LIMITS.items() if key not in dynamic)
        p=counts["readout_panels"];n=self.metrics["nonzero_kernel_records"]
        editor=self.result["editing"]["counts"];queries=editor["root_queries"]+editor["actual_c_query_attempts"]
        identities={
            "fixed_exact_counts":fixed,
            "within_all_limits":all(0<=counts[k]<=v for k,v in self.core.LIMITS.items()),
            "four_constructed_runs":len(self.budget.runs)==4
                and [r["completed_steps"] for r in self.budget.runs]==[64,64,64,157]
                and all(r["status"]=="constructed" for r in self.budget.runs),
            "journal_panel_count":self.metrics["panel_records"]==349,
            "readout_count":p==self.metrics["readout_records"],
            "readout_horner_count":counts["readout_antiderivative_terms"]==924*p,
            "readout_round_count":counts["readout_rounds"]==14*p and counts["readout_error_rounds"]==2*p,
            "readout_error_count":counts["readout_error_calls"]==p,
            "kernel_count":counts["kernel_calls"]==self.metrics["kernel_records"],
            "kernel_term_count":counts["kernel_terms"]==50*n,
            "kernel_round_count":counts["kernel_roundings"]==508*n+5*349+2*p,
            "only_registered_queries":counts["moment_query_calls"]==queries==editor["root_queries"]+10,
            "query_horner_count":counts["horner_steps"]==14*queries,
            "query_field_count":counts["field_error_terms"]==14*queries,
            "query_round_count":counts["query_roundings"]==76*queries,
            "negative_calls":self.metrics["negative_attempts"]==self.metrics["negative_rejections"]==9,
            "constant_references":self.metrics["constant_reference_attempts"]==self.metrics["constant_references_completed"]==42,
            "saved_observations":self.metrics["R11_compatibility_attempts"]==4}
        products=sum(counts[k] for k in (
            "recurrence_h_products","recurrence_square_products","recurrence_shift_products",
            "residual_h_products","residual_square_products","residual_shift_products"))
        identities["registered_core_product_slots"]=products==21716874
        self.result["count_identities"]=identities
        self.result["core_product_slots"]=products
        self.result["extra_algebra_product_slots"]=162360
        self.snapshot()
        self.gate("exact_registered_operation_counts",all(identities.values())
                  and not self.budget.rejections)

    def execute(self):
        self.preflight()
        self.initial_controls()
        self.phase("prepare_fixed_fields")
        constant=self.core.constant_field(self.budget)
        financial=self.core.compact_field((self.input_dir/"COMPACT_FIELD.json").read_bytes(),
            (self.input_dir/"VERIFICATION_RESULT.json").read_bytes(),self.budget)
        self.constant_controls(constant)
        solution=self.financial_field(financial)
        self.phase("fixed_fifteen_targets_and_two_formats")
        editing={};self.result["editing"]=editing;self.save_result()
        self.editor.compile_targets(solution,(self.input_dir/"DOMAIN_RESULTS.json").read_bytes(),
                                    self.output/"parameters",editing,self.save_result)
        self.gate("five_fixed_inverses_and_thirty_actual_fields",
            editing.get("accepted") is True and editing.get("actual_fields_qualified")==30
            and editing.get("runtime_adopted") is False and len(editing["checks"])==7
            and all(value is True for value in editing["checks"].values()))
        self.check_counts()
        self.result["status"]="computed"
        self.save_result()
    def finish(self):
        self.result["stage"]="postflight"
        try:
            self.snapshot()
            if self.budget is not None and self.budget.progress:
                self.save("LAST_SCIENTIFIC_PREFIX.json",self.budget.progress)
            self.journal.finish()
        except BaseException as error:
            self.result["failures"].append({"phase":"journal_or_prefix_postflight",**error_record(error)})
        try:
            after=self.source_identities();inputs=self.input_identities()
            self.result["source_after"]=after;self.result["input_after"]=inputs
            self.result["checks"]["source_and_input_postflight"]=(
                after==self.result.get("source_before") and inputs==self.result.get("input_before"))
        except BaseException as error:
            self.result["checks"]["source_and_input_postflight"]=False
            self.result["failures"].append({"phase":"source_input_postflight",**error_record(error)})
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
        self.result["checks"]["scientific_300_seconds"]=(elapsed is not None and elapsed<=300)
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
            editing["actual_fields_qualified"]=30 if accepted else 0
            for case in editing.get("cases",[]):
                for fmt in case.get("formats",[]):
                    for row in fmt.get("fields",[]):
                        row["edit_stage_original_field_qualification"]=row.get("qualified_for_this_panel") is True
                        row["global_qualified"]=accepted and row.get("individual_pass") is True
                        row["qualified_for_this_panel"]=row["global_qualified"]
            # These are qualified artifacts, never fields installed in a runtime.
            self.result["global_fields_qualified"]=30 if accepted else 0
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
