"""Read saved route comparison bytes only. Never imports or invokes the benchmark."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import re
import stat
import traceback

CAPSULE = {"bytes": 150421, "sha256": "8b90c36f6200f88d00eb75a3153436a6006b9a59537da506e119a5ea87d66095"}
BODY = {"bytes": 6272, "sha256": "ceea54455e7074be3008d191f2a22684d4a174be934bf3fb80539e0166c109ac"}
ELF_SHA = "4366a3b64b8e74c62dc56f44be9b6c319154fc72d81d79e5c9fdaaf92603cae2"
CLOSURE = {"bytes": 76439, "sha256": "50c838f40619204279a84537caf6a73395bb6547007681d0bb4b1e7deedda7f7"}
FREEZE = {"bytes": 2481, "sha256": "0c6504ca25c674717ce760549c447261a1762662a5eddaa99276ea7c63fe633e"}
NAMESPACE = "pft971240-native-saved88-spawn-batch-runtime314-v1"
ENTRY = "q16_cell_index_bounded_v2"
RUNTIME_SHA = "52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41"
READ_TOTAL_CAP = 128 << 20

def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def wire(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode("ascii")

def parse(raw):
    def pairs(values):
        result = {}
        for k, v in values:
            if k in result:
                raise ValueError("duplicate JSON key")
            result[k] = v
        return result
    def bad(value):
        raise ValueError("nonfinite JSON " + value)
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=bad)

def ns(value):
    if type(value) is not str or re.fullmatch(r"0|[1-9][0-9]{0,22}", value) is None:
        raise ValueError("noncanonical nanosecond counter")
    return int(value)

def integer(value, lo=0, hi=None):
    return type(value) is int and value >= lo and (hi is None or value <= hi)

def finite(value):
    return type(value) in (int, float) and math.isfinite(value) and value >= 0

def close(a, b):
    return finite(a) and finite(b) and math.isclose(a, b, rel_tol=1e-12, abs_tol=1e-9)

class Review:
    def __init__(self, root):
        self.root = root
        self.cache = {}
        self.bytes_read = 0
        self.record = {"schema": "pft.saved88.runtime314.saved-byte-review.v1",
            "status": "review_started", "checks": [], "reads": [], "arms": {},
            "failures": [], "native_calls_during_review": 0, "model_calls_during_review": 0,
            "F32_decodes_during_review": 0, "benchmark_source_imports": 0,
            "scope": "Saved JSON/bytes, full integer values and cost records only; no benchmark invocation."}

    def check(self, label, condition):
        ok = bool(condition)
        self.record["checks"].append({"name": label, "passed": ok})
        if not ok:
            self.record["failures"].append({"name": label})

    def read(self, path, cap=8 << 20):
        key = str(path)
        if key in self.cache:
            return self.cache[key]
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
        try:
            before = os.fstat(fd)
            if not stat.S_ISREG(before.st_mode) or before.st_size > cap:
                raise ValueError("file type or extent")
            blocks = []
            total = 0
            while total <= cap:
                b = os.read(fd, min(65536, cap + 1 - total))
                if not b:
                    break
                total += len(b)
                self.bytes_read += len(b)
                if self.bytes_read > READ_TOTAL_CAP:
                    raise ValueError("review read cap")
                blocks.append(b)
            after = os.fstat(fd)
            fields = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")
            if total != before.st_size or any(getattr(before, x) != getattr(after, x) for x in fields):
                raise ValueError("read extent changed")
            raw = b"".join(blocks)
        finally:
            os.close(fd)
        self.cache[key] = raw
        try:
            label = path.relative_to(self.root).as_posix()
        except ValueError:
            label = "external/" + path.name
        self.record["reads"].append({"path": label, **pin(raw)})
        return raw

    def json(self, path, cap=8 << 20):
        return parse(self.read(path, cap))

    def audit(self, capsule_path, admission_path, owner_stdout_path=None):
        capsule_raw = self.read(capsule_path, CAPSULE["bytes"])
        self.check("capsule full original pin", pin(capsule_raw) == CAPSULE)
        capsule = parse(capsule_raw)
        self.check("capsule original identity", capsule["schema"] == "pft.native-saved88-capsule.v1"
            and capsule["source_run_id"] == 53173533283 and capsule["query_count"] == 88
            and capsule["source_commit"] == "21ecb6eff887aa0091902bf52ab273bdabc69cf6"
            and capsule["public_actual_commit"] == "533fa7f9b502dca831bdbe88ff2e2ae2c8a38204")
        body = bytes.fromhex(capsule["body_hex"])
        self.check("body full pin and generation", pin(body) == BODY
            and capsule["binding"]["body"] == BODY and capsule["binding"]["generation"] == "2"
            and capsule["binding"]["elf"]["sha256"] == ELF_SHA)
        self.check("88 original cases", len(capsule["cases"]) == 88)
        cases, snapshots, expected = [], [], []
        for i, item in enumerate(capsule["cases"]):
            label = "input " + str(i + 1)
            query = bytes.fromhex(item["query_hex"])
            expected_group = "teacher" if i < 12 else "protection" if i < 76 else "recursive_saved"
            self.check(label + " ordinal/group", item["ordinal"] == i + 1 and item["group"] == expected_group)
            self.check(label + " exact query bytes", len(query) == 512 and query.hex() == item["query_hex"]
                and pin(query) == item["query_identity"])
            self.check(label + " saved full u32", integer(item["expected_core_u32"], 0, 12))
            case = {"function": ENTRY, "arguments": [{"bytes_hex": query.hex()},
                {"bytes_hex": body.hex()}, 2, 0]}
            self.check(label + " original request identity", pin(wire(case)) == item["original_case_identity"])
            cases.append(case)
            expected.append(item["expected_core_u32"])
            snapshots.append([{"argument": 0, "kind": "readbuf", "byte_length": 512,
                "sha256": hashlib.sha256(query).hexdigest()},
                {"argument": 1, "kind": "readbuf", "byte_length": 6272, "sha256": BODY["sha256"]}])
        self.check("snapshot bytes per arm", sum(v["byte_length"] for row in snapshots for v in row) == 596992)

        owner_raw = self.read(self.root / "OWNER_RESULT.json", 262144)
        owner = parse(owner_raw)
        admission_raw = self.read(admission_path, 65536)
        admission = parse(admission_raw)
        self.check("admission exact stored bytes", pin(admission_raw) == owner["admission"])
        self.check("admission authorized fixed scope", admission["authorized"] is True
            and admission["namespace"] == NAMESPACE and admission["max_route_calls"] == 176
            and admission["max_helper_children"] == 89 and admission["source_freeze"] == FREEZE
            and admission["input"] == CAPSULE and admission["elf"] == {"bytes": 22224, "sha256": ELF_SHA}
            and admission["hepta_closure"] == CLOSURE
            and admission["arm_order"] == ["single88", "batch88"])
        self.check("owner completed", owner["schema"] == "pft.native-saved88-two-arm-owner.v1"
            and owner["namespace"] == NAMESPACE and owner["status"] == "completed_two_arm_route_comparison"
            and owner["error"] is None and owner["terminal_unknown"] is False
            and owner["native_invocation_unknown"] is False and owner["final_owned_tree_empty"] is True)
        self.check("owner zero unrelated work", all(type(owner[k]) is int and owner[k] == 0 for k in
                ("new_model_calls", "new_VM_calls", "new_builds", "automatic_retries"))
            and owner["adoption"] is False and owner["retry_allowed"] is False)
        self.check("owner runtime unchanged", owner["runtime_gate_before"] == owner["runtime_gate_after"]
            and owner["runtime_gate_before"]["executable_identity"] == {"bytes": 7477160, "sha256": RUNTIME_SHA}
            and owner["runtime_gate_before"]["gil_enabled"] is True
            and owner["runtime_gate_before"]["python_version"] == "3.14.4 (main, Aug 20 2026, 10:41:58) [GCC 15.2.0]"
            and owner["runtime_gate_before"]["profile_id"] == "linux-x86_64-cpython3144-gil-native-route-only-v1")
        self.check("owner two fixed arm order", [a["mode"] for a in owner["arms"]] == ["single88", "batch88"])
        if owner_stdout_path is not None:
            self.check("owner stdout exact file bytes", self.read(owner_stdout_path, 262144) == owner_raw)
        self.record["owner_stdout_byte_comparison_performed"] = owner_stdout_path is not None

        inventory = owner["retained_inventory"]
        self.check("inventory complete", inventory["complete"] is True and inventory["error"] is None)
        declared = {}
        for item in inventory["files"]:
            rel = Path(item["path"])
            if rel.is_absolute() or any(p in ("", ".", "..") for p in rel.parts) or item["path"] in declared:
                raise ValueError("inventory path or duplicate")
            raw = self.read(self.root / rel)
            self.check("inventory " + rel.as_posix(), pin(raw) == {"bytes": item["bytes"], "sha256": item["sha256"]})
            declared[item["path"]] = len(raw)
        observed = set()
        for current, dirs, names in os.walk(self.root, followlinks=False):
            for name in dirs:
                if (Path(current) / name).is_symlink():
                    raise ValueError("symlink directory")
            for name in names:
                observed.add((Path(current) / name).relative_to(self.root).as_posix())
                if len(observed) > 512:
                    raise ValueError("inventory count cap")
        self.check("complete output roster excluding final receipt", observed == set(declared) | {"OWNER_RESULT.json"})
        self.check("inventory aggregate and 16MiB", sum(declared.values()) == inventory["bytes"] <= 16 << 20)

        all_routes, costs = {}, {}
        for parent_arm in owner["arms"]:
            mode = parent_arm["mode"]
            arm_dir = self.root / mode
            arm_raw = self.read(arm_dir / "ARM_RESULT.json", 262144)
            arm = parse(arm_raw)
            self.check(mode + " parent result identity", pin(arm_raw) == {
                "bytes": parent_arm["result"]["bytes"], "sha256": parent_arm["result"]["sha256"]}
                and parent_arm["result"]["path"] == mode + "/ARM_RESULT.json")
            stdout = self.read(self.root / (mode + ".stdout"), 262144)
            stderr = self.read(self.root / (mode + ".stderr"), 65536)
            self.check(mode + " full arm stdout equals receipt", stdout == arm_raw)
            self.check(mode + " stdout stderr parent pins",
                pin(stdout) == {k: parent_arm["stdout"][k] for k in ("bytes", "sha256")} and
                pin(stderr) == {k: parent_arm["stderr"][k] for k in ("bytes", "sha256")})
            self.check(mode + " owned known terminal", parent_arm["accepted"] is True
                and parent_arm["start_attempted"] is True and parent_arm["handle_returned"] is True
                and parent_arm["primary_terminal_received"] is True and parent_arm["primary_exit_code"] == 0
                and parent_arm["terminal_unknown"] is False and parent_arm["owned_tree_empty"] is True
                and parent_arm["complete_owned_cost_available"] is True and not parent_arm["errors"]
                and not parent_arm["cleanup_errors"])
            n = 88 if mode == "single88" else 1
            self.check(mode + " arm scope/counts", arm["schema"] == "pft.native-saved88-arm.v1"
                and arm["mode"] == mode and arm["status"] == "completed_matched_saved_routes"
                and arm["runner_attempted"] == arm["runner_returned"] == arm["runner_validated"] == n
                and arm["route_calls_planned"] == arm["route_calls_validated"] == 88
                and len(arm["raw_results"]) == n and arm["terminal_unknown"] is False and arm["error"] is None
                and all(type(arm[x]) is int and arm[x] == 0 for x in ("model_calls", "VM_calls", "builds", "automatic_retries"))
                and arm["adoption"] is False)
            self.check(mode + " runtime matches owner", arm["runtime_before"] == arm["runtime_after"]
                == owner["runtime_gate_before"])
            self.check(mode + " closure checks", arm["io"]["closure_checks_completed"] == 3)
            rows_all, helper_ns, ffi_ns, cases_seen = [], 0, 0, []
            for k in range(1, n + 1):
                indexes = [k - 1] if mode == "single88" else list(range(88))
                stem = str(k).zfill(3)
                intent = self.json(arm_dir / (stem + ".intent.json"), 8192)
                self.check(mode + "/" + stem + " intent", intent == {
                    "schema": "pft.native-saved88-call-intent.v1", "arm": mode, "helper_call": k,
                    "ordinals": [i + 1 for i in indexes], "case_bytes_identity": pin(wire([cases[i] for i in indexes])),
                    "timeout_ms": 1000 if mode == "single88" else 88000, "memory_bytes": 256 << 20,
                    "warmup": 0, "repetitions": 1, "retry_allowed": False})
                raw = self.read(arm_dir / (stem + ".runner.json"), 3 << 20)
                runner = parse(raw)
                accepted = self.json(arm_dir / (stem + ".accepted.json"), 4096)
                self.check(mode + "/" + stem + " exact accepted record", accepted == arm["raw_results"][k - 1])
                self.check(mode + "/" + stem + " returned raw retained",
                    accepted["accepted"] is True and accepted["termination_confirmed"] is True
                    and accepted["result_retention_complete"] is True
                    and accepted["helper_call"] == k and accepted["ordinals"] == [i + 1 for i in indexes]
                    and pin(raw) == {key: accepted["raw_result"][key] for key in ("bytes", "sha256")}
                    and accepted["raw_result"]["path"] == stem + ".runner.json"
                    and len(raw) <= (65536 if mode == "single88" else 1048576))
                self.check(mode + "/" + stem + " runner terminal", runner["status"] == "returned"
                    and runner["termination_confirmed"] is True and runner["started"] is True
                    and type(runner["returncode"]) is int and runner["returncode"] == 0)
                report = runner["report"]
                self.check(mode + "/" + stem + " report identity/count", report["schema"] == "hepta.hia.agent.native-observation.v1"
                    and report["artifact_sha256"] == ELF_SHA and report["complete"] is True
                    and all(type(report[x]) is int and report[x] == len(indexes)
                        for x in ("planned_cases", "completed_cases", "measured_calls"))
                    and type(report["warmup"]) is int and report["warmup"] == 0
                    and type(report["repetitions"]) is int and report["repetitions"] == 1
                    and len(report["observations"]) == len(indexes))
                self.check(mode + "/" + stem + " parent postexit readbufs", runner["buffer_snapshots"]
                    == [{"case": pos, "buffers": snapshots[i]} for pos, i in enumerate(indexes)])
                elapsed = 0
                for row, i in zip(report["observations"], indexes):
                    values = row.get("values")
                    self.check(mode + "/" + str(i + 1) + " full u32 and ABI", row["status"] == "returned"
                        and row["mismatch"] is False
                        and ("abi_status" not in row or type(row["abi_status"]) is int and row["abi_status"] == 0)
                        and type(values) is list and len(values) == 1 and integer(values[0], 0, 0xFFFFFFFF)
                        and values[0] == expected[i])
                    self.check(mode + "/" + str(i + 1) + " exact readbuf identity", row["buffers"] == snapshots[i])
                    row_ns = ns(row["elapsed_ns"])
                    elapsed += row_ns
                    rows_all.append({"ordinal": i + 1, "saved_u32": expected[i], "observed_u32": values[0],
                        "buffers": row["buffers"], "elapsed_ns": str(row_ns)})
                    cases_seen.append(i)
                self.check(mode + "/" + stem + " complete ctypes sum", ns(report["total_native_ns"]) == elapsed)
                wall = ns(runner["wall_ns"])
                summary = accepted["acceptance"]
                self.check(mode + "/" + stem + " accepted summary", summary["routes"] == [expected[i] for i in indexes]
                    and summary["matched_saved_routes"] == len(indexes) and summary["ctypes_ns_sum"] == elapsed
                    and summary["helper_wall_ns"] == runner["wall_ns"]
                    and all(summary[key] is None for key in ("native_original_stdout", "native_original_stderr",
                        "individual_native_wait4_cpu_seconds", "individual_native_wait4_rss_kib")))
                helper_ns += wall
                ffi_ns += elapsed
            self.check(mode + " exact 88 once order", cases_seen == list(range(88)))
            waits = parent_arm["wait4"]
            self.check(mode + " wait4 complete finite records", bool(waits)
                and len({r["pid"] for r in waits}) == len(waits)
                and any(r["pid"] == parent_arm["pid"] and r["exit_code"] == 0 for r in waits)
                and all(finite(r["user_seconds"]) and finite(r["system_seconds"])
                    and integer(r["peak_rss_kib"]) for r in waits))
            cpu = sum(r["user_seconds"] + r["system_seconds"] for r in waits)
            rss = max(r["peak_rss_kib"] for r in waits)
            self.check(mode + " raw wait4 CPU sum", close(cpu, parent_arm["raw_wait4_cpu_sum_seconds"])
                and close(cpu, parent_arm["whole_owned_cpu_seconds"]))
            self.check(mode + " raw wait4 RSS maximum", rss == parent_arm["raw_wait4_peak_rss_max_kib"])
            costs[mode] = {"route_denominator": 88, "helper_denominator": n, "helper_wall_ns_sum": str(helper_ns),
                "ctypes_ns_sum": str(ffi_ns), "whole_arm_wait4_cpu_seconds": cpu, "raw_wait4_peak_rss_max_kib": rss,
                "whole_arm_wall_including_cleanup_seconds": parent_arm["wall_seconds_including_cleanup"],
                "helper_interval": arm["helper_interval"], "arm_compute_cutoff": arm["compute_cutoff"],
                "individual_native_wait4_cpu_seconds": None, "individual_native_wait4_rss_kib": None,
                "native_raw_stdout_stderr_available": False}
            all_routes[mode] = [r["observed_u32"] for r in rows_all]
            self.record["arms"][mode] = {"rows": rows_all, "cost": costs[mode]}
        self.check("both arms full route equality", all_routes["single88"] == all_routes["batch88"] == expected)
        self.check("owner total CPU not double added", close(sum(c["whole_arm_wait4_cpu_seconds"] for c in costs.values()),
            owner["whole_owned_cpu_seconds_sum"]))
        self.check("owner peak RSS max not sum", max(c["raw_wait4_peak_rss_max_kib"] for c in costs.values())
            == owner["whole_owned_peak_rss_max_kib"])
        self.record["cost_scope"] = {
            "same_saved_routes_per_arm": 88, "total_native_routes_reported": 176, "total_helper_invocations_reported": 89,
            "A_then_B_fixed_order": True, "repetitions_per_query": 1, "warmup": 0,
            "helper_wall_sums_exclude_caller_intent_result_fsync": True,
            "arm_interval_includes_caller_intent_result_fsync": True,
            "whole_arm_wait4_includes_internal_waited_children": True,
            "do_not_add_inner_children_rusage_to_owner_wait4": True,
            "no_pure_startup_cost_identification": True, "no_end_to_end_or_statistical_speed_claim": True,
            "saved_recursive_queries_are_already_known_not_live_prebatchable": True,
            "owner_cutoff": owner["outer_cutoff"], "source_cost_scope": owner["cost_scope"]}
        self.record["status"] = "saved_byte_review_passed" if not self.record["failures"] else "saved_byte_review_mismatch"

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--actual-root", required=True)
    p.add_argument("--capsule", required=True)
    p.add_argument("--admission", required=True)
    p.add_argument("--owner-stdout")
    p.add_argument("--output", required=True)
    a = p.parse_args()
    root = Path(a.actual_root)
    if not root.is_absolute() or root.resolve(strict=True) != root:
        raise ValueError("actual root")
    output = Path(a.output)
    if not output.is_absolute() or output.exists() or output.is_relative_to(root):
        raise ValueError("review output must be new and outside original tree")
    reviewer = Review(root)
    try:
        reviewer.audit(Path(a.capsule), Path(a.admission), Path(a.owner_stdout) if a.owner_stdout else None)
    except Exception as exc:
        reviewer.record["status"] = "saved_byte_review_incomplete"
        reviewer.record["failures"].append({"type": type(exc).__name__, "message": str(exc), "traceback": traceback.format_exc()})
    reviewer.record["checks_total"] = len(reviewer.record["checks"])
    reviewer.record["checks_passed"] = sum(c["passed"] for c in reviewer.record["checks"])
    reviewer.record["read_bytes"] = reviewer.bytes_read
    reviewer.record["source"] = pin(Path(__file__).read_bytes())
    raw = wire(reviewer.record) + b"\n"
    if len(raw) > 512 << 10:
        raise ValueError("review output cap")
    fd = os.open(output, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    with os.fdopen(fd, "wb") as f:
        if f.write(raw) != len(raw):
            raise OSError("short write")
        f.flush()
        os.fsync(f.fileno())
    print(json.dumps({"status": reviewer.record["status"], "checks": reviewer.record["checks_total"],
        "passed": reviewer.record["checks_passed"], "output": pin(raw), "native_calls": 0, "model_calls": 0}))
    return 0 if reviewer.record["status"] == "saved_byte_review_passed" else 1

if __name__ == "__main__":
    raise SystemExit(main())
