"""Offline model checks: real frozen control code, explicitly fake external effects."""
from __future__ import annotations
import ast
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import re
import sys
import types
from types import SimpleNamespace as NS
from offline_common import Run, canonical, decode, digest, need, offline_audit

def clone(value):
    return json.loads(json.dumps(value))

@contextmanager
def patched(changes):
    previous = []
    try:
        for module, name, value in changes:
            existed = hasattr(module, name)
            previous.append((module, name, existed, getattr(module, name, None)))
            setattr(module, name, value)
        yield
    finally:
        for module, name, existed, old in reversed(previous):
            if existed:
                setattr(module, name, old)
            else:
                delattr(module, name)

def module(run, name, relative):
    run.tick("offline_module_import_attempts")
    source = run.texts[relative]
    value = types.ModuleType(name)
    value.__file__ = str(run.root / relative)
    sys.modules[name] = value
    exec(compile(source, value.__file__, "exec"), value.__dict__)
    run.tick("offline_module_imports_completed")
    return value

def case(run, name, operation):
    row = {"name": name, "status": "started", "passed": False}
    run.result["cases"].append(row)
    run.tick("model_case_attempts")
    run.checkpoint()
    try:
        result = operation()
        row.update(status="complete", passed=True, detail=result)
        run.tick("model_cases_completed")
    except BaseException as exc:
        row.update(status="failed", failure_type=type(exc).__name__,
                   failure_code=str(exc) if isinstance(exc, ValueError) else None)
        raise
    finally:
        run.checkpoint()

def caught(operation):
    try:
        operation()
    except Exception as exc:
        return type(exc).__name__, str(exc) if isinstance(exc, ValueError) else None
    raise ValueError("EXPECTED_REJECTION_MISSING")

