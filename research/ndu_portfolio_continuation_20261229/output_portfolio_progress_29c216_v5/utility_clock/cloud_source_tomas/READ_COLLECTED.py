"""Saved byte/lineage collector. No original utility or carrier imports."""
import argparse
import hashlib
import io
import json
import math
import os
from pathlib import Path
import resource
import signal
import stat
import time
import zipfile

TASK = "ndu-objective-clock-colab-29c21622-tomas-v1"
MF = "57fb325547853e7ff9ea599191bbdf6c3c6fcc56cbb54a943928efbb3481ffa1"
PART, COUNT = 3 << 20, 12
RECORD = 128 << 10
ARTIFACTS = {"UTILITY.part%02d" % i for i in range(COUNT)} | {
    "UTILITY.manifest.json", "UTILITY.STATE.json",
    "hepta-input-attestation.json", "hepta-process-resources.json"}


def require(ok, code):
    if ok is not True:
        raise ValueError(code)


def same(a, b):
    if type(a) is not type(b):
        return False
    if type(a) is dict:
        return set(a) == set(b) and all(same(a[k], b[k]) for k in a)
    if type(a) is list:
        return len(a) == len(b) and all(same(x, y) for x, y in zip(a, b))
    return type(a) in (str, int, bool, type(None), float) and a == b


def decode(raw, floats=False):
    def pairs(items):
        out = {}
        for k, v in items:
            require(k not in out, "duplicate key"); out[k] = v
        return out
    def number(s):
        require(floats, "float outside integer metadata")
        value = float(s)
        require(math.isfinite(value), "nonfinite number")
        return value
    def reject(_):
        raise ValueError("nonfinite constant")
    return json.loads(raw, object_pairs_hook=pairs, parse_float=number, parse_constant=reject)


