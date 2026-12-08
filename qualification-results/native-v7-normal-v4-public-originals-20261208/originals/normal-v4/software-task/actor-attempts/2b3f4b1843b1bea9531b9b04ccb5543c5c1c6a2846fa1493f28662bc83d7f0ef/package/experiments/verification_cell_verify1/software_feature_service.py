"""One actual frozen Qwen feature request, without any learned readout input.

This is a separate source epoch. It imports no readout/calibration module and
emits no risk, action, label, model update, or claim of qualified performance.
"""

import argparse
import hashlib
import json
import math
from pathlib import Path
import re
import struct
import sys
import time

from .model_protocol import Journal, canonical, digest, file_sha
from .software_backend import SoftwareBackend, software_messages


BASIS_SCHEMA = "hepta.frozen-software-feature-basis.v1"
REQUEST_SCHEMA = "hepta.software-inference-request.v1"
RESPONSE_SCHEMA = "hepta.frozen-software-feature-response.v1"
FEATURE_SEMANTICS = "complete final prompt token hidden state, signed FP32, no readout or calibration"
LIMITS = dict(assessments=2, forward_passes=2, input_tokens=1024,
              prompt_tokens=512, elapsed_seconds=600)
SOURCE_FILES = ("software_feature_service.py", "software_backend.py", "torch_backend.py",
                "model_backend.py", "model_protocol.py", "software_tasks.py", "__init__.py")


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON field")
        result[key] = value
    return result


def sha(value):
    return type(value) is str and re.fullmatch(r"[0-9a-f]{64}", value) and value != "0" * 64


def identifier(value):
    return type(value) is str and 1 <= len(value.encode()) <= 256 and all(ord(c) >= 32 for c in value)


def validate_basis(basis):
    if (type(basis) is not dict or set(basis) != {"schema", "encoder_identity", "base_sha256", "feature_width", "feature_semantics"}
            or basis["schema"] != BASIS_SCHEMA or not sha(basis["base_sha256"])
            or type(basis["feature_width"]) is not int or basis["feature_width"] != 1024
            or basis["feature_semantics"] != FEATURE_SEMANTICS):
        raise ValueError("exact frozen full-width feature basis required, without a readout")
    identity = basis["encoder_identity"]
    if (type(identity) is not dict or set(identity) != {"model_repository", "model_revision", "weight_files", "tokenizer_sha256",
            "prompt_template_sha256", "hidden_layer", "normalization", "backend_sha256"}
            or not identifier(identity["model_repository"]) or type(identity["model_revision"]) is not str
            or not re.fullmatch(r"[0-9a-f]{40}", identity["model_revision"])
            or type(identity["hidden_layer"]) is not int or identity["hidden_layer"] != -1
            or identity["normalization"] != "none; final prompt token float32; no train/test shared whitening"
            or any(not sha(identity[key]) for key in ("tokenizer_sha256", "prompt_template_sha256", "backend_sha256"))):
        raise ValueError("complete pinned final-layer encoder identity required")
    weights = identity["weight_files"]
    if (type(weights) is not dict or not 1 <= len(weights) <= 128
            or any(not identifier(name) or not name.endswith(".safetensors") or not sha(value) for name, value in weights.items())):
        raise ValueError("complete immutable pretrained weight identities required")
    return basis


def validate_request(request):
    if (type(request) is not dict or set(request) != {"schema", "request_id", "candidates"}
            or request["schema"] != REQUEST_SCHEMA or not identifier(request["request_id"])
            or type(request["candidates"]) is not list or len(request["candidates"]) != 2):
        raise ValueError("one public request with exactly two software candidates required")
    ids, views, tasks = set(), set(), set()
    for candidate in request["candidates"]:
        if type(candidate) is not dict or set(candidate) != {"candidate_id", "view"} or not identifier(candidate["candidate_id"]):
            raise ValueError("strict public candidate required")
        software_messages(candidate["view"], "neutral")
        ids.add(candidate["candidate_id"])
        views.add(digest(candidate["view"]))
        tasks.add((candidate["view"]["context"], candidate["view"]["specification"]))
    if len(ids) != 2 or len(views) != 2 or len(tasks) != 1:
        raise ValueError("distinct candidates of the same public task required")
    return request