def routing_checks(run, entry, old_entry, retained, c, valid_progress):
    scope = entry.SCOPE
    key, job, rid = scope["provision_key"], scope["job_id"], scope["request_id"]
    prefix = run.prefix
    files = {
        "/home/qian-qi/.config/hepta-colab/scoped-r14-resource-absence-v1.json":
            run.texts[prefix + "registration/scoped-r14-resource-absence-v1.candidate.json"].encode(),
        "/home/qian-qi/.config/hepta-colab/release-map.json":
            run.texts[prefix + "registration/IMMUTABLE_GLOBAL_MAP_ORIGINAL.json"].encode(),
        "/home/qian-qi/.config/hepta-colab/accounts.json": canonical({"accounts":{"sunfo":{
            "state_dir":"/offline/state/sunfo","profile":"/offline/profile/sunfo.json",
            "email":"offline@example.invalid","keyring_service":"offline","chrome_profile":"offline"}}}),
    }
    calls = {"delegates": [], "loads": [], "config_reads": 0, "closure_checks": 0}
    def delegated(argv):
        calls["delegates"].append(tuple(argv))
        return ("UNCHANGED_OLD_ENTRY", tuple(argv))
    original = NS(dispatch_plan=delegated)
    def read_file(path, **kwargs):
        calls["config_reads"] += 1
        return files[str(path)]
    def verify(control):
        calls["closure_checks"] += 1
        need(control == decode(files[entry_path])["control_release"], "FAKE_EXPECTED_CLOSURE")
    entry_path = "/home/qian-qi/.config/hepta-colab/scoped-r14-resource-absence-v1.json"
    route = NS(_parse=retained._parse, _read_file=read_file,
               _unique_object=retained._unique_object, _identity_digest=retained._identity_digest,
               _routing_envelope=retained._routing_envelope, _routing_map=retained._routing_map,
               _account=retained._account, _ledger_runner=lambda *args:scope["runner_sha256"],
               _verify_release=verify, DispatchPlan=retained.DispatchPlan)
    def load(path, name, expected):
        calls["loads"].append({"name":name,"expected":expected})
        if str(path).endswith(entry.OLD_OUTER):
            need(expected == entry.OLD_OUTER_SHA, "OLD_OUTER_PIN")
            return original
        need(str(path).endswith(entry.OLD_ROUTER) and expected == entry.OLD_ROUTER_SHA,
             "OLD_PARSER_PIN")
        return route
    fake_pwd = NS(getpwuid=lambda unused:NS(pw_dir="/home/qian-qi"))
    changes = [(entry,"load",load),(entry,"pwd",fake_pwd),
               (old_entry,"load",load),(old_entry,"pwd",fake_pwd)]
    def reject(argv, exact_code=None):
        before = len(calls["delegates"])
        error = caught(lambda:entry.dispatch_plan(argv))
        need(len(calls["delegates"]) == before, "LEGACY_DELEGATE_ENTERED")
        if exact_code is not None:
            need(error[1] == exact_code, "ROUTE_ERROR_CODE")
        return {"rejected":True,"old_delegate_calls":0,"error_type":error[0],"code":error[1]}
    def delegate(argv):
        before = len(calls["delegates"])
        result = entry.dispatch_plan(argv)
        need(result == ("UNCHANGED_OLD_ENTRY",tuple(argv))
             and len(calls["delegates"]) == before + 1
             and calls["delegates"][-1] == tuple(argv), "DEFAULT_ARGUMENTS_CHANGED")
        return {"delegated_unchanged":True,"old_delegate_calls":1}
    with patched(changes):
        def old_counterexample():
            target = ("sunfo","manage","reconcile","--key",key)
            need(old_entry.dispatch_plan(target) == ("UNCHANGED_OLD_ENTRY",target),
                 "OLD_325D_NOT_DELEGATED")
            source = run.texts[run.manifest["original_root"] + "/manage_colab.py"]
            parsed = ast.parse(source)
            manager = next(node for node in parsed.body if isinstance(node,ast.ClassDef)
                           and node.name == "Manager")
            functions = [node for node in manager.body if isinstance(node,ast.FunctionDef)
                         and node.name in {"_reconcile","_observe_kernel"}]
            need(len(functions) == 2, "ORIGINAL_METHODS_REQUIRED")
            cls = ast.ClassDef(name="Legacy", bases=[], keywords=[], body=functions, decorator_list=[], type_params=[])
            code = ast.fix_missing_locations(ast.Module(body=[cls],type_ignores=[]))
            env = {"public_record":clone,"stage_absence":NS(PHASE="other"),
                   "stale_bound":NS(MANAGER_PHASE="another"),"identifier":lambda value:value,
                   "BootstrapError":ValueError}
            run.tick("legacy_method_ast_compilation_attempts")
            exec(compile(code,"frozen-original-manager-methods","exec"),env)
            run.tick("legacy_method_ast_compilations_completed")
            old = env["Legacy"]()
            record = clone(valid_progress)
            c.retained_manager(record)
            saved = []
            old.journal = NS(save=lambda value:saved.append(clone(value)))
            old.backend = NS(jupyter=lambda *args:[{"path":"offline.ipynb",
                "kernel":{"id":record["kernel_id"]},"id":record["server_session_id"]}])
            old._assignment = lambda value:NS(endpoint=value["endpoint"])
            old.reconcile_diagnostic = None
            old._reconcile(record)
            need(record["phase"] == "bound" and len(saved) == 1, "OLD_PHASE_COUNTEREXAMPLE")
            return {"old_dispatcher_delegated":True,"old_methods_executed_offline":2,
                    "synthetic_phase_before":"current_resource_absence_v1",
                    "synthetic_phase_after":record["phase"],"real_provider_calls":0}
        case(run,"routing_old_325d_counterexample",old_counterexample)
        legacy = [
          ("create",("sunfo","manage","create","--key",key,"--kind","cpu")),
          ("bind",("sunfo","manage","bind","--key",key,"--profile","/offline/profile.json")),
          ("reconcile",("sunfo","manage","reconcile","--key",key)),
          ("release",("sunfo","manage","release","--key",key,"--jobs-state-dir","/offline/jobs")),
          ("close_unstarted",("sunfo","manage","close-unstarted","--key",key)),
          ("continue",("sunfo","manage","stage-continue-complete","--key",key,"--job-id",job)),
          ("stage_inspect",("sunfo","manage","stage-inspect","--key",key,"--job-id",job)),
          ("old_stage_retire",("sunfo","manage","stage-retire-absent","--key",key,"--job-id",job)),
          ("equals_key",("sunfo","manage","reconcile","--key="+key)),
          ("short_manager_option",("sunfo","manage","reconcile","--ke="+key)),
          ("leading_provision_option",("--provision-key",key,"sunfo","manage","reconcile","--key",key)),
          ("inline_provision_option",("sunfo","--provision-key="+key,"manage","reconcile","--key",key)),
          ("run",("sunfo","run","run","--job-id",job)),
          ("cancel",("sunfo","run","cancel","--job-id",job)),
          ("status",("sunfo","run","status","--job-id="+job)),
          ("status_local",("sunfo","run","status","--job-id",job,"--local")),
          ("read",("sunfo","run","read","--job-id",job,"--stream","stdout")),
          ("fetch",("sunfo","run","fetch","--job-id",job,"--artifact","result.json","--destination","/offline/a")),
          ("inspect_key",("sunfo","run","inspect-key","--key",key)),
          ("submit",("sunfo","run","submit","--key",key,"--code-file","/offline/source.py")),
        ]
        for name, argv in legacy:
            case(run,"quarantine_"+name,lambda argv=argv:reject(argv))
        for name, argv in [
            ("other_key",("sunfo","manage","reconcile","--key","unrelated-key")),
            ("other_account",("qiqian","manage","reconcile","--key",key)),
            ("substring",("sunfo","manage","reconcile","--key",key+"x")),
            ("unrelated_inventory",("sunfo","manage","inventory")),
            ("unrelated_opaque",("other-account","unexpected","untouched"))]:
            case(run,"default_"+name,lambda argv=argv:delegate(argv))
        for command in entry.COMMANDS:
            argv = ["sunfo","manage",command,"--key",key,"--job-id",job,"--request-id",rid]
            if command != entry.COMMANDS[0]:
                argv += ["--plan-sha256","a"*64]
            def new_route(argv=argv):
                before = len(calls["delegates"])
                plan = entry.dispatch_plan(argv)
                need(plan.release == "current-r14-absence-retirement-v1"
                     and tuple(plan.command[-len(argv):]) == tuple(argv)
                     and len(calls["delegates"]) == before, "EXACT_NEW_ROUTE")
                return {"candidate_control_selected":True,"legacy_delegate_calls":0}
            case(run,"new_"+command,new_route)
        valid = ["sunfo","manage",entry.COMMANDS[0],"--key",key,"--job-id",job,"--request-id",rid]
        bad = list(valid); bad[0] = "qiqian"
        case(run,"new_wrong_account",lambda:reject(bad,"RETIREMENT_EXACT_ARGUMENTS"))
        bad_key = list(valid); bad_key[4] = "different"
        case(run,"new_wrong_key",lambda:reject(bad_key,"RETIREMENT_EXACT_ARGUMENTS"))
        no_plan = list(valid); no_plan[2] = entry.COMMANDS[1]
        case(run,"new_missing_plan",lambda:reject(no_plan,"RETIREMENT_EXACT_ARGUMENTS"))
        original_policy = files[entry_path]
        def policy_mismatch():
            files[entry_path] = original_policy + b" "
            try:
                return reject(valid,"RETIREMENT_POLICY_CHANGED")
            finally:
                files[entry_path] = original_policy
        case(run,"changed_policy_refused",policy_mismatch)
        map_path = "/home/qian-qi/.config/hepta-colab/release-map.json"
        original_map = files[map_path]
        def map_mismatch():
            files[map_path] = original_map + b" "
            try:
                return reject(valid,"RETIREMENT_RETAINED_MAP_CHANGED")
            finally:
                files[map_path] = original_map
        case(run,"changed_global_map_refused",map_mismatch)
        with patched([(route,"_ledger_runner",lambda *unused:"0"*64)]):
            case(run,"changed_original_runner_refused",
                 lambda:reject(valid,"RETIREMENT_ORIGINAL_RUNNER_JOIN"))
    run.result["routing_fake_counters"] = {key:(len(value) if isinstance(value,list) else value)
                                           for key,value in calls.items()}
    run.check("routing_cases_all_passed",
              all(row["passed"] for row in run.result["cases"]))

