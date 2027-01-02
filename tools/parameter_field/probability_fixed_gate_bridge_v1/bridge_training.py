"""Fresh-reference finite bridge; no fixture, import-time fit or file writes."""
from fractions import Fraction as F
import hashlib
import json
import traceback

from stage1_run_audit import encode


MAX_ROWS = 256
MAX_UPDATES = 32


class Inconclusive(Exception):
    def __init__(self, code, detail):
        super().__init__(code)
        self.code, self.detail = code, detail


def identity(value):
    raw = json.dumps(encode(value), sort_keys=True, separators=(",", ":"),
                     allow_nan=False).encode()
    return hashlib.sha256(raw).hexdigest()


def field_identity(basis_identity, coefficients):
    return identity({"basis_identity": basis_identity, "coefficients": coefficients})


def bind_case(case, modules):
    common, bounds = modules["common"], modules["bounds"]
    work = common.Budget()
    b = bounds.validate_parent(case["initial"], case["delta"], case["storage_bits"], work)
    policy = bounds.progress_policy(len(b[0]), case["delta"], case["retention"],
                                     case["epsilon"], work)
    common.require_binary64(work)
    require = lambda ok, code, detail: bounds.require(ok, work, code, detail)
    require(type(case["name"]) is str and case["name"].replace("_", "").isalnum()
            and len(case["name"]) <= 64, "case_name", "bounded identifier required")
    require(type(case["update_cap"]) is int and 0 <= case["update_cap"] <= MAX_UPDATES,
            "update_cap", "fixed integer cap in 0..32 required")
    require(type(case["reference_work_limit"]) is int and
            1 <= case["reference_work_limit"] <= 2000000,
            "reference_budget", "pinned reference work domain")
    require(type(case["xs"]) is tuple and 1 <= len(case["xs"]) <= MAX_ROWS,
            "row_domain", "global row tuple must contain 1..256 samples")
    n = len(case["xs"])
    for key in ("row_ids", "labels", "weights"):
        require(type(case[key]) is tuple and len(case[key]) == n,
                "row_alignment", "row identities, labels and raw weights must align")
    require(all(type(x) is str and 0 < len(x) <= 64 for x in case["row_ids"])
            and len(set(case["row_ids"])) == n, "row_identity", "unique bounded row ids required")
    require(type(case["shards"]) is tuple and 1 <= len(case["shards"]) <= n,
            "shards", "explicit bounded nonempty shards required")
    flattened = []
    for shard in case["shards"]:
        require(type(shard) is tuple and 1 <= len(shard) <= n,
                "shard_rows", "explicit nonempty index tuples required")
        require(all(type(i) is int and 0 <= i < n for i in shard),
                "shard_index", "bounded exact row indices required")
        flattened.extend(shard)
    require(tuple(flattened) == tuple(range(n)), "shard_coverage",
            "shards must cover canonical row order once, without duplicates")
    k = len(b)
    require(type(case["centers"]) is tuple and len(case["centers"]) == k
            and type(case["centers"][0]) is tuple
            and 1 <= len(case["centers"][0]) <= 32,
            "center_shape", "bounded centers must match basis rows")
    d = len(case["centers"][0])
    require(type(case["masses"]) is tuple and len(case["masses"]) == k,
            "mass_shape", "one mass per basis required")
    for label in case["labels"]:
        require(type(label) is int and 0 <= label < len(b[0]),
                "label_domain", "zero-based exact integer label required")
    def dyadic(value, positive=False, nonnegative=False):
        value = bounds.input_number(value, work, "gaussian_input")
        require(value.denominator & (value.denominator - 1) == 0,
                "gaussian_dyadic", "reference inputs must be exact dyadics")
        require(not positive or value > 0, "gaussian_positive", "strictly positive input required")
        require(not nonnegative or value >= 0, "raw_weight_sign", "nonnegative raw weight required")
    for row in case["centers"] + case["xs"]:
        require(type(row) is tuple and len(row) == d, "input_dimension", "coordinate dimensions differ")
        for value in row:
            dyadic(value)
    for value in case["masses"]:
        dyadic(value, positive=True)
    dyadic(case["width"], positive=True)
    for value in case["weights"]:
        dyadic(value, nonnegative=True)
    weight = work.total(case["weights"])
    basis = {name: case[name] for name in ("centers", "masses", "width")}
    return b, policy, weight, identity(basis), identity(case), work.receipt()


