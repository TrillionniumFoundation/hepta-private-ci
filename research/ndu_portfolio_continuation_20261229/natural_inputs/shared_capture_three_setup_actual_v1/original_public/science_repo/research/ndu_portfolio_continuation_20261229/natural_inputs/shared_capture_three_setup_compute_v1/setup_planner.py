"""One computation decision while the real controller setup is pending."""
from dataclasses import asdict
import copy
from fractions import Fraction
import hashlib
from pathlib import Path
import time
from shared_capture_conditional_selector_v1.conditional_law import EmpiricalCellEstimator
from shared_capture_conditional_selector_v1.conditional_values import parse_group,bits,outward
from shared_capture_copy_catalog_v1.copy_factory import strict_bank,CONTRACT_SHA
from shared_capture_copy_catalog_v1.copy_native import CopyStochasticRunner
from .three_contract import (VALUE_SCHEMA,POLICIES,SCALE,FIXED_SETUP_TICKS,
    MAX_PROOF_BYTES,MAX_VALUE_BYTES,Unsupported,catalog,catalog_identity,canonical,digest,sha,CONTROL_PROFILE)
from .identity import source_identity,objective
from .paid_query import build,validate
from .prefix_bounds import prefix_bounds
from .three_graph import encode_group
from .value_state import read_value
from .native_value import choose as native_choose
from .host_events import call