class MemoryModel:
    """Fake persistence/provider seams; only the frozen state machine is executed."""
    def __init__(self, run, c, io, control, router, base, modes=()):
        self.run, self.c, self.io, self.control, self.router_module, self.base = run,c,io,control,router,base
        self.modes = set(modes)
        self.events, self.files = [], {}
        self.clock = datetime(2026,12,31,23,0,0,tzinfo=timezone.utc)
        self.rechecks = self.plan_rechecks = self.observations = self.manager_calls = 0
        self.revision = 0
        self.original = clone(decode(run.texts[run.prefix +
            "offline_qualification/fixtures/original_normal_reply.json"])["result"])
        c.normal_original(self.original)
        self.original_manager = {
            "schema":1, "key":self.original["provision_key"],"phase":"bound",
            "updated_at":self.original["updated_at"],"endpoint":"offline-owned",
            "runtime_submit_attempts":1,"kernel_submit_attempts":1,
            "kernel_id":"11111111-1111-4111-8111-111111111111",
            "server_session_id":"22222222-2222-4222-8222-222222222222",
            "kernel_path":"offline.ipynb","profile_hash":"a"*64}
        self.scope = {"request_id":self.original["request_id"],
            "key":self.original["provision_key"],"job_id":self.original["adapter_job_id"],
            "account_identity_sha256":self.original["account_identity_sha256"],
            "endpoint":"offline-owned","notebook_hash":"33333333-3333-4333-8333-333333333333",
            "kernel_id":self.original_manager["kernel_id"],"session_id":"44444444-4444-4444-8444-444444444444",
            "server_session_id":self.original_manager["server_session_id"],
            "session_name":"offline","profile_sha256":"a"*64,"payload_sha256":"b"*64,
            "code_sha256":self.original["intent"]["source_sha256"],
            "spec":{"variant":"DEFAULT","accelerator":"NONE","shape":"STANDARD"},
            "resource":clone(c.RESOURCE)}
        history = {"historical_scientific_state":"unknown","historical_remote_effect":"unknown",
            "pre_science_asserted":False,"absence_inferred_from_history":False,
            "source_family_verified":True,"original_payload_verified":True,
            "fixture_boundary":"synthetic history; real phase decoding is not exercised here"}
        self.snap = {"original_normal":clone(self.original),
            "original_manager":clone(self.original_manager),"scope":clone(self.scope),
            "history":history,"job":{"worker_pid":314159,"worker_start_ticks":"271828"}}
        self.plan = {"schema":c.SCHEMA,"scope":clone(self.scope),
            "original_normal_sha256":c.digest(c.canonical(self.original)),
            "snapshot_sha256":c.digest(c.canonical(self.snap)),"history":history,
            "worker_identity":{"pid":314159,"start_ticks":"271828"},
            "source_files":{"fixture":"synthetic supplied IO boundary"},
            "input_files":{"fixture":"synthetic supplied IO boundary"},
            "limits":clone(c.LIMITS),"allowed_effects":clone(c.ALLOWED)}
        self.ph = c.validate_plan(self.plan)
        self.normal = clone(self.original)
        self.normal[c.FIELD] = {"schema":c.SCHEMA,"original":clone(self.original),
            "plan":clone(self.plan),"stage":"PLANNED","approval_sha256":None,
            "future_fence":None,"manager_receipt":None,"artifacts":[]}
        c.retained_normal(self.normal)
        self.manager_record = clone(self.original_manager)
        self.manager_path = Path("/offline/bootstrap/provisioning/record.json")
        self.manager = NS(journal=NS(root=Path("/offline/bootstrap"),
                         path=lambda key:self.manager_path), backend=NS())
        home = Path("/offline")
        self.normal_router = NS(home=home,
            store=NS(root=home/".local/state/hepta-compute",
                locks=home/".local/state/hepta-compute/locks",
                jobs=home/".local/state/hepta-compute/jobs",
                database=home/".local/state/hepta-compute/router.sqlite3"),
            accounts=lambda provider,account:[(provider,account)],
            call=self.call_manager)
        self.budget = io.Budget()

    def now(self):
        return self.clock.isoformat()

    @contextmanager
    def lock(self, *unused, **kwargs):
        self.events.append("fake_lock_enter")
        try:
            yield NS()
        finally:
            self.events.append("fake_lock_exit")

    def load_manager(self, api, manager, key, budget):
        need(key == self.original["provision_key"], "FAKE_MANAGER_KEY")
        return clone(self.manager_record), {"revision":self.revision}

    def write(self, api, path, value, budget, **kwargs):
        path = Path(path)
        raw = self.c.canonical(value)
        budget.charge("write_bytes",len(raw))
        self.events.append("fake_write_attempt")
        if path == self.manager_path:
            need(kwargs.get("expected") == {"revision":self.revision}, "FAKE_MANAGER_CAS")
            self.manager_record = clone(value)
            self.revision += 1
            self.events.append("manager_"+value[self.c.FIELD]["state"]+"_durable")
        self.files[str(path)] = clone(value)
        return {"path":str(path),"bytes":len(raw),"sha256":digest(raw),
                "metadata":[0,0,0,0,0,0,0,0,self.revision]}

    def put_once(self, api, path, value, budget):
        if str(path) in self.files:
            need(self.files[str(path)] == value, "FAKE_PUT_ONCE_CONFLICT")
        return self.write(api,path,value,budget)

    def normal_save(self, router, previous, proposed, event, budget):
        need(self.normal == previous, "FAKE_NORMAL_CAS")
        value = clone(proposed)
        value["updated_at"] = self.now()
        value.setdefault("events",[]).append({"at":self.now(),"event":event})
        self.c.retained_normal(value)
        old = previous[self.c.FIELD]["future_fence"]
        if old is not None:
            need(value[self.c.FIELD]["future_fence"] == old, "FAKE_NORMAL_FENCE_IMMUTABLE")
        self.normal = value
        self.events.append("normal_"+value[self.c.FIELD]["stage"]+"_durable")
        return clone(value)

    def recheck(self, *unused, **kwargs):
        self.rechecks += 1
        self.events.append("fake_original_recheck")
        if "worker_live" in self.modes:
            raise self.c.CloseError("ORIGINAL_WORKER_ENDED_REQUIRED")
        if "postflight_changed" in self.modes and self.rechecks >= 2:
            raise self.c.CloseError("ORIGINAL_SOURCE_CHANGED")
        return {"original_pid":314159,"original_start_ticks":"271828",
                "observation":"PID_ABSENT_THIS_READ"}

    def recheck_plan(self, *unused):
        self.plan_rechecks += 1
        if "source_changed" in self.modes:
            raise self.c.CloseError("MAINTENANCE_SOURCE_CHANGED")

    def sleep(self, seconds):
        need(seconds == 2.0, "FIXED_WAIT")
        self.events.append("fake_wait")
        self.clock += timedelta(seconds=0 if "short_separation" in self.modes else seconds)

    def observe(self, backend, scope, budget, api):
        self.observations += 1
        self.events.append("fake_observe_"+str(self.observations))
        self.c.retained_normal(self.normal)
        self.c.retained_manager(self.manager_record)
        need(self.normal[self.c.FIELD]["future_fence"] ==
             self.manager_record[self.c.FIELD]["future_fence"], "FENCES_MUST_MATCH_BEFORE_OBSERVE")
        need("normal_FENCED_durable" in self.events
             and "manager_FENCED_durable" in self.events, "BOTH_FENCES_BEFORE_OBSERVE")
        budget.charge("provider_calls",1)
        if (("first_exception" in self.modes and self.observations == 1)
            or ("second_exception" in self.modes and self.observations == 2)):
            raise ConnectionError("offline injected read failure")
        budget.charge("provider_calls",2)
        present = ("present" in self.modes or
                   ("second_present" in self.modes and self.observations == 2))
        row = {"scope":clone(scope),"scope_sha256":self.c.digest(self.c.canonical(scope)),
            "started_at":self.now(),"observed_at":self.now(),"present":present,
            "response_type":"Assignment" if present else "GetAssignmentResponse",
            "notebook_identity_verified":not present,"request_spec_bound":True,
            "shape_echo_available":False,"account_identity_verified":True,
            "provider_read_count":3,"original_endpoint_count":int(present),
            "assignment_list_count":int(present),"consumption_assignment_count":int(present),
            "assignment_endpoint_ids_unique":True,"atomic_provider_snapshot":False}
        if "bad_type" in self.modes:
            row["response_type"] = "dict"
        self.c.validate_observation(row,scope,self.now())
        budget.endpoint_observations.append(clone(row))
        return row,None

    def call_manager(self, original, args, timeout):
        self.manager_calls += 1
        need(timeout == 660 and original == self.original, "ORIGINAL_NORMAL_CALL")
        if "lost_before_manager" in self.modes:
            raise ConnectionError("offline lost before manager")
        command = args[1]
        result = None
        failed = None
        try:
            result = self.control.retire_operation(NS(),self.manager,
                original["request_id"],original["provision_key"],original["adapter_job_id"],
                self.ph,self.budget,observe_only=command == self.control.COMMANDS[2])
        except Exception as exc:
            failed = self.c.error_type(exc)
        pin = {"path":"/offline/final.json","bytes":1,"sha256":"f"*64,"metadata":[0]*9}
        if "missing_final" in self.modes:
            pin = None
        return {"schema":self.c.SCHEMA,"status":"CURRENT_RESOURCE_ABSENCE_MAINTENANCE",
            "command":command,"request_id":original["request_id"],"key":original["provision_key"],
            "job_id":original["adapter_job_id"],"result":result,"returncode":2 if failed else 0,
            "scientific_state_unchanged":"unknown","original_request_must_not_be_replayed":True,
            "failures":[failed] if failed else [],"final_receipt":pin,"artifacts":[pin] if pin else []}

    @contextmanager
    def active(self):
        c,io,ctl,r,b = self.c,self.io,self.control,self.router_module,self.base
        fake_pwd = NS(getpwuid=lambda unused:NS(pw_dir="/offline"))
        changes = [
            (c,"now",self.now),(r,"pwd",fake_pwd),
            (io,"read_normal",lambda *unused:clone(self.normal)),
            (io,"manager_lock",self.lock),(io,"database",self.lock),(io,"file_lock",self.lock),
            (io,"load_manager",self.load_manager),(io,"write_json",self.write),
            (io,"put_once",self.put_once),(io,"recheck",self.recheck),
            (io,"private_directory",lambda api,path:Path(path)),
            (io,"input_files",lambda *unused:{"offline_verified_boundary":True}),
            (io,"read_file",lambda *unused:(b"offline-placeholder",{})),
            (ctl,"read_bound_plan",lambda *unused:(Path("/offline/proof"),clone(self.plan),clone(self.snap))),
            (ctl,"recheck_plan",self.recheck_plan),(ctl,"time",NS(sleep=self.sleep)),
            (ctl.remote,"observe",self.observe),
            (r,"get",lambda *unused:clone(self.normal)),(r,"save",self.normal_save),
            (b,"validate_provider_intent",lambda *unused:None),
            (b,"task_owned_colab_allocation",lambda *unused:True)]
        with patched(changes):
            yield self

    def execute(self, inspect=False, expected=None):
        command = self.router_module.COMMANDS[2 if inspect else 1]
        return self.router_module._perform(self.normal_router,command,self.original["request_id"],
                                          self.ph if expected is None else expected,self.budget)

    def summary(self):
        return {"normal_stage":self.normal[self.c.FIELD]["stage"],
            "normal_state":self.normal["state"],"manager_phase":self.manager_record["phase"],
            "manager_state":self.manager_record.get(self.c.FIELD,{}).get("state"),
            "fake_resource_observation_attempts":self.observations,
            "fake_high_level_resource_calls":self.budget.provider_calls,
            "fake_manager_calls":self.manager_calls,"fake_manager_persistence_versions":self.revision,
            "fake_event_order":list(self.events),"actual_provider_calls":0}

    def unchanged_originals(self):
        self.c.retained_normal(self.normal)
        need(self.normal[self.c.FIELD]["original"] == self.original, "ORIGINAL_NORMAL_CHANGED")
        if self.c.FIELD in self.manager_record:
            self.c.retained_manager(self.manager_record)
            need(self.manager_record[self.c.FIELD]["original"] == self.original_manager,
                 "ORIGINAL_MANAGER_CHANGED")

