"""Create actual fresh tiny frames and separately labelled 0.1B saved replay."""
import argparse
import hashlib
import json
from pathlib import Path
import resource
import time
import traceback

import numpy as np
import torch

from tools.hcsn.direct_stem_20261227.session_replay_v1_2 import configure
from tools.hcsn.editing_continuation_20261228 import session_v2
from tools.hcsn.editing_continuation_20261228.verify_collection import verify

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
PRIOR = ROOT / "research/hcsn_continuation_20261228/editing/results"
Q24 = 1 << 24


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def write(path, value):
    raw = encoded(value) + b"\n"
    with path.open("xb") as stream:
        stream.write(raw)
    return sha(raw)


def load(path):
    with np.load(path, allow_pickle=False) as data:
        return {key: data[key].copy() for key in data.files}


def bits(value):
    value = np.asarray(value)
    if value.dtype != np.float32 or not np.isfinite(value).all():
        raise ValueError("actual finite Float32 required")
    return value.astype("<f4", copy=False).reshape(-1).view("<u4").tolist()


def state_digest(b, ready):
    return sha(b"hepta.hcsn.native-event-state.v1\0" + encoded(list(b.shape))
               + b.astype("<f4", copy=False).tobytes() + ready.astype("<f4", copy=False).tobytes())


def quantize(values):
    return [round(float(value) * Q24) for value in np.asarray(values).reshape(-1)]


def integer_reference(hidden, weight, bias):
    h = [quantize(row) for row in hidden]
    w = [quantize(row) for row in weight]
    b = quantize(bias)
    result = []
    for row in h:
        output = []
        for coefficients, intercept in zip(w, b):
            total = sum(x*y for x, y in zip(row, coefficients))
            whole, remainder = divmod(abs(total), Q24)
            whole += remainder > Q24//2 or remainder == Q24//2 and whole % 2 == 1
            output.append((-whole if total < 0 else whole) + intercept)
        result.append(output)
    return result


def export_case(output, name, provenance, baseline, suffix, patch, binding, source, old_reference):
    inputs, hidden = baseline["inputs"][0, 3:], suffix["hidden"][0]
    context = dict(checkpoint=binding["base_manifest_sha256"], source=sha(encoded(source)),
        profile=sha(encoded(binding["numerical_profile"])), session=binding["session_id"],
        generation=binding["generation"], start_event=3, steps=4, width=hidden.shape[1],
        before_state=state_digest(baseline["prefix_b"], baseline["prefix_ready"]),
        after_state=state_digest(suffix["b"], suffix["ready"]))
    frame = dict(schema="hepta.hcsn.native-event-frame.v1", context=context,
                 inputs=bits(inputs), hidden=bits(hidden))
    frame_path = name + ".frame.json"
    record = dict(name=name, provenance=provenance, context=context, frame_path=frame_path,
                  frame_sha256=write(output/frame_path, frame), projections=[])
    for label, prefix, reference in (("old", "old_", old_reference),
                                      ("new", "", suffix["head.ACT"][0])):
        weight, bias = patch[prefix+"weight"], patch[prefix+"bias"]
        projection = dict(schema="hepta.hcsn.native-act-projection.v1", checkpoint=context["checkpoint"],
            source=context["source"], profile=context["profile"], head="ACT", width=hidden.shape[1],
            outputs=4, weights=bits(weight), bias=bits(bias))
        filename = name + "." + label + ".projection.json"
        record["projections"].append(dict(name=label, path=filename,
            sha256=write(output/filename, projection), expected_q24=integer_reference(hidden, weight, bias),
            expected_f32=np.asarray(reference, dtype=np.float32).astype(float).tolist()))
    np.savez(output/(name+".ACTUAL.npz"), inputs=inputs, hidden=hidden,
             old_ACT=np.asarray(old_reference, dtype=np.float32), new_ACT=suffix["head.ACT"][0],
             before_b=baseline["prefix_b"], before_ready=baseline["prefix_ready"],
             after_b=suffix["b"], after_ready=suffix["ready"])
    return record