class SetupPlanner:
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
        self.objective = objective(model_family_generation,bank_canonical_digest)
        self.objective_digest = digest(self.objective)
        self.identity = digest({"schema":"hepta.copy-three-setup-planner.v1",
            "objective_digest":self.objective_digest,"policy":policy,"capture_id":capture_id,
            "past_sha256":past_sha256,"bank_pin":self.bank_pin})
        self.attempted,self.poisoned,self.runner = False,False,None
        self.records = []

    def check_integrity(self):
        current = objective(self.model_family_generation,self.bank_digest)
        identity = digest({"schema":"hepta.copy-three-setup-planner.v1",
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

    def choose(self,joint):
        if self.attempted or self.poisoned:
            raise Unsupported("one paid attempt; no retry or fallback after any failure")
        self.attempted=True
        started=time.perf_counter();primary=None
        row=dict(phase="ENTER",complete=False,policy=self.policy,
            setup_owner_operation_already_reserved=None,flat_setup_fee_incurred_ticks=None,
            past_read_attempts=0,past_read_returns=0,bank_read_attempts=0,bank_read_returns=0,
            scope_validation_blocks_completed=0,completed_scope_block_host_ns=0,past_host_ns=0,native_runner_calls=0,
            native_completed_work=None,failed_total_fee_ticks=None,
            model_calls=0,current_future_reads=0,automatic_retry=False,host_events=[])
        self.records.append(row)
        try:
            call(row,"bound-action-source",self.check_integrity)
            query,storage=call(row,"actual-paid-query-and-storage",build,joint,self,row)
            query_id=query.identity()
            plans=call(row,"complete-three-member-catalog",catalog,query)
            indexed={p["key"]:p for p in plans}
            row.update(query_sha256=query_id,scope_sha256=storage["scope"].identity())
            analysis=law=actual=None
            if self.policy==POLICIES[0]:
                route="fixed_direct";retained=["copy_video4"];selected=indexed[retained[0]]
            else:
                estimator=call(row,"paid-bank-read-and-validation",self._estimator,row)
                law=call(row,"paid-cell-law",estimator.condition,query.capture_id,query.features)
                analysis=call(row,"full-support-Fraction-proof",prefix_bounds,law,plans)
                retained=analysis["retained_keys"]
                if len(retained)==1:
                    route="analytic_direct";selected=indexed[retained[0]]
                else:
                    route="one_native"
                    call(row,"pre-native-owner-recheck",validate,joint,query,storage,row)
                    group=call(row,"paid-native-graph",encode_group,query,law,[indexed[k] for k in retained])
                    row["native_input_sha256"]=group.input_sha256
                    self.runner=call(row,"native-binary-and-new-directory",CopyStochasticRunner,
                                     self.binary,self.native_directory)
                    if self.runner.attempts or self.runner.records:raise Unsupported("fresh runner")
                    row["native_runner_calls"]=1
                    raw=call(row,"one-actual-native-call",self.runner.run,group.raw)
                    result=call(row,"whole-native-result-validation",parse_group,raw,group)
                    row["native_completed_work"]=result.native_work
                    call(row,"persist-native-validation",self.runner.accept_validation,result)
                    if (self.runner.attempts,self.runner.started,self.runner.completed,len(self.runner.records))!=(1,1,1,1):
                        raise Unsupported("one actual successful invocation")
                    actual=call(row,"retained-native-choice",native_choose,[indexed[k] for k in retained],result)
                    selected=actual["selected_plan"]
            if route!="one_native":row["native_completed_work"]=0
            call(row,"post-computation-owner-recheck",validate,joint,query,storage,row)
            call(row,"post-computation-source",self.check_integrity)
            if query.identity()!=query_id:raise Unsupported("query changed during computation")
            proof=storage["storage_proof_json"]
            if len(proof.encode())>MAX_PROOF_BYTES:raise Unsupported("complete on-ledger proof")
            work=row["native_completed_work"]
            value=dict(schema=VALUE_SCHEMA,authority="DENY_ALL",control_profile=CONTROL_PROFILE,
                source_generation=source_identity(),policy=self.policy,planner_identity=self.identity,
                query=asdict(query),query_sha256=query_id,objective_digest=self.objective_digest,
                selected_key=selected["key"],selected_plan=selected,catalog_identity=catalog_identity(),
                retained_keys=retained,dominance_record=analysis,
                law=None if law is None else dict(generation=law.generation,bank_canonical_digest=self.bank_digest,
                    capture_ids=list(law.capture_ids),cell=law.cell,query_capture_excluded=True),
                native_completed_work=work,native_successful_calls=int(route=="one_native"),
                native_evidence=[] if actual is None else actual["native_evidence"],
                setup_fee_ticks=FIXED_SETUP_TICKS+work,
                catalog_generation_intervals_f64_bits=None if actual is None else actual["catalog_generation_intervals_f64_bits"],
                selected_generation_interval_f64_bits=None if actual is None else actual["selected_generation_interval_f64_bits"],
                estimated_full_catalog_regret_upper_f64_bits=(
                    None if route=="fixed_direct" else bits(outward(Fraction(1,SCALE),True))
                    if route=="analytic_direct" else actual["estimated_full_catalog_regret_upper_f64_bits"]),
                pre_declared_setup_h_argument_interval_f64_bits=None if actual is None else actual["pre_declared_setup_h_argument_interval_f64_bits"],
                full_setup_ndu_value=None,complete_host_cost_ticks=None,net_value_in_measured_cost_units=None,
                host_price_semantics="declared-flat-1000000-not-measured-CPU-cost",true_conditional_model_error_bound=None,
                failure_continuation_value=None,optimal_stopping_claim=False,
                host_planning_wall_seconds_f64_bits=bits(time.perf_counter()-started),
                storage_scope_digest=storage["scope"].identity(),
                storage_proof_digest=hashlib.sha256(proof.encode()).hexdigest(),route=route)
            raw=call(row,"value-canonical-encoding",canonical,value)
            if len(raw)>MAX_VALUE_BYTES:raise Unsupported("new value structural bound")
            call(row,"new-value-validation",read_value,raw.decode())
            call(row,"pre-commit-owner-recheck",validate,joint,query,storage,row)
            row.update(phase="RETURN",complete=True,route=route,value_bytes=len(raw),
                proof_bytes=len(proof.encode()),setup_fee_ticks=FIXED_SETUP_TICKS+work)
            return dict(value_json=raw.decode(),value_digest=hashlib.sha256(raw).hexdigest(),
                storage_proof_json=proof,storage_proof_digest=value["storage_proof_digest"],
                setup_fee_ticks=value["setup_fee_ticks"],authority="DENY_ALL")
        except BaseException as error:
            primary=error;self.poisoned=True
            work=row["native_completed_work"]
            row.update(phase="FAILED",complete=False,error_type=type(error).__name__,error=str(error)[:2048],
                failed_total_fee_ticks=None if work is None or row["flat_setup_fee_incurred_ticks"] is None else FIXED_SETUP_TICKS+work,
                unknown_failed_native_cost_is_not_zero=work is None)
            raise
        finally:
            try:
                row["inclusive_setup_choice_wall_seconds_f64_bits"]=bits(time.perf_counter()-started)
                if self.runner is not None:
                    row.update(native_attempts_observed=self.runner.attempts,
                        native_started_observed=self.runner.started,native_completed_observed=self.runner.completed,
                        native_records=copy.deepcopy(self.runner.records))
            except BaseException as secondary:
                self.poisoned=True;row.update(complete=False,retention_error_type=type(secondary).__name__)
                if primary is None:raise
