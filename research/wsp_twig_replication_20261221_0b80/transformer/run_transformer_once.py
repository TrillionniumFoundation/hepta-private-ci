"""One pinned public Twig transformer construction, with physical-call receipts.

Runs the unchanged upstream replay.main once. No game, author, optimizer, or
training is imported. Instrumentation observes calls, never changes arrays.
"""
import base64
import contextlib
import hashlib
import importlib.util
import io
import json
import math
import os
from pathlib import Path
import platform
import resource
import signal
import sys
import time
import traceback
import zipfile

ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / "outputs"
ARTIFACT = Path("TWIG_TRANSFORMER_REBUILD_OUTPUTS.zip")
MAX_FILE = 2 << 20
MAX_LOG = 512 << 10
MAX_OUTPUTS = 1536 << 10
MAX_PHYSICAL_OUTPUTS = 3 << 20


def sha(data):
    return hashlib.sha256(data).hexdigest()


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       ensure_ascii=False, allow_nan=False) + "\n").encode()


def reserve_output(additional_bytes):
    current = sum(p.stat().st_size for p in OUTPUT.iterdir() if p.is_file())
    if additional_bytes < 0 or current + additional_bytes > MAX_OUTPUTS:
        raise ValueError("prewrite aggregate logical output bound")


def save(path, data):
    if not isinstance(data, bytes):
        data = canonical(data)
    if len(data) > MAX_FILE:
        raise ValueError("output file bound")
    if path.parent == OUTPUT:
        reserve_output(len(data))
    with path.open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    if path.read_bytes() != data:
        raise ValueError("output byte readback")


class BudgetExceeded(RuntimeError):
    pass


def budget_signal(signum, frame):
    raise BudgetExceeded("received bounded resource signal " + str(signum))


def verify_inputs(protocol):
    manifest_raw = (ROOT / "inputs/INPUT_MANIFEST.json").read_bytes()
    assert sha(manifest_raw) == protocol["input_manifest_sha256"]
    manifest = json.loads(manifest_raw)
    assert manifest["commit"] == protocol["upstream_commit"]
    assert len(manifest["files"]) == 71
    assert sum(f["bytes"] for f in manifest["files"]) == 349841
    names = set()
    for f in manifest["files"]:
        path = Path(f["path"])
        assert not path.is_absolute() and ".." not in path.parts
        assert path.as_posix() == f["path"] and f["path"] not in names
        names.add(f["path"])
        raw = (ROOT / "inputs" / path).read_bytes()
        assert len(raw) == f["bytes"] and sha(raw) == f["sha256"]
        assert hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest() == f["git_blob"]
    return manifest


def sparse_roundtrip(np, weights, replay, expected):
    rows = []
    rebuilt = {}
    total = nonzero = negzero = 0
    for name in sorted(weights):
        array = weights[name]
        assert array.dtype == np.float32 and np.isfinite(array).all()
        words = np.ascontiguousarray(array).reshape(-1).view(np.uint32)
        numeric = (words & np.uint32(0x7fffffff)) != 0
        idx = np.flatnonzero(numeric).astype("<u4")
        values = words[idx].astype("<u4", copy=False)
        negative = words == np.uint32(0x80000000)
        mask = np.packbits(negative, bitorder="little")
        entry = dict(name=name, shape=list(array.shape), words=int(words.size),
                     numeric_nonzero=int(idx.size), negative_zero=int(np.count_nonzero(negative)),
                     indices_u32le_base64=base64.b64encode(idx.tobytes()).decode(),
                     values_u32le_base64=base64.b64encode(values.tobytes()).decode(),
                     negative_zero_little_bit_order_base64=base64.b64encode(mask.tobytes()).decode(),
                     original_words_sha256=sha(words.astype("<u4", copy=False).tobytes()))
        ri = np.frombuffer(base64.b64decode(entry["indices_u32le_base64"], validate=True), dtype="<u4")
        rv = np.frombuffer(base64.b64decode(entry["values_u32le_base64"], validate=True), dtype="<u4")
        rm = np.frombuffer(base64.b64decode(entry["negative_zero_little_bit_order_base64"], validate=True), dtype=np.uint8)
        bits = np.unpackbits(rm, bitorder="little")
        assert len(rm) == (words.size + 7) // 8 and not np.any(bits[words.size:])
        assert len(ri) == len(rv) == entry["numeric_nonzero"]
        assert len(ri) == 0 or (int(ri[-1]) < words.size and np.all(ri[1:] > ri[:-1]))
        assert np.all((rv & np.uint32(0x7fffffff)) != 0)
        assert not np.any(bits[ri])
        restored = np.zeros(words.size, dtype=np.uint32)
        restored[bits[:words.size].astype(bool)] = np.uint32(0x80000000)
        restored[ri] = rv
        assert np.array_equal(restored, words)
        rebuilt[name] = restored.view(np.float32).reshape(array.shape)
        entry["decoded_words_sha256"] = sha(restored.astype("<u4", copy=False).tobytes())
        rows.append(entry)
        total += int(words.size)
        nonzero += int(idx.size)
        negzero += entry["negative_zero"]
    assert total == 1479938 and nonzero == 38011
    assert replay["original_bank"]("transformer", rebuilt).sha256 == expected
    sparse = dict(schema="hepta.twig.lossless-sparse-f32.v1", byte_order="little",
                  artifact_sha256=expected, parameter_words=total,
                  numeric_nonzero=nonzero, negative_zero=negzero, arrays=rows,
                  roundtrip="all u32 words equal, including signed zero; artifact identity equal")
    save(OUTPUT / "FINAL_WEIGHTS_SPARSE.json", sparse)
    return {k: sparse[k] for k in ("artifact_sha256", "parameter_words", "numeric_nonzero", "negative_zero", "roundtrip")}


