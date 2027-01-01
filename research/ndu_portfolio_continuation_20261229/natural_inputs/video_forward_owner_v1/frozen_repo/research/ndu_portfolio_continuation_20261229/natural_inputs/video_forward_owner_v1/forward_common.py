"""Four independent requests, one existing durable owner, fixed action schedule."""
import hashlib
import json
import os
from pathlib import Path

from durable_state_v1.budget_types import Cost
from durable_real_forward_v1.durable_bridge import DurableProcess, encode, make_adapter
from durable_real_forward_v1 import durable_bridge
from model_store import ModelStore
from qualification_helpers import clone_tree, step as original_step
from real_adapters import canonical_digest
from video_store import VideoStore, resource_profile as video_profile
from video_adapter import payload_tensor_bytes

KINDS = ("text", "image", "speech", "video")
OLD_MANIFEST = "b6d2861c39b179be92944c1842d0c64b5b23891ef7f0e81fa43b5845c487b998"
FULL_COST = dict(dense_macs=4726272, neural_calls=28, events=619, output_bytes=68688)
PREFIX_COST = dict(dense_macs=3394048, neural_calls=11, events=480, output_bytes=24581)
SUFFIX_COST = dict(dense_macs=1332224, neural_calls=17, events=139, output_bytes=44107)
VIDEO_COST = dict(dense_macs=2193408, neural_calls=8, events=448, output_bytes=49152)
VIDEO_RETAINED = [28672,53248,40960,65536,53248,77824,65536,77824]
OLD_RAW = ("text.tokens.u8", "image.pixels.u8", "speech.pcm.s16le", "speech.valid.u32le")
OLD_WEIGHTS = ("INPUT_MANIFEST.json", "text.pt", "image.pt", "speech.pt", "image.config.json", "speech.config.json")
VIDEO_WEIGHTS = ("VIDEO_INPUT_MANIFEST.json", "video.pt", "SEALED_SELECTION.json", "DATA_MANIFEST.json")
LOST_OPERATION, CRASH_CODE = "video:003", 62


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def identity(path):
    raw = Path(path).read_bytes()
    return dict(bytes=len(raw), sha256=sha(raw))


def write_bytes(path, raw):
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as handle:
        handle.write(raw)
        handle.flush()
        os.fsync(handle.fileno())
    return dict(bytes=len(raw), sha256=sha(raw))


def write_json(path, value):
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False)+"\n").encode()
    return write_bytes(path, raw)


def save_private(path, value):
    return write_bytes(path, encode(value))


def totals(rows):
    return {axis:sum(row[axis] for row in rows.values())
            for axis in ("dense_macs", "neural_calls", "events")}