def decode_waterfill(record, common, work):
    return tuple(tuple(common.rational_from_record(
        {"n": value["numerator"], "d": value["denominator"]}, work)
        for value in row) for row in record["probabilities"])


def proposed_saved_step(parent, stats, policy, p, modules, journal, work):
    bounds, common = modules["bounds"], modules["common"]
    a, lower, row_masses = bounds.raw_update_coefficients(
        parent, stats.midpoint_raw, policy.retention, policy.delta, work)
    producer = modules["waterfill"].probability_step(
        parent, stats.midpoint_raw, policy.retention, policy.delta)
    record = modules["waterfill"].to_record(producer)
    check = modules["waterfill_verifier"].verify_step(
        parent, stats.midpoint_raw, policy.retention, policy.delta, record)
    if check.get("verified") is not True:
        raise Inconclusive("inconclusive_waterfill_verification", check)
    candidate = decode_waterfill(record, common, work)
    if candidate != producer["probabilities"]:
        raise RuntimeError("producer and independently verified exact candidate differ")
    saved, gaps, row_checks = [], [], []
    for j, (anchor, proposed, ell, coefficient, mass) in enumerate(
            zip(parent, candidate, lower, a, row_masses)):
        if mass == 0:
            if proposed != anchor or any(x != 0 for x in coefficient):
                raise RuntimeError("zero midpoint row is not the original zero surrogate")
            saved.append(anchor)
            gaps.append(F(0))
            row_checks.append({"status": "zero-midpoint-row-preserved", "row": j,
                               "true_posterior_zero_asserted": False, "inner_gap": F(0)})
            journal.event("zero_midpoint_row_preserved", row=j, parent=encode(anchor),
                          writer_called=False, verifier_called=False)
            continue
        allocation = modules["writer"].quantize_row(
            anchor, proposed, ell, p, coefficients=coefficient,
            delta=policy.delta, retention=policy.retention)
        saved_record = modules["writer"].to_record(allocation)
        checked = modules["writer_verifier"].verify_row(
            anchor, proposed, ell, p, saved_record, coefficients=coefficient,
            delta=policy.delta, retention=policy.retention)
        if checked.get("status") != "verified":
            raise Inconclusive("inconclusive_dyadic_verification", checked)
        actual = tuple(common.rational_from_record(x, work) for x in checked["saved_values"])
        gap = common.rational_from_record(checked["inner_gap"], work)
        if actual != allocation.values:
            raise RuntimeError("saved values differ from independent reconstructed values")
        saved.append(actual)
        gaps.append(gap)
        row_checks.append(checked)
    next_b = tuple(saved)
    bounds.validate_parent(next_b, policy.delta, p, work)
    for row, row_lower in zip(next_b, lower):
        for value, bound in zip(row, row_lower):
            bounds.require(work.compare(value, bound) >= 0, work, "saved_lower",
                           "actual next parent violates the original lower",
                           "arithmetic_invalid")
    progress = bounds.saved_progress(stats, policy, tuple(gaps), work)
    return next_b, progress, {"waterfill": check, "saved_rows": tuple(row_checks)}