def package():
    names = sorted(p for p in OUTPUT.iterdir() if p.is_file())
    entries = []
    total = 0
    for path in names:
        raw = path.read_bytes()
        assert len(raw) <= MAX_FILE
        entries.append(dict(path=path.name, bytes=len(raw), sha256=sha(raw)))
        total += len(raw)
    assert total <= MAX_OUTPUTS and len(entries) <= 16
    save(OUTPUT / "OUTPUT_MANIFEST.json", dict(schema="hepta.twig.outputs.v1", files=entries,
                                              bytes_excluding_manifest=total))
    names.append(OUTPUT / "OUTPUT_MANIFEST.json")
    assert not ARTIFACT.exists()
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_STORED) as archive:
        for path in sorted(names):
            archive.writestr(path.name, path.read_bytes())
    raw = buffer.getvalue()
    archived = len(raw)
    assert archived <= MAX_FILE
    assert sum(p.stat().st_size for p in names) + archived <= MAX_PHYSICAL_OUTPUTS
    save(ARTIFACT, raw)
    for directory in (OUTPUT, ARTIFACT.resolve().parent):
        descriptor = os.open(directory, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(descriptor)
        finally:
            os.close(descriptor)


def main():
    started = time.monotonic_ns()
    cpu_start = time.process_time_ns()
    os.umask(0o077)
    resource.setrlimit(resource.RLIMIT_CPU, (175, 180))
    resource.setrlimit(resource.RLIMIT_AS, (1 << 30, 1 << 30))
    resource.setrlimit(resource.RLIMIT_FSIZE, (MAX_FILE, MAX_FILE))
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
    signal.signal(signal.SIGALRM, budget_signal)
    signal.signal(signal.SIGXCPU, budget_signal)
    bootstrap_raw = (ROOT / "BOOTSTRAP_RECEIPT.json").read_bytes()
    bootstrap = json.loads(bootstrap_raw)
    remaining = 210 - (time.monotonic_ns() - bootstrap["bootstrap_entered_monotonic_ns"]) / 1e9
    assert remaining > 0
    signal.setitimer(signal.ITIMER_REAL, remaining)
    OUTPUT.mkdir(mode=0o700)
    counts = dict(zero_bank_initializations=0, compile_edit_entered=0, compile_edit_returned=0,
                  plan_entered=0, plan_returned=0, initial_plan_returned=0, replay_plan_returned=0,
                  apply_entered=0, apply_returned=0, upstream_bank_calls=0,
                  published_identity_checks=0, edits=0, keeps=0)
    state = {"compile_depth": 0, "apply_depth": 0, "row": 0, "weights": None}
    events = []
    event_bytes = 0
    candidates = []
    log = (OUTPUT / "PHYSICAL_CALLS.jsonl").open("xb", buffering=0)
    result = dict(schema="hepta.twig.transformer-rebuild.result.v1", status="FAILED",
                  counts=counts, scientific_forward_calls=0, games=0, optimizer_steps=0,
                  gradient_steps=0, author_model_calls=0, historical_rejected_turn_13_recreated=False)

    def event(kind, **fields):
        nonlocal event_bytes
        record = dict(sequence=len(events), kind=kind, row=state["row"],
                      elapsed_ns=time.monotonic_ns() - started, process_cpu_ns=time.process_time_ns() - cpu_start,
                      **fields)
        body = canonical(record)
        assert len(events) < 1024 and event_bytes + len(body) <= MAX_LOG
        reserve_output(len(body))
        assert log.write(body) == len(body)
        events.append(record)
        event_bytes += len(body)

    exit_code = 1
    try:
        protocol_path, expected_protocol = sys.argv[1:]
        protocol_raw = Path(protocol_path).read_bytes()
        assert sha(protocol_raw) == expected_protocol
        protocol = json.loads(protocol_raw)
        assert sha(Path(__file__).read_bytes()) == protocol["source_sha256"]
        assert protocol["execution_key"] == "wsp0b80-twig-transformer-rog-execute-v1"
        manifest = verify_inputs(protocol)
        assert sys.byteorder == "little" and sys.version_info[:3] == (3, 14, 4)
        assert len(os.sched_getaffinity(0)) == 1 and os.getpriority(os.PRIO_PROCESS, 0) >= 15
        for key, value in protocol["thread_environment"].items():
            assert os.environ.get(key) == value
        save(OUTPUT / "PROTOCOL.json", protocol_raw)
        save(OUTPUT / "INPUT_MANIFEST.json", (ROOT / "inputs/INPUT_MANIFEST.json").read_bytes())
        save(OUTPUT / "BOOTSTRAP_RECEIPT.json", bootstrap_raw)
        import numpy as np
        version = tuple(int(x) for x in np.__version__.split(".")[:3])
        assert (1, 26, 4) <= version < (3, 0, 0) and np.__version__ == "2.3.5"
        result["environment"] = dict(python=sys.version, numpy=np.__version__, platform=platform.platform(),
                                     byte_order=sys.byteorder, affinity=sorted(os.sched_getaffinity(0)),
                                     author_numpy_pin="1.26.4", compatibility_scope="predeclared range plus all 51 exact artifact identities")
        replay_path = ROOT / "inputs/reproducibility/twigformer/replay.py"
        spec = importlib.util.spec_from_file_location("hepta_twig_upstream_replay", replay_path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        import skillforge.wsp_editor as editor
        rows = []
        for line in (replay_path.parent / "trajectory.txt").read_text().splitlines():
            turn, action, digest = line.split()
            rows.append(dict(turn=int(turn), action=action, sha256=digest))
        assert len(rows) == 51 and sum(r["action"] == "edit" for r in rows) == 46
        original_plan, original_apply = editor.plan, editor.apply
        original_compile, original_bank, original_zeros = module.compile_edit, module.bank, module.zeros

        def observed_plan(*args, **kwargs):
            counts["plan_entered"] += 1
            phase = "apply_replay" if state["apply_depth"] else "initial"
            event("plan_entered", phase=phase)
            value = original_plan(*args, **kwargs)
            body = value.to_dict()
            counts["plan_returned"] += 1
            counts["replay_plan_returned" if state["apply_depth"] else "initial_plan_returned"] += 1
            event("plan_returned", phase=phase, plan_id=value.sha256,
                  parent_id=body["parent_id"], candidate_id=body["candidate_id"],
                  resources=body["resources"], numeric_profile=body["numeric_profile"],
                  rounded_values=body["rounding"]["changed"], status=body["status"])
            return value

        def observed_apply(*args, **kwargs):
            counts["apply_entered"] += 1
            state["apply_depth"] += 1
            event("apply_entered", plan_id=args[0].sha256)
            try:
                value = original_apply(*args, **kwargs)
                counts["apply_returned"] += 1
                event("apply_returned", candidate_id=value.sha256)
                return value
            finally:
                state["apply_depth"] -= 1

        def observed_compile(kind, weights, source):
            row = rows[state["row"]]
            assert row["action"] == "edit"
            assert source == (replay_path.parent / ("turn-%02d.wspl" % row["turn"])).read_text(encoding="utf8")
            counts["compile_edit_entered"] += 1
            state["compile_depth"] += 1
            event("compile_edit_entered", turn=row["turn"], source_sha256=sha(source.encode()))
            try:
                output, edit = original_compile(kind, weights, source)
                counts["compile_edit_returned"] += 1
                state["weights"] = output
                event("compile_edit_returned", turn=row["turn"], plan_id=edit.sha256)
                return output, edit
            finally:
                state["compile_depth"] -= 1

        def observed_bank(kind, weights):
            value = original_bank(kind, weights)
            counts["upstream_bank_calls"] += 1
            if not state["compile_depth"]:
                row = rows[state["row"]]
                record = dict(**row, actual_sha256=value.sha256, equal=value.sha256 == row["sha256"])
                candidates.append(record)
                event("published_identity", **record)
                assert record["equal"]
                counts["published_identity_checks"] += 1
                counts["edits" if row["action"] == "edit" else "keeps"] += 1
                state["row"] += 1
            return value

        def observed_zeros(kind):
            counts["zero_bank_initializations"] += 1
            value = original_zeros(kind)
            state["weights"] = value
            return value

        editor.plan = module.plan = observed_plan
        editor.apply = module.apply = observed_apply
        module.compile_edit, module.bank, module.zeros = observed_compile, observed_bank, observed_zeros
        stdout = io.StringIO()
        event("upstream_main_entered")
        with contextlib.redirect_stdout(stdout):
            module.main()
        event("upstream_main_returned")
        text = stdout.getvalue()
        assert len(text.encode()) <= 4096
        save(OUTPUT / "UPSTREAM_STDOUT.txt", text.encode())
        assert counts == dict(zero_bank_initializations=1, compile_edit_entered=46, compile_edit_returned=46,
                              plan_entered=92, plan_returned=92, initial_plan_returned=46, replay_plan_returned=46,
                              apply_entered=46, apply_returned=46, upstream_bank_calls=143,
                              published_identity_checks=51, edits=46, keeps=5)
        assert state["row"] == 51 and rows[-1]["sha256"] == protocol["expected_final_artifact_sha256"]
        final = sparse_roundtrip(np, state["weights"], {"original_bank": original_bank}, rows[-1]["sha256"])
        save(OUTPUT / "CANDIDATE_IDENTITIES.json", dict(schema="hepta.twig.published-candidates.v1", records=candidates))
        result.update(status="ALL_51_PUBLISHED_IDENTITIES_REBUILT", final=final,
                      input_files=len(manifest["files"]), source_sha256=protocol["source_sha256"],
                      protocol_sha256=expected_protocol, compiler_implementation_id=editor.implementation_id(),
                      original_main_invocations=1, final_sparse_roundtrip_bank_calls=1,
                      parent_graph="opaque Go transformer v1; no inference semantic or quality test")
        exit_code = 0
    except BaseException as exc:
        result["error"] = dict(type=type(exc).__name__, message=str(exc)[:2000],
                               traceback=traceback.format_exc(limit=8)[-8000:])
        result["completed_candidate_records"] = candidates
    finally:
        log.flush()
        os.fsync(log.fileno())
        log.close()
        result["physical_call_log"] = dict(events=len(events), bytes=event_bytes,
                                            sha256=sha((OUTPUT / "PHYSICAL_CALLS.jsonl").read_bytes()))
        result["measurements_before_result_and_zip"] = dict(
            main_cpu_seconds=(time.process_time_ns() - cpu_start) / 1e9,
            main_wall_seconds=(time.monotonic_ns() - started) / 1e9,
            whole_pid_cpu_seconds=time.process_time(), max_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        save(OUTPUT / "RESULT.json", result)
        package()
        print(json.dumps({"status": result["status"], "counts": counts,
                          "artifact": str(ARTIFACT), "bytes": ARTIFACT.stat().st_size,
                          "sha256": sha(ARTIFACT.read_bytes()),
                          "whole_pid_cpu_after_archive_fsync_seconds": time.process_time(),
                          "main_wall_after_archive_fsync_seconds": (time.monotonic_ns() - started) / 1e9,
                          "bootstrap_and_main_wall_after_archive_fsync_seconds":
                          (time.monotonic_ns() - bootstrap["bootstrap_entered_monotonic_ns"]) / 1e9},
                         sort_keys=True), flush=True)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
