"""One paid decision: legal fixed execution, analytical choice, or at most one native call.

This is a source-only planner component, not an installed owner member or a grant
of permission to dispatch. A new, separately reviewed paid adapter must persist
both returned strings and use the new value schema.
"""
from dataclasses import asdict
import copy
from fractions import Fraction
import hashlib
from pathlib import Path
import time
from shared_capture_conditional_selector_v1.conditional_law import EmpiricalCellEstimator
from shared_capture_conditional_selector_v1.conditional_values import parse_group, select_values, bits, outward
from shared_capture_conditional_selector_v1.return_contract import canonical, digest, sha
from shared_capture_copy_catalog_v1.copy_factory import strict_bank, CONTRACT_SHA
from shared_capture_copy_catalog_v1.copy_graph import encode_group
from shared_capture_copy_catalog_v1.copy_native import CopyStochasticRunner
from .choice_contract import (SCHEMA,POLICIES,SCALE,FIXED_SETUP_TICKS,MAX_PROOF_BYTES,
    Unsupported,full_catalog,objective_manifest,bounded_value)
from .pending_context import STORAGE_GENERATION,build_paid_query,validate_paid_query
from .prefix_bounds import prefix_bounds

class OneShotChoicePlanner:
    def __init__(self, *, policy, capture_id, past_sha256, past_provider,
                 model_family_generation, bank_path, bank_pin, bank_canonical_digest,
                 collector_sha256, scorer_sha256, binary, native_directory):
        if policy not in POLICIES or type(capture_id) is not str or not 0 < len(capture_id) <= 64:
            raise Unsupported("fixed computation policy and capture identity")
        if (type(bank_pin) is not dict or set(bank_pin)!={"bytes","sha256"}
                or type(bank_pin["bytes"]) is not int or not 0 < bank_pin["bytes"] <= 1_048_576):
            raise Unsupported("one bounded frozen train bank")
        for value in (past_sha256,model_family_generation,bank_pin["sha256"],
                      bank_canonical_digest,collector_sha256,scorer_sha256):
            sha(value,"explicit task/data provenance")
        if not callable(past_provider):
            raise Unsupported("future paid adapter's bound past capability")
        self.policy,self.capture_id,self.past_sha256 = policy,capture_id,past_sha256
        self.past_provider,self.model_family_generation = past_provider,model_family_generation
        self.bank_path,self.bank_pin = Path(bank_path),copy.deepcopy(bank_pin)
        self.bank_digest = bank_canonical_digest
        self.collector_sha,self.scorer_sha = collector_sha256,scorer_sha256
        self.binary,self.native_directory = binary,native_directory
        self.objective = objective_manifest(model_family_generation,bank_canonical_digest,STORAGE_GENERATION)
        self.objective_digest = digest(self.objective)
        self.identity = digest({"schema":"hepta.paid-compute-choice-planner.v1",
            "objective_digest":self.objective_digest,"policy":policy,"capture_id":capture_id,
            "past_sha256":past_sha256,"bank_pin":self.bank_pin})
        self.attempted,self.poisoned,self.runner = False,False,None
        self.records = []

    def check_integrity(self):
        current = objective_manifest(self.model_family_generation,self.bank_digest,STORAGE_GENERATION)
        identity = digest({"schema":"hepta.paid-compute-choice-planner.v1",
            "objective_digest":digest(current),"policy":self.policy,"capture_id":self.capture_id,
            "past_sha256":self.past_sha256,"bank_pin":self.bank_pin})
        if (self.policy not in POLICIES or canonical(current)!=canonical(self.objective)
                or digest(current)!=self.objective_digest or identity!=self.identity):
            raise Unsupported("the bound computation action or task changed")
        return identity

    def _estimator(self, row):
        row["bank_read_attempts"] += 1
        path = self.bank_path
        if path.is_symlink() or not path.is_file():
            raise Unsupported("regular immutable train-only bank")
        before = path.stat()
        if before.st_size != self.bank_pin["bytes"] or before.st_nlink != 1:
            raise Unsupported("exact bank file size and one link")
        raw = path.read_bytes()
        after = path.stat()
        fields = ("st_dev","st_ino","st_size","st_mtime_ns")
        if (any(getattr(before,k)!=getattr(after,k) for k in fields)
                or len(raw)!=self.bank_pin["bytes"] or hashlib.sha256(raw).hexdigest()!=self.bank_pin["sha256"]):
            raise Unsupported("bank bytes changed during the paid read")
        bank = strict_bank(raw)
        if digest(bank) != self.bank_digest:
            raise Unsupported("raw and canonical bank identities")
        result = EmpiricalCellEstimator(bank,self.model_family_generation,
            self.collector_sha,self.scorer_sha,CONTRACT_SHA)
        row.update(bank_read_returns=1,bank_read_bytes=len(raw))
        return result

    def choose(self, joint):
        if self.attempted or self.poisoned:
            raise Unsupported("one actual planning attempt; no retry or reconstructed fallback")
        self.attempted = True
        start = time.perf_counter()
        row = {"phase":"ENTER","complete":False,"policy":self.policy,
            "past_read_attempts":0,"past_read_returns":0,"bank_read_attempts":0,"bank_read_returns":0,
            "native_runner_calls":0,"native_completed_work":None,"full_setup_value":None,
            "model_calls":0,"current_future_reads":0,"automatic_retry":False}
        self.records.append(row)
        primary = None
        try:
            self.check_integrity()
            query,storage = build_paid_query(joint,self,row)
            query_id = query.identity()
            plans = full_catalog(query)
            indexed = {p["key"]:p for p in plans}
            row["query_sha256"] = query_id
            row["scope_sha256"] = storage["scope"].identity()
            analysis,law,selected = None,None,None
            native_value = None
            if self.policy == "fixed_direct_copy4":
                selected = indexed["copy_video4"]
                route = "fixed_direct"
                retained = ["copy_video4"]
            else:
                estimator = self._estimator(row)
                law = estimator.condition(query.capture_id,query.features)
                analysis = prefix_bounds(law,plans)
                retained = analysis["retained_keys"]
                if len(retained) == 1:
                    selected = indexed[retained[0]]
                    route = "analytic_direct"
                else:
                    route = "one_native"
                    validate_paid_query(joint,query,storage)
                    group = encode_group(query,law,[indexed[k] for k in retained])
                    row["native_input_sha256"] = group.input_sha256
                    self.runner = CopyStochasticRunner(self.binary,self.native_directory)
                    if self.runner.attempts != 0 or self.runner.records:
                        raise Unsupported("fresh one-call runner")
                    row["native_runner_calls"] = 1
                    raw = self.runner.run(group.raw)
                    result = parse_group(raw,group)
                    self.runner.accept_validation(result)
                    row["native_completed_work"] = result.native_work
                    if (self.runner.attempts != 1 or self.runner.started != 1
                            or self.runner.completed != 1 or len(self.runner.records) != 1):
                        raise Unsupported("exactly one actual native invocation")
                    native_value = select_values([indexed[k] for k in retained],[result])
                    if native_value["setup_fee_ticks"] != FIXED_SETUP_TICKS + result.native_work:
                        raise Unsupported("same declared setup location and actual work price")
                    selected = native_value["selected_plan"]
                    row["native_completed_work"] = result.native_work
            if route != "one_native":
                # Zero refers only to the observed absence of a native invocation.
                # Hashing, bank/proof construction and owner checks still have host cost.
                row["native_completed_work"] = 0
            validate_paid_query(joint,query,storage)
            self.check_integrity()
            if query.identity()!=query_id:
                raise Unsupported("query changed during computation")
            storage_text = storage["storage_proof_json"]
            if len(storage_text.encode()) > MAX_PROOF_BYTES:
                raise Unsupported("whole storage proof must be persisted in the owner")
            work = row["native_completed_work"]
            value = {"schema":SCHEMA,"authority":"DENY_ALL","computation_route":route,
                "policy":self.policy,"planner_identity":self.identity,"query":asdict(query),
                "query_sha256":query_id,"objective_digest":self.objective_digest,
                "selected_key":selected["key"],"selected_plan":selected,
                "feasible_catalog_keys":[p["key"] for p in plans],"retained_keys":retained,
                "storage_scope_sha256":storage["scope"].identity(),
                "storage_proof_sha256":hashlib.sha256(storage_text.encode()).hexdigest(),
                "dominance_record":analysis,
                "law":None if law is None else {"generation":law.generation,
                    "bank_canonical_digest":self.bank_digest,"capture_ids":list(law.capture_ids),
                    "cell":law.cell,"query_capture_excluded":True},
                "native_completed_work":work,"native_successful_calls":int(route=="one_native"),
                "native_evidence":[] if native_value is None else native_value["native_evidence"],
                "setup_fee_ticks":FIXED_SETUP_TICKS+work,
                "catalog_generation_intervals_f64_bits":None if native_value is None
                    else native_value["catalog_generation_intervals_f64_bits"],
                "selected_generation_interval_f64_bits":None if native_value is None
                    else native_value["selected_generation_interval_f64_bits"],
                "estimated_full_catalog_regret_upper_f64_bits":(
                    None if route=="fixed_direct" else bits(outward(Fraction(1,SCALE),True))
                    if route=="analytic_direct" else native_value["estimated_catalog_regret_upper_f64_bits"]),
                "pre_common_outer_h_argument_interval_f64_bits":None if native_value is None
                    else native_value["pre_common_outer_h_argument_interval_f64_bits"],
                "full_setup_ndu_value":None,"true_conditional_model_error_bound":None,
                "failure_continuation_value":None,"optimal_stopping_claim":False,
                "no_native_interval_for_analytically_omitted_plans":True,
                "host_planning_wall_seconds_f64_bits":bits(time.perf_counter()-start),
                "planned_future_native_calls":0,"future_observation_policy":False}
            raw_value = bounded_value(value)
            validate_paid_query(joint,query,storage)
            row.update(phase="COMPLETE",complete=True,route=route,
                value_sha256=hashlib.sha256(raw_value).hexdigest(),value_bytes=len(raw_value),
                storage_proof_bytes=len(storage_text.encode()))
            return {"authority":"DENY_ALL","value_json":raw_value.decode(),
                    "storage_proof_json":storage_text,"value_sha256":row["value_sha256"]}
        except BaseException as error:
            primary = error
            self.poisoned = True
            row.update(phase="FAILED",error_type=type(error).__name__,error=str(error)[:2048],
                total_failed_work_or_value_unknown=True)
            # The enclosing real JointForward.execute must fail the already-admitted
            # batch. This component neither completes/refunds it nor starts a fallback.
            raise
        finally:
            try:
                row["host_total_wall_seconds_f64_bits"] = bits(time.perf_counter()-start)
                if self.runner is not None:
                    row["native_attempts_observed"] = self.runner.attempts
                    row["native_started_observed"] = self.runner.started
                    row["native_completed_observed"] = self.runner.completed
                    row["native_records"] = copy.deepcopy(self.runner.records)
            except BaseException as secondary:
                self.poisoned = True
                row.update(complete=False,phase="FAILED",retention_error_type=type(secondary).__name__)
                if primary is None:
                    raise
