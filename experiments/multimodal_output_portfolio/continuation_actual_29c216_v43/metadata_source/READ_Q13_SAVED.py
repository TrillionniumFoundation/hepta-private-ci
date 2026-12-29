#!/usr/bin/env python3
"""Read saved Q13 R2 bytes only. No imports of candidate/worker/qualification."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path, PurePosixPath
import resource
import signal
import stat
import sys
import time
import traceback
import zipfile

ARCHIVE_PIN = {"bytes": 1870168, "sha256": "141553b874d3de0ef11cd30d5b25189402711a2f6c9c76de5b72d6c15faa9ba4"}
RECEIPT_PIN = {"bytes": 193012, "sha256": "7ffccb61c412670caa3326657a7572849273b8bd17af6287ac18fd7cb429c5fc"}
BINDING_PIN = {"bytes": 3643, "sha256": "ff191b4aec0919e8b6da39cb6f7273d6fba6be5e9bd9a031ee129a414fb3ebbc"}
MF_SHA = "0808b2e24ae300e8600efca6c31103d801550d984c9cf9f99ed25a28787a64e1"
OUTPUT_ORIGIN = "/home/qian/HeptaRuntimeTasks/ndu-hia-q13-block-29c21622-v1r2/actual_once_v1r2"
KEY = "ndu-hia-q13-block-29c21622-v1r2-first"
MAX_RAW = 128 * 1024 * 1024
RESULT_BYTES = 87623
MEMBERS = 1395

def need(ok, message):
    if not ok:
        raise ValueError(message)

def wire(v):
    return json.dumps(v, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode()

def same(a, b):
    return wire(a) == wire(b)

def pin(b):
    return {"bytes": len(b), "sha256": sha256(b).hexdigest()}

def token(s):
    return (s.st_dev, s.st_ino, s.st_mode, s.st_size, s.st_mtime_ns, s.st_ctime_ns)

def pairs(rows):
    out = {}
    for key, value in rows:
        need(key not in out, "Duplicate JSON key")
        out[key] = value
    return out

def decode(raw):
    def reject(v):
        raise ValueError("Nonfinite JSON constant " + v)
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=reject)

class Deadline:
    def __init__(self):
        self.start = time.monotonic()
        self.end = self.start + 75
        self.close = None
        self.expired = False
        signal.signal(signal.SIGALRM, self.alarm)
        signal.setitimer(signal.ITIMER_REAL, 60)
    def alarm(self, signum, frame):
        if self.close is not None:
            os._exit(124)
        self.expired = True
        self.begin()
        raise TimeoutError("Saved-only read work deadline")
    def begin(self):
        if self.close is None:
            now = time.monotonic()
            self.expired = self.expired or now >= self.start + 60
            self.close = min(self.end, now + 15)
        self.check()
    def check(self):
        if time.monotonic() >= (self.close if self.close is not None else self.start + 60):
            if self.close is None:
                self.alarm(signal.SIGALRM, None)
            os._exit(124)
        if self.close is not None:
            signal.setitimer(signal.ITIMER_REAL, self.close - time.monotonic())

def safe_path(name):
    need(type(name) is str and name and str(PurePosixPath(name)) == name and
         not PurePosixPath(name).is_absolute() and
         all(p not in ("", ".", "..") for p in PurePosixPath(name).parts), "Canonical member path")

def open_input(path):
    need(path.is_absolute() and path.resolve(strict=True) == path and not path.is_symlink(),
         "Canonical existing non-symlink input")
    before = path.stat()
    need(stat.S_ISREG(before.st_mode), "Regular saved input")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC | os.O_NONBLOCK)
    need(token(before) == token(os.fstat(fd)), "Opened input identity")
    return fd, before

def read_input(path, maximum, deadline):
    fd, before = open_input(path)
    try:
        need(before.st_size <= maximum, "Bounded saved input")
        chunks = []
        n = 0
        while n < before.st_size:
            deadline.check()
            data = os.read(fd, min(65536, before.st_size - n))
            need(bool(data), "Complete saved input")
            chunks.append(data); n += len(data)
        need(os.read(fd, 1) == b"", "Saved input EOF")
        need(token(before) == token(os.fstat(fd)) == token(path.stat()), "Saved input stable")
        return b"".join(chunks)
    finally:
        os.close(fd)

def sync_dir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)

def write(path, value, deadline):
    deadline.check()
    raw = wire(value) + b"\n"
    need(len(raw) <= 4 * 1024 * 1024, "Small saved-reader output")
    with path.open("xb") as f:
        f.write(raw); f.flush(); os.fsync(f.fileno())
    sync_dir(path.parent)
    return pin(raw)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--receipt", type=Path, required=True)
    parser.add_argument("--source-manifest", type=Path, required=True)
    parser.add_argument("--binding", type=Path, required=True)
    parser.add_argument("--result-original", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    deadline = Deadline()
    resource.setrlimit(resource.RLIMIT_AS, (512 * 1024 * 1024,) * 2)
    resource.setrlimit(resource.RLIMIT_CPU, (50, 60))
    resource.setrlimit(resource.RLIMIT_FSIZE, (8 * 1024 * 1024,) * 2)
    need(args.output.is_absolute() and args.output.parent.resolve(strict=True) == args.output.parent,
         "Canonical output parent")
    args.output.mkdir(mode=0o700)
    sync_dir(args.output.parent)
    write(args.output / "REQUEST.json", {k: None if v is None else str(v) for k,v in vars(args).items()}, deadline)
    report = {"passed": False, "scope": "complete saved archive integrity and recorded relation checks",
              "candidate_imports": 0, "candidate_calls": 0, "new_numerical_evaluations": 0,
              "external_normal_reaudited": False, "independent_numerical_oracle_recomputed": False}
    journal = (args.output / "CHECKS.jsonl").open("xb")
    checks = 0
    def check(ok, label):
        nonlocal checks
        deadline.check()
        need(ok, label)
        journal.write(wire({"check": checks, "label": label}) + b"\n")
        checks += 1
        if checks % 64 == 0:
            journal.flush(); os.fsync(journal.fileno())
    try:
        receipt_raw = read_input(args.receipt, 2*1024*1024, deadline)
        check(pin(receipt_raw) == RECEIPT_PIN, "Exact actual receipt original")
        receipt = decode(receipt_raw)
        check(receipt["passed"] is True and receipt["closing_deadline_extension"] is False, "Saved successful receipt")
        check(same(receipt["archive"], ARCHIVE_PIN), "Receipt actual archive pin")
        source_raw = read_input(args.source_manifest, 1024*1024, deadline)
        check(sha256(source_raw).hexdigest() == MF_SHA, "Exact R2 frozen source manifest")
        source = decode(source_raw)
        source_rows = source["files"]
        source_map = {r["path"]: {k:r[k] for k in ("bytes","sha256")} for r in source_rows}
        check(len(source_rows) == len(source_map) == 98, "Full 98 payload source inventory")
        binding_raw = read_input(args.binding, 2*1024*1024, deadline)
        check(pin(binding_raw) == BINDING_PIN, "Exact actual submitted binding")
        binding = decode(binding_raw)
        check(binding["output"] == OUTPUT_ORIGIN and binding["source_manifest_sha256"] == MF_SHA
              and binding["normal_request"]["idempotency_key"] == KEY, "Exact actual output/key/source")
        archive_fd, initial_stat = open_input(args.archive)
        with os.fdopen(archive_fd, "rb") as archive_file:
            check(initial_stat.st_size == ARCHIVE_PIN["bytes"], "Exact actual ZIP length")
            whole = sha256()
            while True:
                deadline.check(); data = archive_file.read(65536)
                if not data: break
                whole.update(data)
            check(whole.hexdigest() == ARCHIVE_PIN["sha256"], "Whole actual ZIP SHA256/EOF")
            check(token(initial_stat) == token(os.fstat(archive_file.fileno())), "Stable original ZIP descriptor")
            archive_file.seek(0)
            members = receipt["members"]
            check(type(members) is list and len(members) == MEMBERS, "Complete 1395-member receipt")
            rows = {}
            total = 0
            for row in members:
                check(type(row) is dict and set(row) == {"path","bytes","sha256"}, "Exact member descriptor shape")
                safe_path(row["path"])
                check(row["path"] not in rows and type(row["bytes"]) is int and 0 <= row["bytes"] <= MAX_RAW,
                      "Unique bounded member")
                check(type(row["sha256"]) is str and len(row["sha256"]) == 64
                      and all(c in "0123456789abcdef" for c in row["sha256"]), "Member digest format")
                total += row["bytes"]; rows[row["path"]] = row
            check(total <= MAX_RAW, "Original 128 MiB complete output bound")
            with zipfile.ZipFile(archive_file) as z:
                check(z.namelist() == [r["path"] for r in members], "Full exact ordered archive member set")
                for info in z.infolist():
                    deadline.check()
                    row = rows[info.filename]
                    mode = info.external_attr >> 16
                    check(not info.is_dir() and stat.S_IFMT(mode) in (0, stat.S_IFREG) and not(info.flag_bits & 1),
                          "Plain regular unencrypted member")
                    check(info.file_size == row["bytes"], "Declared expanded member length")
                    n = 0; h = sha256()
                    with z.open(info) as f:
                        while True:
                            deadline.check(); b = f.read(65536)
                            if not b: break
                            n += len(b); need(n <= row["bytes"], "Member expansion bound"); h.update(b)
                    check(n == row["bytes"] and h.hexdigest() == row["sha256"], "Complete member SHA/CRC/EOF")
                def raw(name, maximum=16*1024*1024):
                    deadline.check()
                    need(name in rows and rows[name]["bytes"] <= maximum, "Bounded declared relation input " + name)
                    b = z.read(name)
                    need(pin(b) == {k:rows[name][k] for k in ("bytes","sha256")}, "Relation input raw pin")
                    return b
                def obj(name):
                    return decode(raw(name))
                result_raw = raw("retained/RESULT.json")
                check(len(result_raw) == RESULT_BYTES and pin(result_raw) == receipt["result"], "Exact complete actual RESULT")
                if args.result_original is not None:
                    check(read_input(args.result_original, 2*1024*1024, deadline) == result_raw,
                          "Separately transported RESULT exact raw bytes")
                result = decode(result_raw)
                check(result["passed"] is True and result["errors"] == [] and result["source_manifest_sha256"] == MF_SHA,
                      "Successful saved RESULT with correct source")
                check(raw("retained/BINDING.original.json") == binding_raw, "Saved actual binding exact bytes")
                before = obj("retained/SOURCE_BEFORE.json"); after = obj("retained/SOURCE_AFTER.json")
                check(same(before, after) and same(before, source_map), "Complete source before/after manifest relation")
                retained = {}
                for line in raw("retained/FILES.jsonl").splitlines():
                    row = decode(line)
                    check(type(row) is dict and set(row) == {"path","bytes","sha256"}, "Retained journal descriptor")
                    safe_path(row["path"]); name = "retained/" + row["path"]
                    check(name not in retained and name in rows and same(row, {**rows[name],"path":row["path"]}),
                          "Every retained journal record bound to full ZIP")
                    retained[name] = row
                check(set(retained) == {n for n in rows if n.startswith("retained/")} - {"retained/FILES.jsonl"},
                      "Complete retained journal set")
                artifacts = result["artifacts"]
                def artifact(ref):
                    check(type(ref) is dict and set(ref) == {"id","sha256","uri"}, "Issued saved reference shape")
                    record = artifacts[ref["sha256"]]
                    file = record["file"]
                    check(record["ref"]["sha256"] == ref["sha256"] and file["sha256"] == ref["sha256"],
                          "Content-addressed actual artifact")
                    b = raw("retained/" + file["path"])
                    check(pin(b) == {k:file[k] for k in ("bytes","sha256")}, "Whole saved issued artifact")
                    return b
                roles = result["roles"]
                check([r["role"] for r in roles] == ["forward","vjp"], "Both complete recorded roles")
                actual_cases = lease_cases = 0
                projections = []
                for role in roles:
                    name = role["role"]
                    check(same(role, obj("retained/" + name + ".COMPLETE.json")), "Role complete return binding")
                    cases = obj("retained/" + name + ".FIXED_CASES.json")
                    evaluation = obj("retained/" + name + ".EVALUATION.json")
                    check(same(evaluation, role["evaluation"]) and evaluation["outcome"] == "unchanged"
                          and evaluation["planned_workload_complete"] is True, "Same-native evaluation actual outcome")
                    checks_returned = role["verified"]["checks"]
                    check(len(checks_returned) == 2 and all(x["status"] == "proved" for x in checks_returned),
                          "Saved Core/identity verification outcomes")
                    check(role["encoded"]["checks"][0]["status"] == "proved"
                          and role["independent_machine_refinement"]["checks"][0]["status"] == "unsupported",
                          "Encoding versus independent refinement remains distinct")
                    measurement = decode(artifact(evaluation["measurements"]))
                    ledger = decode(artifact(evaluation["full_cost_ledger"]))
                    observed = measurement["observations"]
                    check(len(cases) == len(observed) == len(role["invoked"]) == 4, "Four actual cases in every role")
                    check(ledger.get("entries_truncated") is False, "Saved issued cost ledger complete flag")
                    for i,(case_record, observed_case, lease) in enumerate(zip(cases,observed,role["invoked"])):
                        case = case_record["case"]; expected = case["expected"]
                        check(type(observed_case["index"]) is int and observed_case["index"] == i
                              and observed_case["function"] == case["function"]
                              and same(observed_case["arguments"],case["arguments"]), "Actual evaluated case input/order")
                        for label in ("baseline_vm","candidate_vm","baseline_native","candidate_native"):
                            actual = observed_case[label]
                            check(actual["status"] == expected["status"] and same(actual["buffers"],expected["buffers"]),
                                  "Recorded actual versus recorded fixed expected metadata")
                            if expected["status"] == "returned":
                                check(same(actual["values"],[0]), "Actual typed u32 return")
                        check(same(lease,obj("retained/"+name+".LEASE_%02d.json"%i))
                              and lease["status"] == expected["status"] and lease["termination_confirmed"] is True
                              and same(lease["artifact"],role["lease"]["artifact"])
                              and lease["generation"] == role["lease"]["generation"], "Complete actual retained lease relation")
                        if expected["status"] == "returned":
                            check(same(lease["values"],[0]), "Saved leased typed u32")
                        check(len(lease["buffers"]) == 3, "All three returned buffers")
                        for j,buffer in enumerate(lease["buffers"]):
                            check(all(k in buffer and same(buffer[k],v) for k,v in expected["buffers"][j].items()),
                                  "Saved actual buffer metadata")
                            expected_raw = bytes.fromhex(case_record["full_expected_output"] if j == 2
                                                         else case["arguments"][j]["bytes_hex"])
                            check(artifact(buffer["artifact"]) == expected_raw, "Entire saved returned buffer bytes")
                        actual_cases += 1; lease_cases += 1
                    check(role["released"]["released"] is True and role["released_rejection"]["code"] == "E_HIA_LEASE",
                          "Actual release and rejected released lease")
                    projections.append({"role":name,"actual_evaluation_cases":4,"actual_leased_cases":4,
                        "evaluation_outcome":evaluation["outcome"],"independent_lowering_refinement":"unsupported"})
                for k,v in {"evaluated_native_invocations":16,"leased_native_invocations":8,
                            "evaluated_vm_invocations":16,"released_lease_rejections":2}.items():
                    check(type(result[k]) is int and result[k] == v, "Fixed saved count " + k)
                for k in ("full_cost_complete","performance_benefit","production_adoption",
                          "remote_mcp_endpoint_qualification","independent_lowering_refinement_proved",
                          "original_scalar_profile_changed"):
                    check(result[k] is False, "Saved scope restriction " + k)
                report.update(members=MEMBERS, expanded_bytes=total, archive=ARCHIVE_PIN,
                    receipt=RECEIPT_PIN, result=pin(result_raw), source_manifest_sha256=MF_SHA,
                    source_payloads=98, retained_records=len(retained), roles=projections,
                    evaluated_cases=actual_cases, leased_cases=lease_cases,
                    saved_counts={k:result[k] for k in ("gateway_requests","transcript_records",
                        "evaluated_native_invocations","leased_native_invocations","evaluated_vm_invocations",
                        "released_lease_rejections")}, performance_benefit=False,
                    independent_lowering_refinement_proved=False)
            check(token(initial_stat) == token(os.fstat(archive_file.fileno())) == token(args.archive.stat()),
                  "Actual ZIP unchanged through complete readback")
        check(read_input(args.receipt, 2*1024*1024, deadline) == receipt_raw
              and read_input(args.source_manifest, 1024*1024, deadline) == source_raw
              and read_input(args.binding, 2*1024*1024, deadline) == binding_raw,
              "Every small original input unchanged after complete readback")
        report["passed"] = True
    except BaseException as exc:
        report.update(passed=False,error={"type":type(exc).__name__,"message":str(exc),
                                         "traceback":traceback.format_exc()})
    finally:
        deadline.begin()
        report["passed"] = bool(report["passed"] and not deadline.expired)
        report["work_deadline_expired"] = deadline.expired
        journal.flush(); os.fsync(journal.fileno()); journal.close(); sync_dir(args.output)
        report["checks"] = checks
        report["wall_seconds"] = time.monotonic() - deadline.start
        result_pin = write(args.output / "RESULT.json", report, deadline)
        deadline.check()
        sys.stdout.buffer.write(wire({"passed":report["passed"],"result":result_pin})+b"\n")
        sys.stdout.buffer.flush(); sys.stderr.flush(); deadline.check()
        os._exit(0 if report["passed"] else 1)

if __name__ == "__main__":
    main()