def fingerprint(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def read(path, cap):
    require(path.is_absolute() and path == path.resolve(), "canonical input path")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        s = os.fstat(fd)
        require(stat.S_ISREG(s.st_mode) and s.st_nlink == 1 and 0 <= s.st_size <= cap, "regular input cap")
        chunks, left = [], cap + 1
        while left:
            b = os.read(fd, min(left, 65536))
            if not b:
                break
            chunks.append(b); left -= len(b)
        raw = b"".join(chunks)
        f = lambda z: [z.st_dev, z.st_ino, z.st_size, z.st_mtime_ns, z.st_ctime_ns, z.st_nlink]
        require(len(raw) == s.st_size and len(raw) <= cap and f(s) == f(os.fstat(fd)) == f(path.lstat()),
                "complete input EOF and token")
        return raw, f(s)
    finally:
        os.close(fd)


def unpack(raw, maximum):
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        entries = z.infolist()
        names = [x.filename for x in entries]
        require(len(entries) <= maximum and len(names) == len(set(names)) and not z.comment,
                "complete archive names")
        out = {}
        for item in entries:
            require(item.compress_type == zipfile.ZIP_STORED and not item.flag_bits & 1
                    and not item.is_dir() and stat.S_ISREG(item.external_attr >> 16)
                    and not item.filename.startswith("/") and "\\" not in item.filename
                    and all(x not in ("", ".", "..") for x in item.filename.split("/"))
                    and len(item.filename.encode()) <= 512 and item.file_size <= 2 << 20,
                    "bounded ordinary member")
            b = z.read(item)
            require(len(b) == item.file_size, "member EOF/CRC")
            out[item.filename] = b
        return out


def source_zip(raw, expected):
    bodies = unpack(raw, 64)
    mf = bodies["SOURCE_MANIFEST.json"]
    require(fingerprint(mf)["sha256"] == expected, "frozen manifest")
    manifest = decode(mf)
    require(type(manifest["files"]) is dict
            and set(bodies) == set(manifest["files"]) | {"SOURCE_MANIFEST.json"}, "source closure")
    for name, p in manifest["files"].items():
        require(same(fingerprint(bodies[name]), p), "source member full pin")
    return bodies


def current_source():
    root = Path(__file__).resolve().parent
    manifest, state = read(root / "SOURCE_MANIFEST.json", 65536)
    mf = decode(manifest)
    require(type(mf["files"]) is dict and len(mf["files"]) <= 63, "current source manifest")
    wanted = set(mf["files"]) | {"SOURCE_MANIFEST.json"}
    found = set()
    for p in root.rglob("*"):
        require(not p.is_symlink(), "no source symlink")
        if p.is_file():
            found.add(p.relative_to(root).as_posix())
        else:
            require(p.is_dir(), "source path type")
    require(found == wanted, "current complete source namespace")
    rows = {"SOURCE_MANIFEST.json": {"pin": fingerprint(manifest), "token": state}}
    for name, expected in mf["files"].items():
        b, t = read(root / name, 256 << 10)
        require(same(fingerprint(b), expected), "current complete source byte pin")
        rows[name] = {"pin": fingerprint(b), "token": t}
    return rows


def check(artifacts, router_path, stdout_path, stderr_path):
    own_before = current_source()
    require({p.name for p in artifacts.iterdir()} == ARTIFACTS, "all sixteen collected artifacts")
    raw, saved = {}, {}
    for name in sorted(ARTIFACTS):
        b, t = read(artifacts / name, PART if ".part" in name else RECORD)
        raw[name] = b; saved[name] = {"pin": fingerprint(b), "token": t}
    m, state = decode(raw["UTILITY.manifest.json"]), decode(raw["UTILITY.STATE.json"])
    require(m["schema"] == "objective-clock-colab-parts-v1" and m["complete"] is True
            and m["single_disk_zip"] is True and m["third_full_archive_file_created"] is False
            and same(m["split_bytes"], PART) and same(m["logical_cap"], PART * COUNT)
            and type(m["parts"]) is list and len(m["parts"]) == COUNT, "split contract")
    logical = bytearray()
    length = m["logical"]["bytes"]
    require(type(length) is int and 0 < length <= PART * COUNT, "logical byte count")
    for i, row in enumerate(m["parts"]):
        name = "UTILITY.part%02d" % i
        require(set(row) == {"ordinal", "name", "offset", "pin", "token"}
                and same(row["ordinal"], i) and row["name"] == name and same(row["offset"], i * PART)
                and same(fingerprint(raw[name]), row["pin"])
                and len(raw[name]) == min(PART, max(0, length - i * PART))
                and type(row["token"]) is list and len(row["token"]) == 6
                and all(type(v) is int and v >= 0 for v in row["token"]), "every part, including empty")
        logical.extend(raw[name])
    require(same(fingerprint(logical), m["logical"]), "whole logical stream")
    bodies = unpack(logical, 96)
    require(set(bodies) == set(m["members"]), "whole member map")
    for name, b in bodies.items():
        require(same(fingerprint(b), m["members"][name]["pin"]), "every saved member body")
    require(state["schema"] == "objective-clock-colab-state-v1" and state["passed"] is True
            and state["task"] == TASK and state["utility_source_manifest_sha256"] == MF
            and state["root_actual_admission"] is None and state["mechanical_binding_only"] is True
            and state["cloud_release_claimed"] is False and state["errors"] == []
            and same(state["archive"], {"manifest": fingerprint(raw["UTILITY.manifest.json"]),
                                       "logical": m["logical"]}), "successful adapter close")
    plan = decode(bodies["inputs/ROOT_PLAN.json"])
    require(plan["carrier_manifest_sha256"] == own_before["SOURCE_MANIFEST.json"]["pin"]["sha256"],
            "collector and cloud carrier same frozen source generation")
    carrier = source_zip(bodies["inputs/CARRIER_SOURCE.zip"], plan["carrier_manifest_sha256"])
    require(same(fingerprint(bodies["inputs/CARRIER_SOURCE.zip"]), plan["carrier_source_archive"])
            and same(fingerprint(carrier["COLAB_ENTRY.py"]), plan["entry"])
            and carrier["COLAB_ENTRY.py"] == bodies["runtime/COLAB_ENTRY.actual.py"], "actual carrier source")
    original = source_zip(carrier["provenance/UTILITY_SOURCE.zip"], MF)
    require(len(original) == 17 and all(bodies["utility_source/" + n] == b for n, b in original.items()),
            "all original utility source bytes")
    before = decode(bodies["meta/UTILITY_SOURCE_BEFORE.json"])
    require(same(before, decode(bodies["meta/UTILITY_SOURCE_AFTER.json"]))
            and same(before, decode(bodies["meta/UTILITY_SOURCE_FINAL_AFTER.json"]))
            and same(decode(bodies["meta/CARRIER_INPUT_SOURCE_BEFORE.json"]),
                     decode(bodies["meta/CARRIER_INPUT_SOURCE_AFTER.json"])), "complete stable source/input tokens")
    require(set(before) == set(original), "source snapshot closure")
    for name, b in original.items():
        require(same(fingerprint(b), before[name]["pin"]), "source snapshot pins")
    pids = []
    role_names = {
        "producer": {"SOURCE_BEFORE.json", "ROOT_REVIEW.original.json", "SOURCE_MANIFEST.original.json",
                     "FIXED_INPUTS.original.json", "MUTATIONS.original.json", "CASES.jsonl", "NEGATIVES.jsonl",
                     "SOURCE_AFTER.json", "RESULT.json", "INDEX.json", "RECEIPT.json"},
        "reader": {"SOURCE_BEFORE.json", "ROOT_REVIEW.original.json", "SOURCE_MANIFEST.original.json",
                   "PRODUCER_FILES.json", "SOURCE_AFTER.json", "RESULT.json", "INDEX.json", "RECEIPT.json"}}
    for role in ("producer", "reader"):
        names = {n[len(role)+1:] for n in bodies if n.startswith(role + "/")}
        require(names == role_names[role], "complete original role namespace")
        get = lambda n: bodies[role + "/" + n]
        index, receipt, result = (decode(get(n)) for n in ("INDEX.json", "RECEIPT.json", "RESULT.json"))
        require(set(index) == {"files", "reserved_bytes"} and type(index["reserved_bytes"]) is int
                and set(index["files"]) | {"INDEX.json", "RECEIPT.json"} == names
                and index["reserved_bytes"] == sum(len(get(n)) for n in index["files"]), "full role index")
        for name, p in index["files"].items():
            require(same(fingerprint(get(name)), p), "all role body pins")
        require(same(receipt, {"passed": True, "mode": role, "task": "objective-clock-semantics-reference-29c21622-v1",
                              "source_manifest_sha256": MF, "index": fingerprint(get("INDEX.json"))}),
                "exact role receipt")
        require(same(decode(get("SOURCE_BEFORE.json")), before)
                and same(decode(get("SOURCE_AFTER.json")), before)
                and get("SOURCE_MANIFEST.original.json") == original["SOURCE_MANIFEST.json"], "role source before/after")
        require(get("ROOT_REVIEW.original.json") == bodies["meta/ROOT_" + role.upper() + "_REVIEW.derived.json"],
                "exact mechanically derived approval bytes")
        life = decode(bodies["meta/" + role + ".LIFECYCLE.json"])
        normal = decode(bodies["meta/" + role + ".NORMAL.json"])
        require(same(life["normal"], normal) and life["complete"] is True
                and same(life["returncode"], 0) and life["term_sent"] is False and life["kill_sent"] is False
                and life["error"] is None and life["h_scheduler_observation_claimed"] is False
                and type(life["pid"]) is int and life["pid"] > 0
                and type(life["started_ns"]) is int and type(life["ended_ns"]) is int
                and life["ended_ns"] >= life["started_ns"], "actual child lifecycle")
        pids.append(life["pid"])
        require(set(life["streams"]) == {"stdout", "stderr"}, "both full streams")
        for stream in ("stdout", "stderr"):
            b = bodies["logs/" + role + "." + stream]; row = life["streams"][stream]
            require(set(row) == {"seen", "stored", "eof", "pin"}
                    and type(row["seen"]) is int and type(row["stored"]) is int
                    and 0 <= row["seen"] == row["stored"] == len(b) <= 2 << 20
                    and row["eof"] is True and same(row["pin"], fingerprint(b)), "strict complete child log")
        require(same(decode(bodies["logs/" + role + ".stdout"]),
                     {"passed": True, "mode": role, "result": fingerprint(get("RESULT.json")),
                      "index": fingerprint(get("INDEX.json"))}), "stdout/receipt join")
        require(result["passed"] is True and same(result["positive_cases"], 14)
                and same(result["negative_cases"], 16) and same(result["independent_case_checks"], 30)
                and result["root_actual_admission"] is None, "registered role result")
    require(pids[0] != pids[1], "fresh independent process identities")

    flags = {"exact_sources_and_inputs_reviewed", "mechanical_reader_binding_authorized",
             "full_preservation_and_resources_reviewed", "private_cpu600_account_request_reviewed"}
    require(set(plan) == {"schema", "task", "approved", "flags", "provider", "account", "profile",
                         "carrier_manifest_sha256", "carrier_source_archive", "entry",
                         "utility_source_manifest_sha256", "utility_source_archive", "future_actual"}
            and plan["schema"] == "objective-clock-colab-root-plan-v1"
            and plan["profile"] == "private-ml-cpu600-as16g-art96m-v1"
            and plan["utility_source_manifest_sha256"] == MF
            and same(plan["utility_source_archive"], fingerprint(carrier["provenance/UTILITY_SOURCE.zip"]))
            and plan["approved"] is True and plan["task"] == TASK and plan["provider"] == "colab"
            and plan["account"] == "tomas" and set(plan["flags"]) == flags
            and all(plan["flags"][k] is True for k in flags) and plan["future_actual"] is None,
            "root exact-rule preauthorization")
    pg = decode(bodies["meta/PRODUCER_MECHANICAL_GATE.json"])
    rg = decode(bodies["meta/READER_MECHANICAL_GATE.json"])
    binding = decode(bodies["meta/MECHANICAL_READER_BINDING.json"])
    pr = decode(bodies["meta/ROOT_PRODUCER_REVIEW.derived.json"])
    rr = decode(bodies["meta/ROOT_READER_REVIEW.derived.json"])
    require(same(pr, {"schema": "objective-clock-root-review-v1", "approved": True, "mode": "producer",
                     "task": "objective-clock-semantics-reference-29c21622-v1",
                     "source_manifest_sha256": MF, "producer": None}), "derived producer rule")
    require(same(rr, {**pr, "mode": "reader", "producer": {
                "path": pg["path"], "index_sha256": pg["index"]["sha256"],
                "receipt_sha256": pg["receipt"]["sha256"]}}), "actual mechanical reader identity")
    require(binding["schema"] == "objective-clock-mechanical-binding-v1"
            and same(binding["root_plan"], fingerprint(bodies["inputs/ROOT_PLAN.json"]))
            and same(binding["producer_gate"], fingerprint(bodies["meta/PRODUCER_MECHANICAL_GATE.json"]))
            and same(binding["reader_review"], fingerprint(bodies["meta/ROOT_READER_REVIEW.derived.json"]))
            and binding["root_future_actual_observation_claimed"] is False, "mechanical/actual scope")
    original_resource = decode(bodies["runtime/PROCESS_RESOURCES.original.json"])
    work = str(Path(pg["path"]).parent.parent)
    for role, gate, review in (("producer", pg, pr), ("reader", rg, rr)):
        require(gate["role"] == role and gate["path"] == work + "/raw/" + role
                and gate["source_tokens_equal"] is True, "same runtime role paths")
        for name, entry in gate["inventory"].items():
            require(same(entry, m["members"][role + "/" + name]), "gate original pin and cloud token")
        require(set(gate["inventory"]) == role_names[role], "whole gate inventory")
        normal = decode(bodies["meta/" + role + ".NORMAL.json"])
        script = "run_reference.py" if role == "producer" else "read_saved.py"
        review_name = "ROOT_" + role.upper() + "_REVIEW.derived.json"
        argv = [original_resource["python_executable"], "-E", "-s", "-S", "-B", "-u",
                work + "/raw/utility_source/" + script, "--out", gate["path"], "--source-sha", MF,
                "--review", work + "/raw/meta/" + review_name,
                "--review-sha", fingerprint(bodies["meta/" + review_name])["sha256"]]
        if role == "reader":
            argv += ["--producer", pg["path"]]
        require(same(normal, {"role": role, "argv": argv, "cwd": work, "shell": False,
                             "new_session": True, "timeout_seconds": 20, "term_to_kill_seconds": 2,
                             "source_manifest_sha256": MF}), "exact original role invocation")
    p_result, r_result = decode(bodies["producer/RESULT.json"]), decode(bodies["reader/RESULT.json"])
    require(same(p_result["construction_counts"], {"root_constructions": 3, "row_calls": 23,
                 "graph_evaluations": 13, "node_rows": 54, "nominal_paths": 27})
            and same(r_result["root_constructions"], 0) and same(r_result["producer_imports"], 0)
            and same(p_result["positive_relations"], r_result["positive_relations"])
            and same(p_result["negative_rejections"], r_result["negative_rejections"]), "both complete result relations")
    for n, key, count in (("CASES.jsonl", "cases", 14), ("NEGATIVES.jsonl", "mutations", 16)):
        rows = bodies["producer/" + n].splitlines(keepends=True)
        require(len(rows) == count and all(x.endswith(b"\n") and len(x) <= RECORD for x in rows),
                "full original registered streams")
        for row in rows:
            decode(row)
    require(bodies["producer/FIXED_INPUTS.original.json"] == original["FIXED_INPUTS.json"]
            and bodies["producer/MUTATIONS.original.json"] == original["MUTATIONS.json"], "original input bytes")
    pf = decode(bodies["reader/PRODUCER_FILES.json"])
    require(pf["path"] == pg["path"] and same(pf["before"], pg["inventory"])
            and same(pf["after"], pg["inventory"]), "reader whole producer bytes/tokens")
    router_raw, router_token = read(router_path, 4 << 20)
    router = decode(router_raw, floats=True)
    require(router["schema"] == "hepta-compute-job-v1" and router["request_id"] == TASK
            and router["provider"] == "colab" and router["account"] == "tomas"
            and router["state"] == "COLLECTED" and router["outcome"]["compute_succeeded"] is True
            and router["outcome"]["provider_terminal_state"] == "succeeded",
            "actual collected successful router record")
    require(router["provision_key"] == "hc-" + hashlib.sha256(TASK.encode()).hexdigest()[:40],
            "original provision key")
    allocation, release = router["receipts"]["allocate"], router["receipts"]["release"]
    require(allocation["key"] == router["provision_key"] and allocation["owned_runtime"] is True
            and same(allocation["runtime_submit_attempts"], 1)
            and allocation["phase"] in ("runtime_ready", "kernel_ready", "bound")
            and release["key"] == router["provision_key"] and release["phase"] == "released"
            and all(router["effects"][x]["status"] == "confirmed" for x in
                    ("allocate", "bind", "submit_local", "run", "release")), "one owned allocation and original release")
    observation = router["receipts"]["observation"]
    require(observation["state"] == "succeeded" and observation["cloud_execution_stopped"] is True,
            "stopped actual cloud child")
    intent, execution = router["intent"], router["private_input_execution"]
    require(intent["requested_provider"] == "colab" and intent["requested_account"] == "tomas"
            and intent["accelerator"] == "cpu" and same(intent["timeout"], 600)
            and intent["colab_resource_profile"] == "private-ml-cpu600-as16g-art96m-v1"
            and set(intent["artifacts"]) == ARTIFACTS and len(intent["artifacts"]) == 16
            and intent["source_sha256"] == fingerprint(carrier["COLAB_ENTRY.py"])["sha256"],
            "exact actual private CPU600 plan")
    require(type(router["outputs"]["files"]) is list
            and len(router["outputs"]["files"]) == 16 and router["outputs"]["missing_expected_artifacts"] == [],
            "all expected fetched artifacts")
    mapped = {}
    for row in router["outputs"]["files"]:
        require(row["name"] not in mapped and row["name"] in ARTIFACTS
                and type(row["bytes"]) is int
                and same({"bytes": row["bytes"], "sha256": row["sha256"]}, fingerprint(raw[row["name"]])),
                "router whole artifact pin")
        mapped[row["name"]] = row
    att = decode(raw["hepta-input-attestation.json"])
    res = decode(raw["hepta-process-resources.json"])
    require(same(res, original_resource), "original resource attestation unchanged")
    att_before = decode(bodies["runtime/INPUT_ATTESTATION.before.original.json"])
    require(same(att, {**att_before, "all_file_bytes_unchanged_after_child": True})
            and att["all_file_bytes_verified_before_child"] is True
            and att["router_binding"]["task_id"] == TASK
            and att["router_binding"]["intent_sha256"] == router["digest"]
            and att["router_binding"]["account_identity_sha256"] == router["account_identity_sha256"]
            and att["manifest_sha256"] == intent["private_input_manifest_sha256"]
            and all(att[k] == execution[k] == res["identity"][k] for k in
                    ("job_id", "payload_sha256", "endpoint", "kernel_id", "session_id")),
            "exact private input/owner attestations")
    require(router["input_verification"]["state"] == "all_private_bytes_verified_before_and_after_child"
            and router["input_verification"]["sha256"] == fingerprint(raw["hepta-input-attestation.json"])["sha256"]
            and router["input_verification"]["resource_receipt_sha256"] ==
                fingerprint(raw["hepta-process-resources.json"])["sha256"], "official final input verification")
    external = {}
    for stream, path in (("stdout", stdout_path), ("stderr", stderr_path)):
        b, t = read(path, 8 << 20)
        row = router["outputs"]["logs"][stream]
        require(row["complete"] is True and type(row["bytes"]) is int
                and same({"bytes": row["bytes"], "sha256": row["sha256"]}, fingerprint(b)),
                "full external cloud stream")
        external[stream] = {"pin": fingerprint(b), "token": t}
    for name, old in saved.items():
        b, t = read(artifacts / name, PART if ".part" in name else RECORD)
        require(same(old, {"pin": fingerprint(b), "token": t}), "all downloaded artifacts stable")
    require(read(router_path, 4 << 20) == (router_raw, router_token), "router original stable")
    own_after = current_source()
    require(same(own_before, own_after), "complete collector source before/after")
    return {"schema": "objective-clock-colab-collected-readback-v1", "passed": True,
            "task": TASK, "logical_archive": m["logical"], "member_count": len(bodies),
            "artifact_count": 16, "source_manifest_sha256": MF, "router": fingerprint(router_raw),
            "external_streams": external, "all_members": {n: fingerprint(b) for n, b in bodies.items()},
            "byte_and_lineage_only": True, "new_math_calls": 0,
            "fresh_saved_math_evidence": fingerprint(bodies["reader/RESULT.json"]),
            "collector_source_before": own_before, "collector_source_after": own_after,
            "root_h_process_admission": None, "root_actual_admission": None}


def main():
    started = time.monotonic_ns()
    deadline = [started + 60 * 10**9]
    def hard(_s, _f):
        os._exit(124)
    def close():
        mask = {signal.SIGALRM, signal.SIGXCPU, signal.SIGXFSZ}
        old = signal.pthread_sigmask(signal.SIG_BLOCK, mask)
        try:
            deadline[0] = min(deadline[0], started + 60 * 10**9, time.monotonic_ns() + 15 * 10**9)
            for s in mask:
                signal.signal(s, hard)
            left = deadline[0] - time.monotonic_ns()
            if left <= 0:
                hard(None, None)
            signal.setitimer(signal.ITIMER_REAL, left / 10**9)
        finally:
            signal.pthread_sigmask(signal.SIG_SETMASK, old)
    def alarm(s, f):
        close()
        raise TimeoutError("Saved structural readback work deadline")
    for s in (signal.SIGALRM, signal.SIGXCPU, signal.SIGXFSZ):
        signal.signal(s, alarm)
    left = started + 45 * 10**9 - time.monotonic_ns()
    if left <= 0:
        alarm(None, None)
    signal.setitimer(signal.ITIMER_REAL, left / 10**9)
    resource.setrlimit(resource.RLIMIT_CPU, (30, 45))
    resource.setrlimit(resource.RLIMIT_AS, (256 << 20,) * 2)
    resource.setrlimit(resource.RLIMIT_FSIZE, (4 << 20,) * 2)
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
    p = argparse.ArgumentParser()
    for n in ("artifacts", "router", "stdout", "stderr", "out"):
        p.add_argument("--" + n, required=True)
    args = p.parse_args()
    out = Path(args.out)
    require(out.is_absolute() and out == out.resolve(), "canonical create-only output")
    out.mkdir(mode=0o700)
    report, exitcode = None, 1
    try:
        report = check(Path(args.artifacts), Path(args.router), Path(args.stdout), Path(args.stderr))
        exitcode = 0
    except Exception as exc:
        close()
        report = {"schema": "objective-clock-colab-collected-readback-v1", "passed": False,
                  "error_type": type(exc).__name__, "message": str(exc)[:4000],
                  "root_actual_admission": None}
    finally:
        close()
        raw = (json.dumps(report, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
        require(len(raw) <= 128 << 10, "bounded report")
        fd = os.open(out / "RESULT.json", os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        try:
            view = memoryview(raw)
            while view:
                n = os.write(fd, view); require(n > 0, "whole report"); view = view[n:]
            os.fsync(fd)
        finally:
            os.close(fd)
        for path in (out, out.parent):
            fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
            try:
                os.fsync(fd)
            finally:
                os.close(fd)
        print(json.dumps({"passed": exitcode == 0, "result": fingerprint(raw)}, sort_keys=True), flush=True)
    return exitcode


if __name__ == "__main__":
    raise SystemExit(main())


