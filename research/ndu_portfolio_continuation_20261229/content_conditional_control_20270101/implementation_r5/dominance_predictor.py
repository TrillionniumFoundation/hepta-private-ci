"""One paid exact-dominance selection and nine-root evaluation; no fallback scan."""
from dataclasses import asdict
import hashlib
import time

from shared_capture_conditional_selector_v1.conditional_law import EmpiricalCellEstimator
from shared_capture_conditional_selector_v1.return_contract import canonical, digest
from shared_capture_conditional_selector_v1.selector_factory import strict_bank, CONTRACT_SHA
from shared_capture_conditional_selector_qualification_v1.qualification_io import write
from shared_capture_critic_contract_v1.artifact_contract import target_for
from shared_capture_critic_contract_v1.query_contract import unpack_paid
from evaluation import evaluate
from law_witness import create_witness
from response_contract import COST_RULE, DominanceResponse, MAX_VALUE_BYTES, validate_value


class DominancePredictor:
    def __init__(self, version, bank_path, directory):
        self.version, self.bank_path, self.directory = version, bank_path, directory
        self.attempted = False
        self.history = []

    def predict(self, query, batch_id):
        if self.attempted:
            raise ValueError("one paid dominance prediction; no retry or full-scan fallback")
        self.attempted = True
        started = time.perf_counter()
        row = dict(completed=False, native_calls=0, neural_calls=0, completed_roots=0,
                   residual_evaluations=0, automatic_retry=False, full_scan_fallback=False,
                   evaluation_started=False, returned_evaluation=False,
                   bank_read_attempts=0, bank_read_completed=False, bank_snapshot_stable=False,
                   bank_bytes_read=None, bank_raw_sha256=None)
        self.history.append(row)
        try:
            path = self.bank_path
            if path.is_symlink() or not path.is_file():
                raise ValueError("regular bound train bank")
            before = path.stat()
            row["bank_read_attempts"] = 1
            read_started = time.perf_counter()
            try:
                raw = path.read_bytes()
            finally:
                row["bank_file_read_host_seconds"] = time.perf_counter()-read_started
            row.update(bank_read_completed=True, bank_bytes_read=len(raw),
                       bank_raw_sha256=hashlib.sha256(raw).hexdigest())
            after = path.stat()
            if any(getattr(before, k) != getattr(after, k)
                   for k in ("st_dev", "st_ino", "st_size", "st_mtime_ns")):
                raise ValueError("bank changed during paid read")
            row["bank_snapshot_stable"] = True
            version = self.version
            # Authentication covers the entire 21-row bank before any atom is selected.
            verified = version.bank.verify_supplied_bytes(raw)
            row["full_bank_validation"] = verified
            bank = strict_bank(raw)
            estimator = EmpiricalCellEstimator(bank, version.bank.model_generation,
                version.bank.collector_source_sha256, version.bank.scorer_source_sha256, CONTRACT_SHA)
            paid = unpack_paid(query.paid_query_json)
            law = estimator.condition(paid.capture_id, paid.features)
            witness = create_witness(version, paid, law, estimator.rows)
            row["witness_digest"] = digest(witness)
            row.update(evaluation_started=True, completed_roots=None, residual_evaluations=None)
            evaluation = evaluate(paid, law, version.source_generation,
                                  version.bank.bank_raw_sha256, query.identity())
            row.update(returned_evaluation=True, completed_roots=evaluation["numerical"]["completed_roots"],
                       residual_evaluations=evaluation["numerical"]["residual_evaluations"])
            evaluation_pin = write(self.directory/"DOMINANCE_EVALUATION.json", evaluation)
            response = DominanceResponse(query.identity(), version.predictor_generation(),
                target_for(version.task, version.bank).identity(), digest(witness), digest(evaluation))
            value = dict(schema="hepta.content-dominance-value.v1", authority="DENY_ALL",
                version_digest=version.identity(), admitted_batch_id=batch_id,
                query=asdict(query), response=asdict(response), law_witness=witness,
                evaluation=evaluation, setup_cost_rule=dict(COST_RULE),
                uncomputed_plan_values_omitted=True, generated_prefix_conditioning=False,
                pending_survival_observation=False, no_new_content_observation_after_initial_query=True,
                **{k:evaluation[k] for k in ("selected_key", "selected_plan", "law", "setup_fee_ticks",
                                           "selected_generation_value", "full_setup_ndu_value")})
            validate_value(version, value)
            if len(canonical(value)) > MAX_VALUE_BYTES:
                raise ValueError("bounded durable dominance response")
            row.update(completed=True, query_digest=query.identity(), value_digest=digest(value),
                       setup_fee_ticks=value["setup_fee_ticks"], evaluation_artifact=evaluation_pin)
            return value
        except BaseException as error:
            row.update(error_type=type(error).__name__, error=str(error)[:1024],
                       incomplete_work_unknown=bool(row["evaluation_started"] and not row["returned_evaluation"]))
            raise
        finally:
            row["host_seconds"] = time.perf_counter()-started