def custody_checks(run,c,io,ctl,r,base):
    models = []
    def fresh(modes=()):
        value = MemoryModel(run,c,io,ctl,r,base,modes)
        models.append(value)
        return value
    success = fresh()
    def two_absent():
        with success.active():
            success.execute()
            success.unchanged_originals()
            need(success.normal["state"] == c.TERMINAL and success.observations == 2,
                 "TWO_ABSENT_REQUIRED")
            c.validate_proof(success.manager_record[c.FIELD]["proof"],success.plan)
        return success.summary()
    case(run,"custody_two_absent_terminal",two_absent)
    def pending(modes, expected_observations):
        model = fresh(modes)
        with model.active():
            model.execute()
            model.unchanged_originals()
            need(model.normal["state"] == model.original["state"]
                 and model.normal[c.FIELD]["stage"] == "PENDING"
                 and model.observations == expected_observations, "PENDING_CUSTODY_REQUIRED")
            if c.FIELD in model.manager_record:
                need(model.manager_record[c.FIELD]["proof"] is None, "PENDING_PROOF_FORBIDDEN")
        return model.summary()
    for name,modes,observations in [
        ("present",("present",),1),("absent_then_present",("second_present",),2),
        ("first_exception",("first_exception",),1),("second_exception",("second_exception",),2),
        ("typed_rejection",("bad_type",),1),("time_separation",("short_separation",),2),
        ("worker_live",("worker_live",),0),("postflight_changed",("postflight_changed",),2),
        ("source_changed",("source_changed",),0)]:
        case(run,"custody_"+name,lambda modes=modes,observations=observations:pending(modes,observations))
    def no_fence():
        model = fresh()
        with model.active():
            error = caught(lambda:ctl.retire_operation(NS(),model.manager,
                model.original["request_id"],model.original["provision_key"],
                model.original["adapter_job_id"],model.ph,model.budget,observe_only=True))
            need(model.observations == 0 and error[1] == "DURABLE_NORMAL_FENCE_REQUIRED",
                 "NO_FENCE_CONTROL")
        return model.summary()
    case(run,"custody_manager_without_normal_fence",no_fence)
    def wrong_plan():
        model = fresh()
        with model.active():
            error = caught(lambda:model.execute(expected="0"*64))
            need(error[1] == "EXPECTED_PLAN_REQUIRED" and model.manager_calls == 0
                 and model.normal[c.FIELD]["stage"] == "PLANNED", "BAD_PLAN_CONTROL")
        return model.summary()
    case(run,"custody_wrong_expected_plan",wrong_plan)
    def duplicate_pending():
        model = fresh(("present",))
        with model.active():
            model.execute()
            prior = model.manager_calls,model.observations
            error = caught(lambda:model.execute())
            need(error[1] == "NO_SECOND_RETIRE_REQUEST" and
                 prior == (model.manager_calls,model.observations), "DUPLICATE_REQUEST_CONTROL")
        return model.summary()
    case(run,"custody_duplicate_pending_retire",duplicate_pending)
    def missing_final_then_inspect():
        model = fresh(("missing_final",))
        with model.active():
            error = caught(lambda:model.execute())
            need(error[1] == "MANAGER_FINAL_ARTIFACT_REQUIRED"
                 and model.normal[c.FIELD]["stage"] == "FENCED"
                 and model.manager_record[c.FIELD]["state"] == "RETIRED",
                 "FINAL_RECEIPT_CUSTODY")
            old_fence = clone(model.normal[c.FIELD]["future_fence"])
            model.modes.remove("missing_final")
            model.execute(inspect=True)
            model.unchanged_originals()
            need(model.normal["state"] == c.TERMINAL and model.observations == 2
                 and model.normal[c.FIELD]["future_fence"] == old_fence,
                 "INSPECT_SAME_PROOF_WITHOUT_RESOURCE_RETRY")
        return model.summary()
    case(run,"custody_missing_final_then_same_fence_inspect",missing_final_then_inspect)
    def lost_then_inspect():
        model = fresh(("lost_before_manager",))
        with model.active():
            caught(lambda:model.execute())
            need(model.normal[c.FIELD]["stage"] == "FENCED"
                 and model.manager_record["phase"] == "bound" and model.observations == 0,
                 "LOST_CALL_FENCE")
            old_fence = clone(model.normal[c.FIELD]["future_fence"])
            model.modes.remove("lost_before_manager")
            model.execute(inspect=True)
            model.unchanged_originals()
            need(model.normal["state"] == c.TERMINAL and model.observations == 2
                 and model.normal[c.FIELD]["future_fence"] == old_fence,
                 "LOST_CALL_INSPECT_RECOVERY")
        return model.summary()
    case(run,"custody_lost_manager_call_then_inspect",lost_then_inspect)
    def mutated_fence():
        model = fresh(("present",))
        with model.active():
            model.execute()
            model.manager_record[c.FIELD]["future_fence"]["created_at"] = "2026-12-31T22:59:59+00:00"
            before = model.observations
            model.execute(inspect=True)
            need(model.observations == before and model.normal["state"] == model.original["state"],
                 "FENCE_MUTATION_NOT_REJECTED")
        return model.summary()
    case(run,"custody_changed_manager_fence",mutated_fence)
    proof = clone(success.manager_record[c.FIELD]["proof"])
    for name,mutate in [
        ("claims_pre_science",lambda p:p.update(pre_science_asserted=True)),
        ("mutation_attempt",lambda p:p.update(provider_mutation_attempts=1)),
        ("missing_second",lambda p:p.update(observations=p["observations"][:1])),
        ("present_second",lambda p:p["observations"][1].update(present=True)),
        ("different_scope",lambda p:p["scope"].update(request_id="different")),
        ("wrong_worker",lambda p:p["original_worker"].update(original_start_ticks="0")),
        ("no_future_fence",lambda p:p.update(future_fence=None))]:
        def invalid_proof(mutate=mutate):
            candidate = clone(proof)
            mutate(candidate)
            error = caught(lambda:c.validate_proof(candidate,success.plan))
            return {"rejected":True,"error_type":error[0],"code":error[1],
                    "actual_provider_calls":0}
        case(run,"proof_"+name,invalid_proof)
    run.result["fake_custody_totals"] = {
        "models":len(models),"manager_calls":sum(model.manager_calls for model in models),
        "observation_attempts":sum(model.observations for model in models),
        "high_level_resource_calls":sum(model.budget.provider_calls for model in models),
        "manager_persistence_versions":sum(model.revision for model in models)}
    run.check("custody_and_proof_cases_all_passed",
              all(row["passed"] for row in run.result["cases"]))
