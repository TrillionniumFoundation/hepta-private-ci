"""Paid content-dependent estimation using the unchanged Decimal reference."""
from dataclasses import asdict
from decimal import Decimal, localcontext
from fractions import Fraction
import hashlib
import struct
import time

from shared_capture_conditional_selector_v1.conditional_law import EmpiricalCellEstimator, SCALE
from shared_capture_conditional_selector_v1.portfolio_catalog import catalog
from shared_capture_conditional_selector_v1.return_contract import canonical, digest
from shared_capture_conditional_selector_v1.selector_factory import strict_bank, CONTRACT_SHA
from shared_capture_conditional_selector_qualification_v1 import qualification_reference as reference
from shared_capture_conditional_selector_qualification_v1.qualification_io import write
from shared_capture_critic_contract_v1.artifact_contract import target_for
from shared_capture_critic_contract_v1.query_contract import CriticResponse, PlanPrediction, unpack_paid

from response_contract import COST_RULE, chosen, validate_value


class DecimalPredictor:
    def __init__(self, version, bank_path, directory):
        self.version, self.bank_path, self.directory = version, bank_path, directory
        self.attempted = False
        self.history = []

    def predict(self, query, batch_id):
        if self.attempted:
            raise ValueError("one paid empirical prediction; no retry")
        self.attempted = True
        started = time.perf_counter()
        roots, offsets = [], {}
        row = dict(completed=False, native_calls=0, neural_calls=0,
                   completed_roots=0, residual_evaluations=None, automatic_retry=False)
        self.history.append(row)
        try:
            path = self.bank_path
            if path.is_symlink() or not path.is_file():
                raise ValueError("regular bound train bank")
            before = path.stat()
            raw = path.read_bytes()
            after = path.stat()
            if any(getattr(before, k) != getattr(after, k)
                   for k in ("st_dev", "st_ino", "st_size", "st_mtime_ns")):
                raise ValueError("bank changed during paid read")
            version = self.version
            version.bank.verify_supplied_bytes(raw)
            bank = strict_bank(raw)
            estimator = EmpiricalCellEstimator(bank, version.bank.model_generation,
                version.bank.collector_source_sha256, version.bank.scorer_source_sha256, CONTRACT_SHA)
            paid = unpack_paid(query.paid_query_json)
            law = estimator.condition(paid.capture_id, paid.features)
            plans = catalog(paid)
            values = {}
            with localcontext() as context:
                context.prec = 90
                for plan in plans:
                    first = len(roots)
                    rates = [s["fee_rate_ticks"] for s in plan["steps"]]
                    if rates != reference.independent_rates(plan["image"], plan["video"]):
                        raise ValueError("generation charges differ from frozen reference")
                    terminals = [Fraction(t, SCALE) for t in law.terminal_ticks(plan["image"], plan["video"])]
                    values[plan["key"]] = str(reference.fixed_value(terminals, rates, roots))
                    if len(roots) != first + 8 or len(roots) > 80:
                        raise ValueError("bounded eight-stage reference evaluation")
                    offsets[plan["key"]] = [first, len(roots)]
            response = CriticResponse(query.identity(), version.predictor_generation(),
                target_for(version.task, version.bank).identity(),
                tuple(PlanPrediction(p["key"], struct.pack(">d", float(values[p["key"]])).hex())
                      for p in plans))
            key = chosen(response)
            # Reserve the one fixed-iteration setup root in its own price before
            # solving it; this avoids a self-referential adaptive work charge.
            fee = (COST_RULE["fixed_ticks"] + (len(roots)+1)*283
                   + COST_RULE["setup_and_decision_owner_operations"]*COST_RULE["owner_operation_ticks"])
            with localcontext() as context:
                context.prec = 90
                full = reference.inverse(Decimal(values[key])-reference.dec(Fraction(fee, SCALE)), roots)
            # Each successfully completed original inverse calls residual twice
            # for its bracket, 280 times in bisection, once for the residual check.
            evaluations = sum(r["iterations"] + 3 for r in roots)
            trace = dict(schema="hepta.live-content-decimal-roots.v1", query=query.identity(),
                precision=90, roots=roots, plan_root_offsets=offsets,
                decimal_values=values, full_setup_ndu_value=str(full), setup_fee_ticks=fee,
                setup_root_index=len(roots)-1, native_calls=0, directed_rounding_proof=False)
            pin = write(self.directory / "DECIMAL_ROOTS.json", trace)
            fee = (COST_RULE["fixed_ticks"] + evaluations
                   + COST_RULE["setup_and_decision_owner_operations"] * COST_RULE["owner_operation_ticks"])
            value = dict(schema="hepta.content-empirical-value.v1", authority="DENY_ALL",
                version_digest=version.identity(), admitted_batch_id=batch_id,
                query=asdict(query), response=asdict(response), selected_key=key,
                selected_plan=next(p for p in plans if p["key"] == key),
                decimal_values=values, law=law.report(),
                numerical=dict(precision=90, completed_roots=len(roots),
                    residual_evaluations=evaluations, maximum_residual=str(max(Decimal(r["residual"]) for r in roots)),
                    roots_artifact=pin, termination_residual_tolerance=str(reference.ROOT_TOL)),
                setup_fee_ticks=fee, setup_cost_rule=dict(COST_RULE), native_calls=0,
                true_conditional_error_bound=None, numerical_certified_interval=None,
                full_setup_ndu_value=str(full), generated_prefix_conditioning=False,
                pending_survival_observation=False,
                no_new_content_observation_after_initial_query=True)
            validate_value(version, value)
            if len(canonical(value)) > 65536:
                raise ValueError("bounded durable prediction")
            row.update(completed=True, completed_roots=len(roots), residual_evaluations=evaluations,
                       bank_bytes_read=len(raw), bank_raw_sha256=hashlib.sha256(raw).hexdigest(),
                       query_digest=query.identity(), value_digest=digest(value), setup_fee_ticks=fee)
            return value
        except BaseException as error:
            row.update(error_type=type(error).__name__, error=str(error)[:1024],
                       completed_roots=len(roots), incomplete_work_unknown=True)
            raise
        finally:
            row["host_seconds"] = time.perf_counter() - started