def read_basis(path, expected):
    with Path(path).open("rb") as stream:
        raw = stream.read(64 * 1024 + 1)
    if len(raw) > 64 * 1024 or not sha(expected) or hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError("bounded original feature basis bytes differ")
    return validate_basis(json.loads(raw, object_pairs_hook=unique_object))


def run(request, *, directory, session_id, assets, assets_sha, basis, basis_sha, device):
    validate_request(request)
    frozen = read_basis(basis, basis_sha)
    if not identifier(session_id) or not sha(assets_sha):
        raise ValueError("explicit original source session and assets pin required")
    plan = dict(schema="hepta.frozen-software-feature-plan.v1", session_id=session_id, limits=LIMITS,
                basis_sha256=basis_sha, assets_sha256=assets_sha, device=device,
                source_sha256={name: file_sha(Path(__file__).with_name(name)) for name in SOURCE_FILES},
                input_boundary="public specification and source only; no readout, calibration, target or outcome")
    journal = Journal(directory, plan, limits=LIMITS)
    journal.append("requests.jsonl", request)
    started = time.perf_counter_ns()
    backend = SoftwareBackend(journal, assets, assets_sha, device=device)
    if backend.encoder_identity() != frozen["encoder_identity"] or backend.identities["qwen"]["base_sha256"] != frozen["base_sha256"]:
        raise ValueError("actual frozen encoder differs from its entire source-bound basis")
    before, candidates = dict(journal.counters), []
    for candidate in request["candidates"]:
        context = dict(request_id=request["request_id"], candidate_id=candidate["candidate_id"], stage="predecision")
        feature = backend.features(candidate["view"], context)
        values = feature["values"]
        if len(values) != 1024 or any(not math.isfinite(value) for value in values):
            raise ValueError("actual complete finite 1024-dimensional feature required")
        tensor = struct.pack("<1024f", *values)
        if list(struct.unpack("<1024f", tensor)) != values:
            raise ValueError("original feature was not exact FP32; no quantization or clipping")
        candidates.append(dict(candidate_id=candidate["candidate_id"], evidence_sha256=digest(candidate["view"]),
            features=values, features_f32le_sha256=hashlib.sha256(tensor).hexdigest(), feature_operation_id=feature["operation_id"]))
    source = journal.directory / "operations.jsonl"
    response = dict(schema=RESPONSE_SCHEMA, status="COMPLETED", request_id=request["request_id"],
        request_sha256=digest(request), basis_sha256=basis_sha, journal_id=digest(plan),
        encoder_identity=backend.encoder_identity(), base_sha256=frozen["base_sha256"],
        feature_semantics=FEATURE_SEMANTICS, candidates=candidates,
        source_journal=dict(name="operations.jsonl", prefix_bytes=source.stat().st_size, prefix_sha256=file_sha(source)),
        inference_cost={key: journal.counters[key]-before[key] for key in before},
        measured_service_elapsed_nanos=time.perf_counter_ns()-started)
    journal.append("responses.jsonl", response)
    return response


def main():
    parser = argparse.ArgumentParser()
    for name in ("directory", "session-id", "assets", "assets-sha", "basis", "basis-sha"):
        parser.add_argument("--"+name, required=True)
    parser.add_argument("--device", choices=("cpu", "cuda"), required=True)
    args = parser.parse_args()
    try:
        raw = sys.stdin.buffer.read(65537)
        if len(raw) > 65536 or not raw.endswith(b"\n"):
            raise ValueError("one complete bounded request required")
        request = validate_request(json.loads(raw, object_pairs_hook=unique_object))
        read_basis(args.basis, args.basis_sha)
        import torch
        torch.set_num_threads(4)
        print(canonical(run(request, **vars(args))), flush=True)
    except BaseException as error:
        print(canonical(dict(schema=RESPONSE_SCHEMA, status="FAILED", error=dict(type=type(error).__name__, message=str(error)))), flush=True)
        raise SystemExit(1) from None


if __name__ == "__main__":
    main()