def bounded_partial_evidence(mode, owner, run_id, meter, processes, raw_counts, extra=None):
    """Pure JSON evidence after a Python exception, with no Tensor state export."""
    cap = 1_048_576
    result = dict(schema="hepta.video-forward-bounded-partial-evidence.v1", mode=mode,
        pid=os.getpid(), byte_limit=cap, size_encoding="compact JSON", per_process_instrumentation=True,
        hard_kill_physical_cost_recovery_claim=False, captured_fields={}, field_errors={}, omitted_fields={})
    remaining = cap-65536
    fields = [("measured_model_forwards", lambda:meter.rows),
              ("raw_loader_attempts", lambda:raw_counts),
              ("physical_history", lambda:{kind:process.physical_history for kind,process in processes.items()}),
              ("current_model_digests", lambda:{kind:process.frontier.state_digest for kind,process in processes.items()}),
              ("owner_view", lambda:None if owner is None else owner.inspect(run_id)),
              ("additional_context", lambda:extra)]
    for name,read in fields:
        try:
            raw = json.dumps(read(), sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
            if len(raw) > remaining:
                result["omitted_fields"][name] = dict(bytes=len(raw), sha256=sha(raw),
                    reason="bounded evidence cap; original private owner and log artifacts retained")
            else:
                result["captured_fields"][name] = json.loads(raw)
                remaining -= len(raw)
        except BaseException as error:
            result["field_errors"][name] = dict(error_type=type(error).__name__, error=str(error)[:512])
    if len(json.dumps(result, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()) > cap:
        raise ValueError("bounded partial-evidence framing exceeded")
    return result


def step(process, action, raw_input=None):
    record = original_step(process, action, raw_input)
    if process.adapter.kind == "video":
        record = dict(record, retained_logical_tensor_bytes=payload_tensor_bytes(process.payload))
    return record


class Stores:
    def __init__(self, args):
        if args.manifest_sha256 != OLD_MANIFEST:
            raise ValueError("original three-request inputs required")
        self.old = ModelStore(args.repo, args.private_inputs, args.manifest_sha256)
        self.video = VideoStore(args.repo, args.model_source_relative, args.video_inputs,
                                args.video_manifest_sha256)
        self.models = dict(self.old.models, video=self.video.model)
        self.generations = {**{kind:self.old.generation for kind in KINDS[:3]}, "video":self.video.generation}
        self.profiles = {**{kind:canonical_digest(durable_bridge.resource_profile()) for kind in KINDS[:3]},
                         "video":canonical_digest(video_profile())}
        self.objective = dict(schema="hepta.four-independent-durable-forward-objective.v1",
            required_modalities=list(KINDS), model_generations=self.generations, resource_profiles=self.profiles,
            same_context_multimodal_claim=False, training_updates=0,
            objective="exact historical model execution and DB-only committed-state recovery",
            output_unit="newly produced logical tensor bytes committed once to durable outbox",
            external_delivery_acknowledged=False, native_MP1_acknowledgement=False,
            semantic_quality_or_ndu_optimality_claim=False)
        self.objective_digest = canonical_digest(self.objective)

    def raw_inputs(self):
        return dict(self.old.raw_inputs(), video=self.video.raw_input())

    def parameters(self):
        return dict(self.old.parameter_digests(), video=self.video.parameter_digest())

    def adapter(self, kind, digest):
        if kind == "video":
            return self.video.adapter(digest, self.objective_digest)
        return make_adapter(self.old, kind, digest, self.objective_digest)


def register(owner, run_id, stores, input_digests):
    owner.create_run(run_id, Cost(**FULL_COST), stores.objective_digest, maximum_operations=64,
                     maximum_retained_bytes=64*1024*1024)
    result = {}
    for kind in KINDS:
        adapter, binding = stores.adapter(kind, input_digests[kind])
        result[kind] = DurableProcess.register(owner, run_id, kind, adapter, binding)
    return result


def restore(owner, run_id, stores, input_digests):
    result = {}
    for kind in KINDS:
        adapter, binding = stores.adapter(kind, input_digests[kind])
        result[kind] = DurableProcess.restore(owner, run_id, kind, adapter, binding)
    return result


def prefix(processes, inputs):
    records, initial = [], {}
    for kind in ("image", "speech", "text", "video"):
        records.append(step(processes[kind], "initialize", inputs[kind]))
        initial[kind] = clone_tree(processes[kind].payload)
    for index in range(5):
        records.append(step(processes["text"], "readout"))
        if index < 4:
            records.append(step(processes["text"], "advance"))
    for action in ("readout", "advance", "readout"):
        records.append(step(processes["video"], action))
    return records, initial


def suffix(processes):
    records = [step(processes[kind], "readout") for kind in ("image", "speech")]
    for kind in ("text", "video"):
        process = processes[kind]
        while process.payload["phase"] != "TERMINAL":
            records.append(step(process, "advance" if process.payload["phase"] == "ADVANCE_READY" else "readout"))
    return records


def final_owner(owner, run_id):
    view = owner.inspect(run_id)
    if (view["run"]["used_operations"] != 44 or any(view["run"]["remaining"].values())
            or len(view["operations"]) != 44 or len(view["processes"]) != 4
            or any(p["status"] != "stopped" or p["pending_operation"] is not None for p in view["processes"])):
        raise ValueError("exact complete four-request accounting")
    return view


def causal_projection(view):
    result = []
    for event in view["events"]:
        kind, payload = event["kind"], event["payload"]
        if kind == "admit":
            result.append(dict(kind=kind, process_id=event["process_id"], operation_id=payload["operation_id"],
                action=payload["action"], revision=payload["frontier"]["revision"],
                state_digest=payload["frontier"]["state_digest"], cost=payload["cost"]))
        elif kind == "complete_state":
            result.append(dict(kind=kind, process_id=event["process_id"], operation_id=payload["operation_id"],
                outcome=payload["outcome"], revision=payload["frontier"]["revision"],
                state_digest=payload["frontier"]["state_digest"]))
    return result


def request_check(args, stores):
    path = Path(args.request)
    if path.is_symlink() or path.stat().st_size > 65536:
        raise ValueError("bounded fresh-process request")
    raw = path.read_bytes()
    if sha(raw) != args.request_sha256:
        raise ValueError("exact fresh-process request")
    request = json.loads(raw)
    keys = {"schema", "owner_path", "run_id", "input_digests", "model_generations",
            "objective_digest", "resource_profiles", "parent_pid", "source_freeze_sha256"}
    if (set(request) != keys or request["schema"] != "hepta.four-request-video-resume-request.v1"
            or request["run_id"] != "crash-resume" or set(request["input_digests"]) != set(KINDS)
            or request["model_generations"] != stores.generations
            or request["objective_digest"] != stores.objective_digest
            or request["resource_profiles"] != stores.profiles
            or request["source_freeze_sha256"] != args.freeze_sha256
            or request["parent_pid"] == os.getpid()):
        raise ValueError("immutable four-request resume contract")
    return request
