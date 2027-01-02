"""One paid selection, using caller-executed native groups and original strict parsing."""
import copy
from dataclasses import asdict
import hashlib
import time

from shared_capture_conditional_selector_v1.conditional_values import parse_group, select_values
from shared_capture_conditional_selector_v1.portfolio_catalog import PaidQuery, PRICE_SPEC
from shared_capture_conditional_selector_v1.return_contract import FEATURE_SPEC, canonical, digest, sha
from .future_bank import require, tick
from .future_catalog import PROFILE_SPEC, catalog, catalog_identity
from .future_contract import SCORE_SPEC
from .future_graph import encode_group
from .future_law import FutureCellEstimator
from .future_native_contract import validate_descriptor, validate_execution_receipt

VALUE_SCHEMA = "hepta.future-portfolio-value.v1"


def execution_generation(model_generation, source_generation, catalog_digest=None):
    sha(model_generation, "unchanged learned model family")
    sha(source_generation, "new future-task executable source")
    catalog_digest = catalog_identity() if catalog_digest is None else catalog_digest
    sha(catalog_digest, "same new physical catalog")
    return digest(dict(schema="hepta.paired-future-execution-generation.v1",
        original_decoder_family=model_generation, new_source_generation=source_generation,
        portfolio_catalog_digest=catalog_digest, weights_changed=False,
        image_target_frame=4, video_target_frames=[4, 5, 6, 7]))


def objective_manifest(estimator, source_generation, native_descriptor):
    require(type(estimator) is FutureCellEstimator, "new complete paired estimator")
    sha(source_generation, "complete new source generation")
    native = validate_descriptor(native_descriptor)
    tick(estimator.work, "catalog_builds")
    catalog_digest = catalog_identity()
    return dict(schema="hepta.paired-future-plan-objective.v1",
        model_family_generation=estimator.model_family_generation,
        bank_canonical_digest=estimator.bank_sha256,
        collector_source_freeze_sha256=estimator.collector_sha256,
        scorer_source_freeze_sha256=estimator.scorer_sha256,
        contract_source_sha256=estimator.contract_source_sha256,
        selector_source_generation=source_generation, feature_schema=FEATURE_SPEC,
        score_rule=SCORE_SPEC, prices=PRICE_SPEC, dynamics=PROFILE_SPEC, native=native,
        hard_owner_operations=32, maximum_native_groups=6,
        filtration="fixed past feature cell; whole-capture self-exclusion; no prefix reconditioning",
        scope="all feasible plans in the new 27-member empirical paired-future catalog",
        catalog_identity=catalog_digest,
        execution_generation=execution_generation(
            estimator.model_family_generation, source_generation, catalog_digest))