def backend_checks(run,c,io,backend):
    import base64
    class Assignment:
        def __init__(self, endpoint):
            self.endpoint = endpoint
    class GetAssignmentResponse:
        def __init__(self, notebook):
            self.nbh = base64.urlsafe_b64encode(notebook.bytes).decode().rstrip("=")
            self.acc = "NONE"
            self.variant = NS(value="DEFAULT")
    fake = types.ModuleType("colab_cli.client")
    fake.Assignment, fake.GetAssignmentResponse = Assignment, GetAssignmentResponse
    fake.Accelerator, fake.Shape, fake.Variant = {"NONE":"NONE"},{"STANDARD":"STANDARD"},{"DEFAULT":"DEFAULT"}
    fake.uuid_to_web_safe_base64 = lambda value:base64.urlsafe_b64encode(value.bytes).decode().rstrip("=")
    parent = types.ModuleType("colab_cli")
    before = {key:sys.modules.get(key) for key in ("colab_cli","colab_cli.client")}
    sys.modules["colab_cli"],sys.modules["colab_cli.client"] = parent,fake
    scope = {"account_identity_sha256":c.digest(b"colab:offline@example.invalid"),
        "endpoint":"offline-original","notebook_hash":"55555555-5555-4555-8555-555555555555",
        "spec":{"variant":"DEFAULT","accelerator":"NONE","shape":"STANDARD"}}
    cases = [
        ("absent",3,True),("present",3,True),("absent_other_jobs",3,True),
        ("wrong_account",0,False),("wrong_notebook",1,False),
        ("unknown_type",1,False),("name_only_type",1,False),
        ("duplicate_endpoint",2,False),("inventory_conflict",2,False),
        ("boolean_consumption",3,False),("bad_inventory_type",2,False),
        ("query_exception",1,False),("consumption_exception",3,False)]
    summaries = []
    try:
        for name,expected_count,accepted in cases:
            def one(name=name,expected_count=expected_count,accepted=accepted):
                calls = []
                budget = io.Budget()
                present = name == "present"
                def exact(notebook,variant,accelerator,shape):
                    calls.append("exact_notebook_get")
                    if name == "query_exception":
                        raise ConnectionError("offline")
                    if name == "unknown_type":
                        return {}
                    if name == "name_only_type":
                        return type("GetAssignmentResponse",(),{})()
                    if present:
                        return Assignment("offline-original")
                    value = GetAssignmentResponse(notebook)
                    if name == "wrong_notebook":
                        value.nbh = "different"
                    return value
                def assignments():
                    calls.append("assignments_get")
                    if name == "bad_inventory_type":
                        return ()
                    if name == "duplicate_endpoint":
                        return [Assignment("other"),Assignment("other")]
                    if name == "inventory_conflict":
                        return [Assignment("offline-original")]
                    if present:
                        return [Assignment("offline-original")]
                    return [Assignment("other")] if name == "absent_other_jobs" else []
                def consumption():
                    calls.append("consumption_get")
                    if name == "consumption_exception":
                        raise ConnectionError("offline")
                    return NS(assignments_count=True if name == "boolean_consumption"
                              else int(present or name == "absent_other_jobs"))
                remote = NS(account={"status":"authorized",
                    "account_email":"wrong@example.invalid" if name == "wrong_account"
                                    else "offline@example.invalid"},
                    client=NS(_get_assignment=exact,get_consumption_user_info=consumption),
                    assignments=assignments)
                api = NS(assignment_projection=lambda value:{"endpoint":value.endpoint,**scope["spec"]})
                if accepted:
                    row,_ = backend.observe(remote,scope,budget,api)
                    need(row["present"] is present and len(budget.endpoint_observations) == 1,
                         "BACKEND_EXPECTED_OBSERVATION")
                    error = None
                else:
                    error = caught(lambda:backend.observe(remote,scope,budget,api))
                    need(not budget.endpoint_observations, "INVALID_OBSERVATION_RETAINED_AS_VALID")
                need(budget.provider_calls == expected_count == len(calls),
                     "PRECHARGED_FAKE_PROVIDER_COUNT")
                need(all(value in {"exact_notebook_get","assignments_get","consumption_get"}
                         for value in calls), "MUTATION_OR_OTHER_CALL")
                detail = {"fake_call_names":calls,"fake_call_count":len(calls),
                    "accepted_synthetic_observation":accepted,"error":error,"actual_provider_calls":0}
                summaries.append(detail)
                return detail
            case(run,"backend_"+name,one)
    finally:
        for key,value in before.items():
            if value is None:
                sys.modules.pop(key,None)
            else:
                sys.modules[key] = value
    run.result["fake_backend_high_level_calls"] = sum(row["fake_call_count"] for row in summaries)
    run.check("backend_cases_all_passed",len(summaries) == 13
              and all(row["passed"] for row in run.result["cases"]))

