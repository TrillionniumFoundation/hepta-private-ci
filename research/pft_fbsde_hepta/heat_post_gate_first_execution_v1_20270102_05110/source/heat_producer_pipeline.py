"""Byte-bound producer route. Scientific acceptance belongs to an independent reader."""
import hashlib
import json

from .heat_contract_types import PosteriorBackend
from .heat_contract_decode import decode_update_task
from .heat_gate_reference_codec import decode_gate_reference
from .heat_word_posterior import produce_raw_counts as downward_counts, serialize_counts
from .heat_exact_posterior import produce_raw_counts as exact_counts
from .heat_binary_update import propose_rows, serialize_candidate, saved_count_gap
from .heat_precision_plan import assess_reference_precision
from .heat_integer_budget import ArithmeticRefusal


def produce_update(task_bytes, model_bytes, dataset_bytes, gate_bytes):
    """Fresh parent counts -> actual candidate bytes; never caches across requests."""
    completed, stage = [], "decode_task"
    task = None
    try:
        task = decode_update_task(task_bytes, model_bytes, dataset_bytes)
        stage = "decode_gate_reference"
        gates = decode_gate_reference(gate_bytes, task)
        charged = 0

        def remaining():
            value = task.limits.core_work_units - charged
            if value <= 0:
                raise ArithmeticRefusal("pipeline_budget_exhausted", stage + " blocked")
            return value

        stage = "produce_raw_counts"
        count_method = (downward_counts if task.backend.name is PosteriorBackend.DOWNWARD_DYADIC
                        else exact_counts)
        counts = count_method(task, gates, work_limit=remaining())
        charged += counts.accounting["charged_units"]
        completed.append({"stage": stage, "accounting": counts.accounting, "result": counts})
        stage = "serialize_counts"
        count_bytes = serialize_counts(counts, task.limits.document_bytes)
        completed.append({"stage": stage, "bytes": count_bytes})

        stage = "propose_rows"
        proposal = propose_rows(task, counts, work_limit=remaining())
        charged += proposal.accounting["charged_units"]
        completed.append({"stage": stage, "accounting": proposal.accounting, "result": proposal})
        stage = "serialize_candidate"
        candidate = serialize_candidate(task, model_bytes, proposal)
        completed.append({"stage": stage, "bytes": candidate.payload})

        stage = "saved_count_gap"
        gap = saved_count_gap(task, counts, work_limit=remaining())
        charged += gap["accounting"]["charged_units"]
        completed.append({"stage": stage, "accounting": gap["accounting"], "result": gap})
        stage = "reference_precision_assessment"
        plan = assess_reference_precision(task, work_limit=remaining())
        charged += plan["accounting"]["charged_units"]
        completed.append({"stage": stage, "accounting": plan["accounting"], "result": plan})
        return {
            "schema": "hepta.heat-dyadic-update-producer-bundle.v1",
            "task_sha256": task.artifact_sha256,
            "parent_sha256": task.model.artifact_sha256,
            "basis_sha256": task.model.basis_sha256,
            "dataset_sha256": task.dataset.artifact_sha256,
            "gate_table_sha256": gates.binding.gate_table_sha256,
            "count_artifact_sha256": hashlib.sha256(count_bytes).hexdigest(),
            "count_artifact_utf8": count_bytes.decode("utf-8"),
            "candidate_sha256": candidate.candidate_sha256,
            "candidate_artifact_utf8": candidate.payload.decode("utf-8"),
            "row_proposal": {
                "readout": [[str(x) for x in row] for row in proposal.readout],
                "rows": list(proposal.rows), "accounting": proposal.accounting,
            },
            "saved_count_gap": gap,
            "reference_precision_assessment": plan,
            "aggregate_charged_core_units": charged,
            "aggregate_core_unit_limit": task.limits.core_work_units,
            "scientific_state": "candidate_produced_unverified",
            "reference_nll_acceptance": "not_evaluated",
            "ideal_heat_acceptance": "inconclusive_source_not_verified",
            "gate_tv_declarations_trusted": False,
            "quality_state": "not_evaluated", "consumption_state": "not_observed",
            "payment_state": "not_observed", "consensus_weight": 0,
            "useful_work_credit": 0, "native_execution": False,
        }
    except Exception as exc:
        # Preserve completed work even when a later budget or serialization fails.
        exc.heat_pipeline_progress = {
            "stage": stage, "task_sha256": None if task is None else task.artifact_sha256,
            "completed_stages": completed,
            "partial_current_accounting": getattr(
                exc, "word_accounting", getattr(exc, "integer_accounting", None)),
            "scientific_acceptance": "not_granted",
        }
        raise


def serialize_bundle(bundle, maximum_bytes=8 * 1024 * 1024):
    if type(bundle) is not dict or bundle.get("schema") != "hepta.heat-dyadic-update-producer-bundle.v1":
        raise ArithmeticRefusal("bundle_input", "producer bundle required")
    if type(maximum_bytes) is not int or not 1 <= maximum_bytes <= 8 * 1024 * 1024:
        raise ArithmeticRefusal("bundle_byte_budget", "cap must be at most 8MiB")
    try:
        raw = json.dumps(bundle, ensure_ascii=False, sort_keys=True,
                         separators=(",", ":"), allow_nan=False).encode("utf-8")
        if len(raw) > maximum_bytes:
            raise ArithmeticRefusal("bundle_byte_budget", "serialized bundle exceeds cap")
        return raw
    except Exception as exc:
        exc.completed_producer_bundle = bundle
        raise

