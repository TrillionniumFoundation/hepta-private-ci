"""One new external-CE routing evaluation from a completed actual hard producer.

No encoder, state rollout, head, codec, target source, C0 or update is called.
This entry does not claim that its analytic 72-word derivative has passed FD.
"""
import numpy as np
from actor72_support import digest
from actor72_hard_cache import prepare_hard_cache
from actor72_external_ce import evaluate_actor72

TRACE_OPERATIONS = {"fixed_event_log": 20, "actor72_actor": 5,
    "actor72_moment_log": 1, "actor72_path_ce": 1, "actor72_context_ce": 1,
    "actor72_path_mass": 1, "actor72_floor_pullback": 5,
    "actor72_merge_parameter_bars": 1}


class Recorder:
    def __init__(self, store):
        self.store = store
        self.names, self.rows = [], []
        self.counts = {}
        self.pending = {}
        self.failed = False

    def retain(self, row):
        # Complete return is captured before gates or semantic assertions. A
        # next-call request is also captured before its cooperative deadline.
        name = "consumer_%06d" % (len(self.names) + 1)
        self.store.capture(name, row)
        self.names.append(name)
        operation, phase = row.get("operation"), row.get("phase")
        if "id" in row:
            if operation not in TRACE_OPERATIONS:
                raise ValueError("Unexpected cached-routing operation")
            key = (operation, row["id"])
            c = self.counts.setdefault(operation, {"requested": 0, "returned": 0, "exceptions": 0})
            if phase == "request":
                if key in self.pending: raise ValueError("Overlapping cached request identity")
                self.pending[key] = name; c["requested"] += 1
                self.store.gate()
            elif phase in ("returned", "exception"):
                if key not in self.pending: raise ValueError("Returned cached call without request")
                del self.pending[key]
                c["returned" if phase == "returned" else "exceptions"] += 1
                if phase == "exception": self.failed = True
            else: raise ValueError("Exact request/return/exception phases")
        elif (phase != "returned" or operation not in ("prepare_hard_cache", "evaluate_actor72")):
            raise ValueError("Exactly the two complete cache/evaluation returns")
        self.rows.append({"capture": name, "operation": operation, "phase": phase,
                          "id": row.get("id")})

    def finish(self):
        self.store.flush("consumer_all_actual_returns")
        self.store.event("consumer_actual_counts", {"counts": self.counts, "pending": list(self.pending),
            "names": self.names, "failed": self.failed, "planned_is_not_actual": True})
        self.store.event("consumer_complete_return_index", self.rows)


def run_consumer(tree, emitted, scored, admission_raw, admission_sha256, store):
    recorder = Recorder(store)
    # Expose the recorder immediately so a failed attempt retains its own counts.
    result = {"recorder": recorder, "summary": None, "cache": None, "evaluation": None}
    return result


def compute_once(state, tree, emitted, scored, admission_raw, admission_sha256):
    recorder = state["recorder"]
    cache = prepare_hard_cache(tree, emitted, scored, admission_bytes=admission_raw,
        expected_admission_sha256=admission_sha256, retain=recorder.retain)
    state["cache"] = cache
    value = evaluate_actor72(cache, tree.owner, retain=recorder.retain)
    state["evaluation"] = value
    recorder.store.flush("consumer_before_actual_count_gate")
    if (recorder.failed or recorder.pending or len(recorder.names) != 72
            or set(recorder.counts) != set(TRACE_OPERATIONS)):
        raise ValueError("Complete 35-call cached-routing trace")
    for name, n in TRACE_OPERATIONS.items():
        if recorder.counts[name] != {"requested": n, "returned": n, "exceptions": 0}:
            raise ValueError("Frozen cached-routing count differs: " + name)
    if (value["same_as_producer_actor"] is not True or value["parameter_updates"] != 0
            or value["parameter_words"] != 72 or value["new_model_VJP_or_FD"] != 0
            or value["recursive_NDU_computed"] is not False):
        raise ValueError("Same original actor, no cache-based optimization or C0 claim")
    blocks = value["parameter_bars"]
    if sum(a.size for a in blocks.values()) != 72 or not all(np.isfinite(a).all() for a in blocks.values()):
        raise ValueError("All three finite original-layout parameter bars")
    state["summary"] = {"schema": "ndu.actor72.consumer.complete.v2", "passed": True,
        "cache_identity": cache.identity, "evaluation_identity": value["identity"],
        "producer_tree_identity": tree.identity, "producer_owner_identity": tree.owner.identity,
        "nonactor_identity": cache.records["nonactor_identity"], "initial_mode": cache.records["initial_mode"],
        "admission_sha256": admission_sha256, "external_ce": value["external_ce"],
        "context_values": value["context_values"].tolist(),
        "context_posterior": value["context_posterior"].tolist(),
        "path_mass_residual": value["physical_path_mass_residual"].tolist(),
        "parameter_bars": {k: {"shape": list(v.shape), "words_digest": digest(v)} for k, v in blocks.items()},
        "same_as_producer_actor": True, "actual_trace_counts": recorder.counts,
        "all_72_words_saved": True, "new_named_calls": 35, "actual_capture_count": 72,
        "full_physical_external_CE_posterior": True, "recursive_NDU_computed": False,
        "new_encoder_physics_head_codec_target_C0_model_VJP_FD": 0,
        "parameter_updates": 0, "automatic_adoption": False,
        "derivative_FD_qualification_performed": False, "machine_outward_claim": False}
    return state["summary"]


def verify_consumer(records, state, close):
    from n4_return_reader import read_captures
    from a72g_typed import decode_capture
    recorder = state["recorder"]
    if (close["status"] != "ACKNOWLEDGED_COMPLETE" or close["captures_durable"] != 72
            or close["captures_recorded"] != 72 or close["events_recorded"] != 2
            or close["events_durable"] != 2 or close["frontier"]["durable_frames"] != 74
            or close["frontier"]["completed_frames"] != 74):
        raise ValueError("All new cached-routing returns durably acknowledged")
    counts, finals, manifests = {}, {}, {}
    for name, cap in read_captures(records, tuple(recorder.names)):
        value = decode_capture(cap)
        manifests[name] = {"manifest_sha256": cap["manifest"]["frame"]["manifest_sha256"],
                           "frame_sequence": cap["manifest"]["frame_sequence"]}
        if "id" in value:
            key = value["operation"], value["phase"]
            counts[key] = counts.get(key, 0) + 1
        else:
            finals[value["operation"]] = value["value"]
    expected = {(op, phase): n for op, n in TRACE_OPERATIONS.items() for phase in ("request", "returned")}
    if counts != expected or set(finals) != {"prepare_hard_cache", "evaluate_actor72"}:
        raise ValueError("Every retained source request/return independently read")
    if (digest(finals["prepare_hard_cache"]) != digest(state["cache"].record())
            or digest(finals["evaluate_actor72"]) != digest(state["evaluation"])):
        raise ValueError("Full cache/evaluation raw outputs differ on typed readback")
    return {"passed": True, "captures_read": 72, "named_return_count": 35,
        "all_cache_and_72_parameter_bar_words_equal": True, "captures": manifests,
        "new_scientific_calls_in_readback": 0}