def produce(output):
    output.mkdir(parents=True, exist_ok=False)
    begin, cpu = time.perf_counter(), time.process_time()
    report = dict(schema="hepta.hcsn.native-event-producer.v1", status="running",
                  source={}, cases=[], fresh_body_forward_events=0, large_body_forward_events=0)
    session = None
    try:
        source = {str(path.relative_to(ROOT)): sha(path.read_bytes()) for path in HERE.rglob("*")
                  if path.is_file() and (path.suffix in (".py", ".rs", ".toml", ".json", ".lock")
                                         or path.name == "justfile")}
        report["source"] = source
        protocol = json.loads((HERE/"PROTOCOL.json").read_bytes())
        for name, expected in protocol["frozen_inputs"].items():
            if sha((ROOT/name).read_bytes()) != expected:
                raise ValueError("frozen input changed: " + name)
        report["prior_saved_evidence_verified"] = verify()["passed"]
        configure()
        session_v2.WORK.clear()
        tiny = PRIOR/"local_v2"
        baseline = load(tiny/"baseline/BASELINE.npz")
        patch = load(tiny/"baseline/patch/head_edit.npz")
        session = session_v2.LocalSession(tiny/"checkpoint", session_id="native-event-bridge-tiny",
            encoder_id="numeric32-pcg64-v1", preprocess_id="identity-f32-box-v1",
            projection_id="full-native-hidden-v1", generation=7)
        prefix = session.advance(baseline["inputs"][:, :3])
        baseline["prefix_b"], baseline["prefix_ready"] = prefix["b"], prefix["ready"]
        prepared = session.prepare(tiny/"baseline/patch", output/"fresh_adoption",
                                   expected_binding=session.inspect()["binding"])
        report["fresh_adoption"] = session.adopt(prepared)
        suffix = session.advance(baseline["inputs"][:, 3:])
        with torch.inference_mode():
            old = torch.nn.functional.linear(torch.from_numpy(suffix["hidden"]),
                torch.from_numpy(patch["old_weight"]), torch.from_numpy(patch["old_bias"])).numpy()[0]
        report["additional_old_head_forward_calls"] = 1
        current = session.inspect()
        report["cases"].append(export_case(output, "fresh_tiny", "new actual v2 CPU body execution",
            baseline, suffix, patch, current["binding"], session_v2.sources(), old))
        report["fresh_body_forward_events"] = current["ledger"]["forward_events"]
        report["fresh_session_ledger"] = current["ledger"]
        report["session_work"] = dict(session_v2.WORK)
        archive = PRIOR/"pocket4_v1/results_0p1b"
        large_base = load(archive/"baseline/BASELINE.npz")
        large_suffix = load(archive/"adopt/SUFFIX.npz")
        large_patch = load(archive/"baseline/patch/head_edit.npz")
        large_report = json.loads((archive/"adopt/REPORT.json").read_bytes())
        report["cases"].append(export_case(output, "saved_0p1b", "saved-evidence replay; no new large body run",
            large_base, large_suffix, large_patch, large_report["binding"], large_report["source"],
            large_base["head.ACT"][0, 3:]))
        report["cases_sha256"] = write(output/"CASES.json", dict(cases=report["cases"]))
        report["source_unchanged"] = all(sha((ROOT/name).read_bytes()) == expected for name, expected in source.items())
        if not report["source_unchanged"]:
            raise ValueError("producer/native sources changed during export")
        report["status"] = "passed"
    except Exception:
        report["status"] = "failed"
        report["exception"] = traceback.format_exc()
    finally:
        report["session_work"] = dict(session_v2.WORK)
        report["forward_event_counts_are_attempts"] = True
        if session is not None:
            try:
                ledger = session.inspect()["ledger"]
                report["fresh_session_ledger"] = ledger
                report["fresh_body_forward_events"] = ledger["forward_events"]
            except Exception:
                report["failed_inspection_unknown_ledger"] = traceback.format_exc()
                report["fresh_body_forward_events"] = None
        elif session_v2.WORK.get("checkpoint_load_attempts", 0):
            report["session_constructor_did_not_return"] = True
        report.update(wall_seconds=time.perf_counter()-begin, cpu_seconds=time.process_time()-cpu,
                      peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        write(output/"PRODUCER.json", report)
    print(json.dumps({key: report[key] for key in ("status", "fresh_body_forward_events", "large_body_forward_events")}))
    if report["status"] != "passed":
        raise RuntimeError(report["exception"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    produce(Path(parser.parse_args().output).resolve())
