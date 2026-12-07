"""Bounded live PRED adapter for the existing native invocation provider.

Every accepted request runs the actual pinned encoder. Completed offline feature
files are never an inference backend. Only public specification/source enters
this service; independently observed outcomes belong to a separate owner.
"""

import argparse
import hashlib
import json
import math
from pathlib import Path
import sys
import struct
import time

from .model_heads import head_score, parameter_digest
from .model_protocol import Journal, canonical, digest, file_sha
from .software_backend import SoftwareBackend, software_messages
from .software_readouts import calibrate


REQUEST_SCHEMA = "hepta.software-inference-request.v1"
BUNDLE_SCHEMA = "hepta.software-pred-checkpoint.v1"
LIMITS = dict(assessments=128, forward_passes=128, input_tokens=65536,
              prompt_tokens=512, elapsed_seconds=600)


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON field")
        result[key] = value
    return result


def identifier(value):
    return type(value) is str and 1 <= len(value.encode()) <= 256 and all(ord(c) >= 32 for c in value)


def validate_request(request):
    if type(request) is not dict or set(request) != {"schema", "request_id", "candidates"} or request["schema"] != REQUEST_SCHEMA:
        raise ValueError("strict public inference request required")
    if not identifier(request["request_id"]) or type(request["candidates"]) is not list or len(request["candidates"]) != 2:
        raise ValueError("one request identity and exactly two candidates required")
    identities, views, tasks = set(), set(), set()
    for candidate in request["candidates"]:
        if type(candidate) is not dict or set(candidate) != {"candidate_id", "view"} or not identifier(candidate["candidate_id"]):
            raise ValueError("strict candidate identity and public view required")
        software_messages(candidate["view"], "neutral")
        identities.add(candidate["candidate_id"])
        views.add(digest(candidate["view"]))
        tasks.add((candidate["view"]["context"], candidate["view"]["specification"]))
    if len(identities) != 2 or len(views) != 2 or len(tasks) != 1:
        raise ValueError("two distinct implementations of the same public task required")
    return request


def read_pinned(path, expected_sha):
    path = Path(path)
    if not path.is_file() or path.stat().st_size > 1024*1024 or file_sha(path) != expected_sha:
        raise ValueError("bounded numerical checkpoint identity mismatch")
    return json.loads(path.read_text(), object_pairs_hook=unique_object)


def validate_bundle(bundle):
    keys = {"schema", "encoder_identity", "base_sha256", "heads", "calibration", "source_plan_sha256", "target"}
    if type(bundle) is not dict or set(bundle) != keys or bundle["schema"] != BUNDLE_SCHEMA or bundle["target"] != "goal_error":
        raise ValueError("strict outcome-prediction checkpoint required")
    if type(bundle["heads"]) is not list or len(bundle["heads"]) != 2:
        raise ValueError("the frozen two-head readout is required")
    for head in bundle["heads"]:
        width = head["feature_count"]
        if type(width) is not int or not 1 <= width <= 1024 or head["parameters_sha256"] != parameter_digest(head):
            raise ValueError("bounded exact numerical head required")
        for key in ("mean", "scale", "coefficients"):
            if len(head[key]) != width or any(type(v) not in (int, float) or not math.isfinite(v) for v in head[key]):
                raise ValueError("malformed numerical readout")
        if any(value <= 0 for value in head["scale"]):
            raise ValueError("readout scales must be positive")
        head_score(head, [0.0]*width, bundle["base_sha256"])
    if bundle["heads"][0]["feature_count"] != bundle["heads"][1]["feature_count"]:
        raise ValueError("readouts must share one feature basis")
    calibrate(bundle["calibration"], 0.5)
    return bundle


def export_bundle(directory, output):
    """Export already sealed parameters without reading confirmation labels."""
    root = Path(directory)
    heads = json.loads((root/"trained_heads.json").read_text())
    calibration = json.loads((root/"calibration.json").read_text())
    seal = json.loads((root/"confirmation_seal.json").read_text())
    plan = json.loads((root/"plan.json").read_text())
    if (seal["heads_sha256"], seal["calibration_sha256"], seal["plan_sha256"]) != (digest(heads), digest(calibration), digest(plan)):
        raise ValueError("original pre-confirmation parameter seal changed")
    runtime = json.loads((root/"runtime_identity.json").read_text())
    metadata = SoftwareBackend.__new__(SoftwareBackend)
    metadata.identities, metadata.runtime_identity = runtime["models"], runtime
    bundle = validate_bundle(dict(schema=BUNDLE_SCHEMA, encoder_identity=metadata.encoder_identity(),
        base_sha256=runtime["models"]["qwen"]["base_sha256"], heads=heads[:2], calibration=calibration["heads_two"],
        source_plan_sha256=digest(plan), target="goal_error"))
    with Path(output).open("x") as stream:
        stream.write(canonical(bundle)+"\n")
    return {"bundle_sha256": file_sha(output), "encoder_identity_sha256": digest(bundle["encoder_identity"]),
            "parameters_sha256": [head["parameters_sha256"] for head in bundle["heads"]]}