def train_case(case, modules, journal, persist_candidate):
    state = {"name": case["name"], "status": "starting", "updates_completed": 0,
             "reference_attempts": 0, "last_fresh_gap": None, "current_candidate": None,
             "stage": "bind", "mean_gap_is_raw_upper_divided_by_global_weight": True,
             "no_actual_log_nll_evaluations": True, "source_authentication_claim": False,
             "model_quality_evaluated": False, "native_pon_eligible": False}
    common, ref, bounds = modules["common"], modules["reference"], modules["bounds"]
    work = None
    try:
        b, policy, weight, basis_id, input_id, binding_budget = bind_case(case, modules)
        state.update(input_identity=input_id, basis_identity=basis_id, global_raw_weight=weight,
                     binding_budget=binding_budget, policy=policy,
                     frozen_update_cap=case["update_cap"])
        current_id = field_identity(basis_id, b)
        stored = persist_candidate(case["name"], 0, basis_id, b)
        if stored["candidate_identity"] != current_id:
            raise RuntimeError("initial persisted candidate identity differs")
        state["current_candidate"] = stored
        journal.event("bridge_case_begin", state=encode(state))
        journal.checkpoint("bridge-case-input-bound")
        for k in range(case["update_cap"] + 1):
            work = common.Budget()
            bounds.validate_parent(b, case["delta"], case["storage_bits"], work)
            state["stage"] = "current_reference"
            state["reference_attempts"] += 1
            field = ref.GaussianField(case["centers"], case["masses"], b, case["width"])
            reference_budget = ref.Budget(limit=case["reference_work_limit"])
            try:
                report = ref.reference_counts(field, case["xs"], case["labels"],
                                               case["weights"], budget=reference_budget)
            finally:
                state["last_reference_budget"] = reference_budget.record()
            if report["total_weight"] != weight:
                raise RuntimeError("reference weight differs from bound global raw weight")
            if weight == 0:
                if report["status"] != "zero_weight" or report["mean"] is not None:
                    raise RuntimeError("zero-weight reference contract differs")
                state.update(status="zero_weight_noop", mean_gap=None, mean_loss=None)
                break
            if report["status"] != "enclosed":
                raise RuntimeError("positive-weight reference did not return enclosed counts")
            boxes = tuple(tuple((box.lo, box.hi) for box in row) for row in report["raw"])
            if any(type(box) is not ref.Bounds for row in report["raw"] for box in row):
                raise RuntimeError("unexpected reference interval type")
            stats = bounds.current_statistics(b, case["delta"], boxes, weight, work)
            state["last_fresh_gap"] = {
                "candidate_identity": current_id, "at_updates_completed": k,
                "statistics": stats, "counts_source": "fresh_pinned_gaussian_reference",
                "input_identity": input_id, "local_shard_means_combined": False}
            state["stage"] = "current_gap"
            decision = bounds.current_decision(stats, policy, work)
            journal.event("fresh_current_gap", decision=decision,
                          current=encode(state["last_fresh_gap"]), numeric_budget=work.receipt())
            journal.checkpoint("bridge-current-gap")
            if decision == "gap_passed":
                state["status"] = decision
                break
            if k == case["update_cap"]:
                state["status"] = "inconclusive_update_cap"
                break
            if decision != "update_required":
                state["status"] = decision
                break
            state["stage"] = "propose_and_save"
            next_b, progress, checked = proposed_saved_step(
                b, stats, policy, case["storage_bits"], modules, journal, work)
            state["last_proposal"] = {
                "parent_identity": current_id, "input_identity": input_id,
                "proposed_identity": field_identity(basis_id, next_b),
                "progress": progress, "verification": checked, "numeric_budget": work.receipt()}
            journal.event("saved_proposal_checked", proposal=encode(state["last_proposal"]))
            journal.checkpoint("bridge-proposal-checked")
            if not progress["accepted"]:
                state["status"] = "inconclusive_inner_gap_or_precision"
                break
            stored = persist_candidate(case["name"], k + 1, basis_id, next_b)
            expected = field_identity(basis_id, next_b)
            if stored["candidate_identity"] != expected:
                raise RuntimeError("next persisted candidate identity differs")
            b, current_id = next_b, expected
            state["current_candidate"] = stored
            state["updates_completed"] = k + 1
            journal.event("bridge_update_committed", candidate=stored, updates_completed=k + 1)
            journal.checkpoint("bridge-update-committed")
        if state["status"] == "starting":
            raise RuntimeError("bridge loop finished without a terminal status")
    except Inconclusive as error:
        state.update(status=error.code, refusal_detail=error.detail)
    except ref.ReferenceRefusal as error:
        state.update(status="inconclusive_reference",
                     refusal={"type": type(error).__name__, "message": str(error)})
    except common.DyadicError as error:
        state.update(status="inconclusive_" + state["stage"],
                     refusal=error.to_record())
    except (modules["waterfill"].WaterfillError,
            modules["waterfill_verifier"].VerificationError) as error:
        state.update(status="inconclusive_exact_update",
                     refusal={"type": type(error).__name__, "message": str(error),
                              "code": getattr(error, "code", None),
                              "category": getattr(error, "category", None),
                              "details": getattr(error, "details", None)})
    except BaseException as error:
        state.update(status="failed_implementation_or_evidence",
                     failure={"type": type(error).__name__, "message": str(error),
                              "traceback": traceback.format_exc()[-16000:]})
    finally:
        if work is not None:
            state["last_numeric_budget"] = work.receipt()
        journal.event("bridge_case_end", state=encode(state))
        journal.checkpoint("bridge-case-end")
    return state