class FutureSelector:
    """No subprocess, raw-pixel, tensor, owner, or binary access in this class."""
    def __init__(self, estimator, source_generation, native_descriptor):
        self.objective = objective_manifest(estimator, source_generation, native_descriptor)
        self.objective_digest = digest(self.objective)
        self.estimator, self.source_generation = estimator, source_generation
        self.native_descriptor = copy.deepcopy(self.objective["native"])
        self.phase, self.groups, self.values = "NEW", (), []
        self.trace, self.receipts = [], []
        self.started, self.query, self.query_identity = None, None, None
        self.law, self.plans = None, None

    def _poison(self, phase, error):
        self.phase = "POISONED"
        self.trace.append(dict(phase="FAILED", operation=phase,
            error_type=type(error).__name__, error=str(error)[:1024],
            verified_completed_native_work=sum(v.native_work for v in self.values),
            failed_or_unreported_native_work=None,
            wall_seconds=None if self.started is None else time.perf_counter()-self.started))
        # The external driver retains originals and unknown failed work; no retry is allowed.

    def prepare(self, query):
        try:
            require(self.phase == "NEW", "one paid preparation attempt")
            self.started, self.phase = time.perf_counter(), "PREPARING"
            require(type(query) is PaidQuery, "strict paid query")
            query.__post_init__()
            self.query, self.query_identity = query, query.identity()
            self.trace.append(dict(phase="ENTER", query=self.query_identity))
            require(query.objective_digest == self.objective_digest and
                    query.model_family_generation == self.estimator.model_family_generation and
                    digest(self.objective) == self.objective_digest and
                    self.estimator.bank_sha256 == self.objective["bank_canonical_digest"],
                    "new paired objective and model identity")
            self.law = self.estimator.condition(query)
            tick(self.estimator.work, "catalog_builds")
            self.plans = catalog(query)
            count = (len(self.plans)+4)//5
            self.groups = tuple(encode_group(query, self.law, self.plans[5*i:5*(i+1)],
                source_generation=self.source_generation, group_index=i, group_count=count)
                for i in range(count))
            require(query.identity() == self.query_identity, "query stable during preparation")
            self.phase = "PREPARED"
            self.trace.append(dict(phase="PREPARED", groups=count,
                group_inputs=[g.input_sha256 for g in self.groups]))
            return self.groups
        except BaseException as error:
            self._poison("prepare", error)
            raise

    def accept_group(self, index, raw, execution_receipt):
        record = dict(phase="GROUP_ATTEMPT", index=index if type(index) is int else None,
                      verified_native_work=None, receipt_validated=False)
        self.trace.append(record)
        try:
            require(self.phase == "PREPARED" and type(index) is int and
                    index == len(self.values) and index < len(self.groups),
                    "all groups in order, exactly once")
            require(self.query.identity() == self.query_identity, "query still unchanged")
            require(type(raw) is bytes and 0 < len(raw) <= 8_388_608, "bounded original native output")
            record["output_sha256"] = hashlib.sha256(raw).hexdigest()
            require(type(execution_receipt) is dict, "actual external execution receipt")
            receipt_raw = canonical(execution_receipt)
            require(len(receipt_raw) <= 65536, "bounded execution receipt")
            record["receipt_sha256"] = hashlib.sha256(receipt_raw).hexdigest()
            record["claimed_native_work"] = execution_receipt.get("native_completed_work")
            self.receipts.append(copy.deepcopy(execution_receipt))
            parsed = parse_group(raw, self.groups[index])
            valid = validate_execution_receipt(execution_receipt, self.native_descriptor,
                self.source_generation, self.query_identity, index, len(self.groups), parsed)
            self.values.append(parsed)
            record.update(phase="GROUP_ACCEPTED", verified_native_work=parsed.native_work,
                          receipt_validated=True, receipt_sha256=digest(valid))
            return parsed
        except BaseException as error:
            self._poison("accept_group", error)
            raise

    def fail_group(self, index, execution_receipt):
        """Record an externally failed attempt; every subsequent operation refuses."""
        try:
            require(self.phase == "PREPARED" and type(index) is int and
                    index == len(self.values) and index < len(self.groups),
                    "external failure is the current single native attempt")
            require(type(execution_receipt) is dict and len(canonical(execution_receipt)) <= 65536,
                    "bounded original failed-process metadata")
            self.receipts.append(copy.deepcopy(execution_receipt))
            self.trace.append(dict(phase="EXTERNAL_NATIVE_FAILURE", index=index,
                receipt_sha256=digest(execution_receipt), failed_native_work=None,
                original_receipt_retained_by_driver=True))
            raise RuntimeError("native group failed; whole paid selection is poisoned")
        except BaseException as error:
            self._poison("fail_group", error)
            raise

    def finish(self):
        try:
            require(self.phase == "PREPARED" and len(self.values) == len(self.groups)
                    and len(self.groups) >= 1, "every feasible plan group was accepted")
            require(self.query.identity() == self.query_identity and
                    digest(self.objective) == self.objective_digest,
                    "query and complete objective remain fixed")
            value = select_values(self.plans, tuple(self.values))
            value.update(schema=VALUE_SCHEMA, query=asdict(self.query),
                query_sha256=self.query_identity, law=self.law.report(),
                objective_digest=self.objective_digest,
                feasible_catalog_keys=[p["key"] for p in self.plans],
                execution_generation=self.objective["execution_generation"],
                catalog_pruned_for_dominance=False, maximum_native_groups=6,
                image_is_future_prediction=True, persistence_future_loss_assumed_zero=False,
                no_intermediate_external_observation=True,
                generated_prefix_reconditioning=False, planned_future_native_calls=0,
                original_model_calls_by_selector=0,
                current_request_raw_future_pixels_read_by_selector=0,
                original_train_label_bank_is_read=True,
                query_capture_excluded_from_value_estimation=True,
                native_receipt_digests=[digest(r) for r in self.receipts],
                native_descriptor=copy.deepcopy(self.native_descriptor),
                metadata_does_not_authenticate_execution=True,
                selection_stage_wall_seconds=time.perf_counter()-self.started,
                stage_wall_includes_external_native_wait=True,
                full_setup_ndu_value=None, full_setup_inverse_executed=False,
                owner_commit_eligible=False)
            require(len(canonical(value)) <= 65536, "bounded durable advisory value")
            self.phase = "FINISHED"
            self.trace.append(dict(phase="COMPLETE", value_sha256=digest(value)))
            return copy.deepcopy(value)
        except BaseException as error:
            self._poison("finish", error)
            raise
