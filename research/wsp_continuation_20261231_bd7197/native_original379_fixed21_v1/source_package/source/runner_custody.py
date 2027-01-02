"""Observe the unchanged SDK runner. This module never invokes a runner."""
import json
from qualification_common import need, wire, sha, COMPILER
SERVICE_SHA="14f626182dc44715b00cb706a48e9ece25ab54d93c146916ebbaf6988928c621"
ORDER=(("reference","baseline"),("reference","candidate"),("native","baseline"),("native","candidate"))
from fixed21_cases import FUNCTIONS

class RunnerCustody:
    def __init__(self,b,planned,records,workload_descriptor):
        self.records=records;self.workload_descriptor=workload_descriptor
        self.b=b;self.planned=json.loads(wire(planned));self.planned_wire=wire(self.planned)
        need(type(self.planned) is list and len(self.planned)==21,"ORIGINAL_21_PLANNED_CASES")
        self.projector=None;self.prepared_wire=None;self.prepared_descriptor=None
        self.reference_raw={};self.native_raw={};self.return_descriptors={};self.entry_descriptors=[]
        self.baseline_semantics=None;self.candidate_semantics=None
        for name in ("runner_entry_attempts","reference_runner_entry_attempts","native_runner_entry_attempts",
                     "runner_entries_rejected","runner_return_events","reference_runner_return_events",
                     "native_runner_return_events","reference_snapshot_attempts","reference_snapshots_fsynced",
                     "native_snapshot_attempts","native_snapshots_fsynced","projection_attempts","projection_returned",
                     "declared_expected_checks","prepared_baseline_cases_fsynced",
                     "candidate_reference_semantic_pairs_checked","native_prepared_entry_checks"):
            need(name not in b.target_counts,"FRESH_CUSTODY_COUNTER");b.target_counts[name]=0

    def bind_official_projection(self,fn):
        path=str(COMPILER/"hepta/hia_agent_service.py");d=self.b.frozen.get(path)
        need(d is not None and d["bytes"]==243296 and d["sha256"]==SERVICE_SHA,
             "EXACT_OFFICIAL_PREPARED_CASE_SERVICE")
        need(self.projector is None and getattr(fn,"__module__",None)=="hepta.hia_agent_service" and
             getattr(fn,"__name__",None)=="_value_observation" and
             getattr(getattr(fn,"__code__",None),"co_filename",None)==path,
             "ORIGINAL_VALUE_OBSERVATION_FUNCTION")
        self.projector=fn

    def project(self,row):
        c=self.b.target_counts;c["projection_attempts"]+=1
        need(c["projection_attempts"]<=42 and self.projector is not None,"ONLY_42_OBSERVED_VM_PROJECTIONS")
        value=self.projector(row);c["projection_returned"]+=1
        return json.loads(wire(value))

    def enter(self,frame):
        b=self.b;c=b.target_counts;c["runner_entry_attempts"]+=1;n=c["runner_entry_attempts"]
        mode=frame.f_locals.get("_mode","native");label=mode if type(mode) is str else "<non-string>"
        if mode=="reference":c["reference_runner_entry_attempts"]+=1
        elif mode=="native":c["native_runner_entry_attempts"]+=1
        active={"kind":label,"entry_ordinal":n,"entry_accepted":False,"return_event_observed":False,
                "role":ORDER[n-1][1] if 1<=n<=4 else "unplanned"}
        b.active_frames[id(frame)]=active
        # Durable before cases/projection validation, including rejected entries.
        b.record({"event":"RUNNER_ENTRY_ATTEMPT","ordinal":n,"mode":label,"role":active["role"],
                  "validation_completed":False,"physical_calls_not_inferred_from_entry":True})
        try:
            need(1<=n<=4 and type(mode) is str and mode==ORDER[n-1][0],"EXACT_FOUR_RUNNER_ORDER")
            need(len(b.active_frames)==1,"NO_NESTED_TARGET_RUNNER_OR_COMPILE")
            cases=frame.f_locals.get("cases");warmup=frame.f_locals.get("warmup")
            repetitions=frame.f_locals.get("repetitions")
            cases_wire=wire(cases)
            need(len(cases_wire)<=8*1024**2,"ENTRY_CASES_SERIALIZATION_CAP")
            entry=b.write_json("RUNNER_%02d_ENTRY.private.json"%n,
                {"mode":mode,"role":active["role"],"warmup":warmup,"repetitions":repetitions,
                 "cases_exact_JSON_sha256":sha(cases_wire),"cases_exact_JSON_bytes":len(cases_wire),
                 "case_source":self.workload_descriptor if mode=="reference" else self.prepared_descriptor,
                 "case_JSON_pointer":"/cases","observed_arguments_compared_in_full":True,
                 "lossless_reference_to_already_fsynced_full_cases":True})
            self.entry_descriptors.append(entry)
            need(type(cases) is list and len(cases)==21 and all(type(x) is dict for x in cases) and
                 tuple(x.get("function") for x in cases)==FUNCTIONS and
                 type(warmup) is int and warmup==0 and type(repetitions) is int and repetitions==1,
                 "TWENTY_ONE_FIXED_CALL_SHAPE")
            if mode=="reference":
                need(wire(cases)==self.planned_wire,"REFERENCE_EXACT_ORIGINAL_PLANNED_CASES")
                if active["role"]=="candidate":
                    need("baseline" in self.reference_raw,"BASELINE_VM_SAVED_FIRST")
            else:
                need(set(self.reference_raw)=={"baseline","candidate"} and self.candidate_semantics is not None
                     and self.prepared_descriptor is not None and self.prepared_wire is not None,
                     "TWO_SAVED_VM_RETURNS_BEFORE_NATIVE")
                need(wire(cases)==self.prepared_wire,"NATIVE_EXACT_SAVED_BASELINE_PREPARED_CASES")
                c["native_prepared_entry_checks"]+=1
            ck="reference_runner_entries" if mode=="reference" else "native_runner_entries"
            pk="VM_planned_cases_at_entry" if mode=="reference" else "native_planned_cases_at_entry"
            c[ck]+=1;c[pk]+=21;need(c[ck]<=2 and c[pk]<=42,"TWO_FIXED_ACCEPTED_ROLES")
            active["entry_accepted"]=True
            b.record({"event":"RUNNER_ENTRY_ACCEPTED","ordinal":n,"kind":mode,"role":active["role"],
                      "planned_cases":21,"entry_arguments":entry,
                      "prepared_cases":self.prepared_descriptor if mode=="native" else None,
                      "physical_calls_not_claimed_by_entry":True})
        except BaseException as exc:
            c["runner_entries_rejected"]+=1;b.unknown=True;active["entry_rejected"]=True
            try:
                b.record({"event":"RUNNER_ENTRY_REJECTED","ordinal":n,"kind":label,"role":active["role"],
                          "type":type(exc).__name__,"message":str(exc),"attempt_retained":True,
                          "missing_terminal_observation_not_zero_work":True})
            except BaseException:pass
            raise

    def _complete_reference(self,snapshot):
        need(type(snapshot) is dict and snapshot.get("status")=="returned" and
             snapshot.get("termination_confirmed") is True and snapshot.get("started") is True and
             type(snapshot.get("returncode")) is int and snapshot["returncode"]==0,
             "SAVED_REFERENCE_REAL_RETURN")
        report=snapshot.get("report")
        need(type(report) is dict and report.get("schema")=="hepta.hia.agent.reference-observation.v1" and
             report.get("complete") is True and report.get("planned_cases")==21 and
             report.get("completed_cases")==21 and report.get("warmup")==0 and report.get("repetitions")==1 and
             report.get("native_code_executed") is False and type(report.get("observations")) is list and
             len(report["observations"])==21,"SAVED_REFERENCE_COMPLETE_21")
        for row in report["observations"]:
            need(type(row) is dict and row.get("status")=="returned" and
                 type(row.get("ledger")) is dict and "resources" in row["ledger"],
                 "NO_TRAP_OR_MISSING_REFERENCE_RESOURCE_OBSERVATION")
        return report["observations"]

    def _accept_reference(self,role,raw,descriptor):
        b=self.b;c=b.target_counts;snapshot=json.loads(raw)
        observations=self._complete_reference(snapshot)
        need(role not in self.reference_raw,"ONE_RETURN_PER_REFERENCE_ROLE")
        self.reference_raw[role]=raw
        projected=[self.project(row) for row in observations]
        semantics=[{"value":value,"first_trap":row.get("trap_code"),"resources":row["ledger"]["resources"]}
                   for row,value in zip(observations,projected)]
        if role=="baseline":
            prepared=[];declared=0;undeclared=0
            for case,expected in zip(self.planned,projected):
                if "expected" in case:
                    scope=expected if "buffers" in case["expected"] else {
                        key:value for key,value in expected.items() if key!="buffers"}
                    need(wire(case["expected"])==wire(scope),"DECLARED_ORIGINAL_EXPECTED_MATCHES_BASELINE_VM")
                    declared+=1;c["declared_expected_checks"]+=1
                else:undeclared+=1
                prepared.append({"function":case["function"],"arguments":case["arguments"],"expected":expected})
            need(declared==15 and undeclared==6,"ORIGINAL_15_FULL_ORACLES_6_UNSUPPORTED")
            self.prepared_wire=wire(prepared);self.baseline_semantics=json.loads(wire(semantics))
            self.prepared_descriptor=b.write_json("PREPARED_FROM_BASELINE_VM.private.json",{
                "schema":"hepta.original379-fixed21.saved-prepared-cases.v1",
                "baseline_VM_return":descriptor,"official_service_source_sha256":SERVICE_SHA,
                "official_helper":"_value_observation","cases":prepared,"case_count":21,
                "original_declared_expected_count":15,"original_without_expected_count":6,
                "function_arguments_order_unchanged":True,
                "unsupported_outputs_remain_discard_only":True,
                "no_independent_unsupported_full_output_oracle_created":True})
            c["prepared_baseline_cases_fsynced"]+=1
        else:
            need(self.baseline_semantics is not None,"BASELINE_SEMANTICS_EXIST")
            for i,(left,right) in enumerate(zip(self.baseline_semantics,semantics)):
                need(wire(left)==wire(right),"CANDIDATE_VM_VALUE_TRAP_RESOURCE_MATCH_%d"%i)
                c["candidate_reference_semantic_pairs_checked"]+=1
            self.candidate_semantics=b.write_json("CANDIDATE_VM_SEMANTICS.private.json",{
                "schema":"hepta.original379-fixed21.candidate-vm-semantics.v1",
                "baseline_VM_return":self.return_descriptors["reference:baseline"],
                "candidate_VM_return":descriptor,"pairs":21,
                "value_first_trap_resources_exactly_equal":True,
                "native_expected_still_comes_only_from_baseline_VM":True,
                "unsupported_outputs_remain_discard_only":True})

    def returned(self,frame,arg):
        b=self.b;c=b.target_counts;active=b.active_frames.get(id(frame))
        if active is None:return
        need(active.get("entry_accepted") is True,"NO_RETURN_FOR_REJECTED_ENTRY")
        mode=active["kind"];role=active["role"];native=mode=="native"
        c["runner_return_events"]+=1
        c["native_runner_return_events" if native else "reference_runner_return_events"]+=1
        active["return_event_observed"]=True
        terminal=type(arg) is dict and arg.get("termination_confirmed") is True
        if terminal:c["native_runner_terminal_returns" if native else "reference_runner_terminal_returns"]+=1
        report=arg.get("report") if type(arg) is dict else None
        observed=report.get("measured_calls" if native else "completed_cases") if type(report) is dict else None
        b.record({"event":"RUNNER_RETURN_OBSERVED","ordinal":active["entry_ordinal"],"kind":mode,"role":role,
                  "termination_confirmed":terminal,"reported_calls":observed,
                  "full_return_snapshot_not_yet_fsynced":True,"missing_count_not_assigned_zero":observed is None})
        try:
            if not terminal:b.unknown=True
            key="native" if native else "reference";c[key+"_snapshot_attempts"]+=1
            raw=wire(arg)
            descriptor=b.write_json("%s_%s_RETURN.private.json"%(key.upper(),role.upper()),arg)
            c[key+"_snapshots_fsynced"]+=1
            need(descriptor["bytes"]==len(raw) and descriptor["sha256"]==sha(raw),"SAVED_FULL_RETURN_IDENTITY")
            self.return_descriptors[mode+":"+role]=descriptor;active["return_snapshot"]=descriptor
            b.record({"event":"RUNNER_RETURN_SAVED","ordinal":active["entry_ordinal"],"kind":mode,"role":role,
                      "full_return_object":descriptor,"raw_network_or_child_stdout_bytes_claimed":False})
            if observed is not None:
                need(type(observed) is int and 0<=observed<=21,"ACTUAL_BOUNDED_CALL_REPORT")
                c["native_calls_reported" if native else "VM_cases_reported"]+=observed
            if native:
                need(role not in self.native_raw,"ONE_RETURN_PER_NATIVE_ROLE")
                self.native_raw[role]=raw
            else:self._accept_reference(role,raw,descriptor)
            b.active_frames.pop(id(frame))
        except BaseException:
            b.unknown=True
            raise

    def join_measurements(self,value):
        need(set(self.reference_raw)==set(self.native_raw)=={"baseline","candidate"},
             "FOUR_ORIGINAL_RUNNER_RETURNS_SAVED")
        for role in ("baseline","candidate"):
            need(wire(value["reference_runs"][role])==self.reference_raw[role],
                 "MEASUREMENTS_JOIN_EXACT_SAVED_"+role.upper()+"_VM_RETURN")
            need(wire(value["native_runs"][role]["normal"])==self.native_raw[role],
                 "MEASUREMENTS_JOIN_EXACT_SAVED_"+role.upper()+"_NATIVE_RETURN")
        expected={"runner_entry_attempts":4,"reference_runner_entry_attempts":2,"native_runner_entry_attempts":2,
                  "runner_entries_rejected":0,"runner_return_events":4,"reference_runner_return_events":2,
                  "native_runner_return_events":2,"reference_snapshot_attempts":2,"reference_snapshots_fsynced":2,
                  "native_snapshot_attempts":2,"native_snapshots_fsynced":2,"projection_attempts":42,
                  "projection_returned":42,"declared_expected_checks":15,"prepared_baseline_cases_fsynced":1,
                  "candidate_reference_semantic_pairs_checked":21,"native_prepared_entry_checks":2}
        need(all(self.b.target_counts[k]==v for k,v in expected.items()),"EXACT_NEW_CUSTODY_COUNTS")
        return self.summary()

    def summary(self):
        return {"schema":"hepta.original379-fixed21.runner-custody-summary.v1",
                "entry_arguments":list(self.entry_descriptors),"full_return_objects":dict(self.return_descriptors),
                "prepared_from_saved_baseline_VM":self.prepared_descriptor,
                "candidate_VM_semantics":self.candidate_semantics,
                "official_service_source_sha256":SERVICE_SHA,
                "policy_reference_requires_original_planned":True,
                "policy_native_requires_full_prepared_expected":True,
                "policy_unsupported_outputs_discard_only":True,
                "raw_child_stdout_or_native_output_bytes_claimed":False,
                "raw_custody_is_separately_joined_by_RawRunnerCustody":True,
                "scope":"Saved JSON serializations of actual runner Python return objects; no historical VM reconstruction."}
