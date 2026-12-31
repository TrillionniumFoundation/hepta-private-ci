"""Qualification-only injection after real setup admission; never a deployed selector."""
from dataclasses import asdict
from pathlib import Path
from shared_capture_three_setup_compute_v1.paid_query import build,validate
from shared_capture_three_setup_compute_v1.three_contract import catalog,FIXED_SETUP_TICKS
from shared_capture_three_setup_compute_v1.three_graph import encode_group
from shared_capture_conditional_selector_v1.conditional_values import parse_group
from shared_capture_copy_catalog_v1.copy_native import CopyStochasticRunner
from .tq_io import write,deep

class FaultPlanner:
    def __init__(self,wrapped,mode,directory):
        if mode not in ("malformed_native","post_w_persistence"):raise ValueError("two fixed native faults")
        self.wrapped,self.mode,self.directory=wrapped,mode,Path(directory)
        self.attempted=False;self.poisoned=False;self.runner=None;self.records=[]
        self.fixture=None
    def __getattr__(self,name):return getattr(self.wrapped,name)
    def choose(self,joint):
        if self.attempted or self.poisoned:raise ValueError("injected attempt cannot retry")
        self.attempted=True
        row=dict(phase="ENTER",complete=False,injected_qualification_path=True,mode=self.mode,
            setup_owner_operation_already_reserved=None,flat_setup_fee_incurred_ticks=None,
            past_read_attempts=0,past_read_returns=0,bank_read_attempts=0,bank_read_returns=0,
            scope_validation_blocks_completed=0,completed_scope_block_host_ns=0,past_host_ns=0,
            native_completed_work=None,native_runner_calls=0,failed_total_fee_ticks=None,
            complete_measured_failure_cost_ticks=None,automatic_retry=False)
        self.records.append(row);primary=None
        try:
            self.wrapped.check_integrity()
            query,storage=build(joint,self,row)
            estimator=self.wrapped._estimator(row)
            law=estimator.condition(query.capture_id,query.features)
            plans=[p for p in catalog(query) if p["image_mode"]=="copy"]
            group=encode_group(query,law,plans)
            validate(joint,query,storage,row)
            self.fixture=dict(query=asdict(query),keys=[p["key"] for p in plans],
                input_sha256=group.input_sha256,storage_proof_json=storage["storage_proof_json"],
                mode=self.mode,actual_algorithm_branch_coverage=False)
            write(self.directory/"FAULT_QUERY.json",self.fixture)
            self.runner=CopyStochasticRunner(self.wrapped.binary,self.wrapped.native_directory)
            row["native_runner_calls"]=1
            raw=self.runner.run(b"HEPTA_THREE_QUALIFICATION_INVALID\n" if self.mode=="malformed_native" else group.raw)
            if self.mode=="malformed_native":raise AssertionError("malformed native unexpectedly returned zero")
            parsed=parse_group(raw,group);row["native_completed_work"]=parsed.native_work
            self.runner.accept_validation(parsed)
            row.update(native_validation_persisted=True,failed_total_fee_ticks=FIXED_SETUP_TICKS+parsed.native_work)
            # This is a declared persistence-layer fault after the real W has been
            # parsed and its validation file persisted. No IO error is fabricated as observed.
            raise OSError("injected post-W pre-controller-persistence failure")
        except BaseException as error:
            primary=error;self.poisoned=True
            row.update(phase="FAILED",error_type=type(error).__name__,error=str(error)[:2048],
                failed_total_fee_ticks=None if row["native_completed_work"] is None else FIXED_SETUP_TICKS+row["native_completed_work"])
            raise
        finally:
            try:
                row["native_records"]=[] if self.runner is None else deep(self.runner.records)
                row["native_attempts_observed"]=0 if self.runner is None else self.runner.attempts
                row["native_started_observed"]=0 if self.runner is None else self.runner.started
                row["native_completed_observed"]=0 if self.runner is None else self.runner.completed
                write(self.directory/"FAULT_PLANNING_RECORD.json",row)
            except BaseException as secondary:
                row["retention_error"]=type(secondary).__name__
                if primary is None:raise