class LivePredictor:
    def __init__(self, *, directory, session_id, assets, assets_sha, checkpoint, checkpoint_sha, device):
        if not identifier(session_id):
            raise ValueError("host-owned session identity required")
        self.checkpoint = validate_bundle(read_pinned(checkpoint, checkpoint_sha))
        self.seen = set()
        self.started = time.perf_counter()
        self.plan = dict(schema="hepta.software-live-pred-plan.v1", session_id=session_id, limits=LIMITS,
                         checkpoint_sha256=checkpoint_sha, assets_sha256=assets_sha, device=device,
                         source_sha256={name: file_sha(Path(__file__).with_name(name)) for name in
                             ("software_service.py", "software_backend.py", "torch_backend.py", "model_heads.py", "software_readouts.py")},
                         input_boundary="public specification and source; no targets or independent outcomes")
        self.journal = Journal(directory, self.plan, limits=LIMITS)
        self.backend = SoftwareBackend(self.journal, assets, assets_sha, device=device)
        if self.backend.encoder_identity() != self.checkpoint["encoder_identity"]:
            raise ValueError("live encoder differs from the source-bound trained feature basis")
        if self.backend.identities["qwen"]["base_sha256"] != self.checkpoint["base_sha256"]:
            raise ValueError("live model differs from the trained predictor")

    def predict(self, request):
        request = validate_request(request)
        identifier_ = request["request_id"]
        if identifier_ in self.seen:
            raise ValueError("request already attempted; recover its source-owner receipt instead of re-executing")
        if len(self.seen) >= 64:
            raise ValueError("bounded service request count exhausted")
        self.seen.add(identifier_)
        self.journal.append("requests.jsonl", request)
        before, started = dict(self.journal.counters), time.perf_counter()
        candidates = []
        for candidate in request["candidates"]:
            context = dict(request_id=identifier_, candidate_id=candidate["candidate_id"], stage="predecision")
            feature = self.backend.features(candidate["view"], context)
            features_f32le_sha256 = hashlib.sha256(struct.pack("<"+"f"*len(feature["values"]), *feature["values"])).hexdigest()
            with self.journal.operation("trained_pred_readout", context) as operation:
                heads = self.checkpoint["heads"]
                raw = sum(head_score(head, feature["values"], self.checkpoint["base_sha256"]) for head in heads)/2
                risk = calibrate(self.checkpoint["calibration"], raw)
                operation.update(raw_goal_error_score=raw, estimated_goal_error=risk,
                                 feature_operation_id=feature["operation_id"], features_f32le_sha256=features_f32le_sha256,
                                 checkpoint_sha256=self.plan["checkpoint_sha256"])
            candidates.append(dict(candidate_id=candidate["candidate_id"], evidence_sha256=digest(candidate["view"]),
                features=feature["values"], feature_operation_id=feature["operation_id"], prediction_operation_id=operation["operation_id"],
                features_f32le_sha256=features_f32le_sha256,
                estimated_goal_error=risk, estimated_success=1-risk, raw_goal_error_score=raw))
        source = self.journal.directory/"operations.jsonl"
        response = dict(schema="hepta.software-inference-response.v1", status="COMPLETED", request_id=identifier_,
            request_sha256=digest(request), journal_id=digest(self.plan), checkpoint_sha256=self.plan["checkpoint_sha256"],
            encoder_identity=self.backend.encoder_identity(), candidates=candidates,
            score_semantics="development-calibrated estimated goal_error; not a correctness certificate",
            source_journal=dict(name="operations.jsonl", prefix_bytes=source.stat().st_size, prefix_sha256=file_sha(source)),
            inference_cost={key: self.journal.counters[key]-before[key] for key in before},
            request_wall_seconds=time.perf_counter()-started, session_wall_seconds=time.perf_counter()-self.started)
        self.journal.append("responses.jsonl", response)
        return response


def main():
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    export = sub.add_parser("export")
    export.add_argument("directory")
    export.add_argument("output")
    serve = sub.add_parser("serve")
    for argument in ("directory", "session-id", "assets", "assets-sha", "checkpoint", "checkpoint-sha"):
        serve.add_argument("--"+argument, required=True)
    serve.add_argument("--device", choices=("cpu", "cuda"), required=True)
    args = parser.parse_args()
    if args.command == "export":
        print(canonical(export_bundle(args.directory, args.output)))
        return
    import torch
    torch.set_num_threads(4)
    worker = LivePredictor(**{key: value for key, value in vars(args).items() if key != "command"})
    while raw := sys.stdin.buffer.readline(65537):
        try:
            if len(raw) > 65536 or not raw.endswith(b"\n"):
                raise ValueError("one bounded UTF-8 JSON line required")
            request = json.loads(raw.decode(), object_pairs_hook=unique_object)
            print(canonical(worker.predict(request)), flush=True)
        except BaseException as error:
            failure = dict(schema="hepta.software-inference-response.v1", status="FAILED",
                           error=dict(type=type(error).__name__, message=str(error)))
            worker.journal.append("service_failures.jsonl", failure)
            print(canonical(failure), flush=True)
            return


if __name__ == "__main__":
    main()