def qualify(run):
    run.inputs()
    prefix = run.prefix + "proposed/"
    fake_base = types.ModuleType("hepta_compute_base")
    fake_base.SAFE_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}\Z")
    fake_base.TERMINAL = {"RETIRED_ABSENT_HISTORY_UNKNOWN"}
    class RouterError(ValueError):
        def __init__(self, code, detail=None):
            self.code, self.detail = code,detail
            super().__init__(code)
    fake_base.RouterError = RouterError
    sys.modules["hepta_compute_base"] = fake_base
    c = module(run,"resource_absence_contract_v1",prefix+"resource_absence_contract_v1.py")
    io = module(run,"resource_absence_io_v1",prefix+"resource_absence_io_v1.py")
    backend = module(run,"resource_absence_backend_v1",prefix+"resource_absence_backend_v1.py")
    ctl = module(run,"resource_absence_control_v1",prefix+"resource_absence_control_v1.py")
    router = module(run,"resource_absence_router_v1",prefix+"resource_absence_router_v1.py")
    entry = module(run,"offline_retirement_dispatcher",prefix+"retirement_dispatcher.py")
    old_entry = module(run,"offline_325d_dispatcher",run.prefix+
                       "offline_qualification/fixtures/retirement_dispatcher_325d.py")
    retained = module(run,"offline_retained_dispatcher",run.prefix+
                      "offline_qualification/fixtures/retained_dispatcher_17b.py")
    original = decode(run.texts[run.prefix+
        "offline_qualification/fixtures/original_normal_reply.json"])["result"]
    c.normal_original(original)
    run.check("real_archived_normal_contract_validates",True)
    run.tick("synthetic_route_fixture_constructions")
    seed = MemoryModel(run,c,io,ctl,router,fake_base)
    with seed.active():
        progress = ctl.new_progress(seed.original_manager,seed.plan,c.make_fence(seed.plan))
    routing_checks(run,entry,old_entry,retained,c,progress)
    custody_checks(run,c,io,ctl,router,fake_base)
    backend_checks(run,c,io,backend)
    run.check("fixed_71_cases_and_eight_imports",
        len(run.result["cases"]) == 71 and run.result["counts"]["model_cases_completed"] == 71
        and run.result["counts"]["offline_module_imports_completed"] == 8)
    from offline_common import FORBIDDEN_ATTEMPTS
    run.result["denied_external_attempts"] = list(FORBIDDEN_ATTEMPTS)
    run.check("no_live_external_attempts",not FORBIDDEN_ATTEMPTS)
    run.result["limitations"] = [
        "All provider observations and SDK return objects are synthetic; none establish current absence.",
        "State-machine filesystem/SQLite/CAS/locks/authorization/source-read seams are fake.",
        "The real archived normal contract is checked, but new plan scope/history/snapshot in memory are synthetic.",
        "Dispatcher parsing and routing-envelope algorithms are real; installed closures/account/ledger reads are fake.",
        "Full source identity is checked against Git-bound inputs; installed runtime completeness is not measured.",
        "Only _perform/retire_operation and contract guards are exercised; live CLI transport/final file IO is not claimed.",
        "Original R14 science and resource state remain unknown; no deployment or replay."]
    return run.finish(10)

def main():
    run = None
    try:
        run = Run("offline_model")
        sys.addaudithook(offline_audit)
        return qualify(run)
    except BaseException as exc:
        if run is None:
            raise
        return run.fail(exc)

if __name__ == "__main__":
    raise SystemExit(main())
