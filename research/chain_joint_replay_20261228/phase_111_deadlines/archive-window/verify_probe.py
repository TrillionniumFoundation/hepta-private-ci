"""Reconcile two single diagnostic observations. Requires only Python and Git."""
import hashlib
import json
from pathlib import Path
import runpy
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
RUN = ROOT / "diagnostic"
PRIOR = ROOT.parent / "archive-local"
SRC = "trillionnium/crates/trnm-data-availability/src/cell"
probe = runpy.run_path(str(ROOT / "build_probe.py"))
archive = runpy.run_path(str(ROOT / "analyze.py"))
need, sha, blob = archive["need"], archive["sha"], archive["blob"]
N = archive["SELECTOR"]
ARGS = [N, "--exact", "--nocapture", "--test-threads=1"]


def read(name):
    return json.loads((RUN / name).read_bytes())


def tree(arm):
    obj = json.loads((PRIOR / "records/tree-proof.json").read_bytes())
    setup = probe["raw"]
    sources = probe["instrument"](setup(arm), setup("43"), arm)
    for name, text in sources.items():
        need(obj[SRC][name][0] == "100644", name)
        obj[SRC][name][1] = blob(text.encode())
    parts = SRC.split("/")
    for depth in reversed(range(len(parts) + 1)):
        entries = obj["/".join(parts[:depth])]
        if depth < len(parts):
            entries[parts[depth]] = ["40000", digest]
        raw = b"".join(mode.encode() + b" " + key.encode() + b"\0" + bytes.fromhex(oid)
                       for key, (mode, oid) in sorted(entries.items(), key=lambda x: x[0] + ("/" if x[1][0] == "40000" else "")))
        digest = hashlib.sha1(f"tree {len(raw)}\0".encode() + raw).hexdigest()
    case = sources["archive_tests.rs"].split("fn " + N.split("::")[-1] + "()", 1)[1].split("\n#[test]", 1)[0]
    return digest, [blob(text.encode()) for text in sources.values()], sha(case.encode())


def bind_binary(tag, tree_id):
    binary = read(f"binary-{tag}.json")
    need(binary["tree"] == tree_id, "binary source")
    build = read(f"compile-{tag}.json")
    need(build["rc"] == 0 and build["least_recorded_free"] > 22 * 2**30, "build status")
    need(build["argv"] == ["cargo", "test", "--offline", "--locked", "-j", "1", "-p", "trnm-data-availability", "--lib", "--no-run"], "build command")
    log = (RUN / f"compile-{tag}.log").read_bytes()
    need(sha(log) == build["projected_sha256"] and (f"target-{tag}/debug/deps/" + binary["name"]).encode() in log, "binary path")
    need((RUN / f"list-{tag}.log").read_text().strip() == N + ": test\n\n1 test, 0 benchmarks", "selected")
    need((RUN / f"ignored-{tag}.log").read_text().strip() == "0 tests, 0 benchmarks", "not ignored")
    return binary


def retained_failure(tag, parsed, raw, status):
    # Keep this frozen replay distinct from the generic log reader.
    hashes = {"A": "fb56e07f1b5a0b8c738f80d8d7e413f92a8d75e228acf666e498423283c0886d",
              "B": "11a651cebcc79bc525023aed6078cee9c049a89dd108ccac4b3a49bccb8fba92"}
    need(sha(raw) == hashes[tag] and status == 101, "historical failing sample")
    event = json.loads(raw.decode().split("ARCH96 ")[1].splitlines()[0])
    names = [key for key, _ in event["events"]]
    need(names[:3] == ["fixture_ready", "archive_created", "first_object"], "fixture")
    need(names[-2:] == ["returned", "foreign_released"], "lock released after first return")
    need(not parsed["pass_assertions"] and parsed["total_ns"] > 100_000_000, "denominator")
    need("archive_tests.rs:476:5" in parsed["failure"], "same original assertion")
    elapsed = dict(parsed["first_path"])
    sequence = [item for item, _ in parsed["first_path"]]
    need(sequence[:6] == ["attempt", "scan_done", "intent_begin", "catalog_begin", "catalog_acquired", "scan_done"], "catalog acquired")
    need("physical_begin" not in names and "reopen_begin" not in names, "stopped before physical reserve")
    if tag == "A":
        need(sequence[6:] == ["transaction_lookup", "lookup_miss", "preflight_begin", "returned"], "A window")
        need('Invalid("retention deadline")' in parsed["failure"], "A cause")
        late = elapsed["preflight_begin"] - 100_000_000
        miss = elapsed["lookup_miss"] - elapsed["transaction_lookup"]
        need(late > miss > 0, "observed bounds")
        return dict(entry_to_first_scan_ns=parsed["first_path"][1][1], preflight_begin_ns=elapsed["preflight_begin"],
                    absent_lookup_ns=miss, miss_to_preflight_ns=elapsed["preflight_begin"] - elapsed["lookup_miss"],
                    preflight_late_ns=late, conditional_excess_if_unchanged_except_for_miss_ns=late-miss)
    need(sequence[6:] == ["preflight_begin", "write_begin", "raw_readback", "transaction_lookup", "lookup_hit",
                          "scan_done", "catalog_body_ok", "catalog_commit", "catalog_committed", "returned"], "B window")
    need('Invalid("archive operation deadline")' in parsed["failure"], "B cause")
    interval = elapsed["catalog_committed"] - elapsed["catalog_commit"]
    need(elapsed["catalog_commit"] < 100_000_000 < interval, "B commit interval")
    return dict(catalog_acquired_ns=elapsed["catalog_acquired"], catalog_body_ns=elapsed["catalog_body_ok"] - elapsed["catalog_acquired"],
                target_lookup_ns=elapsed["lookup_hit"] - elapsed["transaction_lookup"], commit_entry_ns=elapsed["catalog_commit"],
                commit_return_ns=elapsed["catalog_committed"], commit_window_ns=interval, remaining_at_commit_ns=100_000_000-elapsed["catalog_commit"],
                late_at_commit_return_ns=elapsed["catalog_committed"] - 100_000_000,
                conditional_excess_if_only_commit_window_ns=interval-100_000_000)


def check():
    subprocess.run([sys.executable, "-IBO", ROOT / "analyze.py", "--check"], check=True, stdout=subprocess.PIPE)
    need(sha((ROOT / "plan.json").read_bytes()) == "c1f4d94c425d7f4ef8d90609a036ace1fbb481666a76c951e78a98ffee597f0e", "frozen plan")
    need((ROOT / "plan.json").read_bytes() == (RUN / "plan.json").read_bytes(), "plan bytes")
    bindings = read("runner.json")
    need(set(bindings) == {"run_probe.py", "setup_probe.py", "trace96-A.patch", "trace96-B.patch"}, "files")
    for name, digest in bindings.items():
        need(sha((ROOT / name).read_bytes()) == digest, name)
    plan, trees, report = read("plan.json"), read("trees.json"), read("complete.json")
    old = json.loads((PRIOR / "verified.json").read_bytes())["desktop"]
    reference = json.loads((ROOT / "verified.json").read_bytes())["archived44"]
    need(plan["order"] == report["order"] == "AB" and len(report["results"]) == 2 and report["rechecked"], "denominator")
    need(plan["argv_after_exe"] == ARGS and plan["TRNM_TRACE_ARCHIVE96"] == "1" and plan["extra_trials"] == 0, "planning")
    need(len({x["pid"] for x in report["results"]}) == 2, "two processes")
    need(trees["A"]["case_sha256"] == trees["B"]["case_sha256"], "shared instrumented function")
    summary = {}
    for i, tag in enumerate("AB"):
        need(plan["baselines"][i] == old["arms"][tag]["tree"], "ABBA parent")
        need(plan["patch_sha256"][i] == bindings[f"trace96-{tag}.patch"], "delta")
        root, ids, case = tree(tag)
        need(trees[tag]["tree"] == plan["traces"][i] == root, "instrumented tree")
        need(trees[tag]["blobs"] == ids and trees[tag]["case_sha256"] == case, "source")
        need(trees[tag]["files"] == 5692 and trees[tag]["lock"] == old["arms"][tag]["lock"], "inventory")
        need(trees[tag]["preflight"] == trees[tag]["staged"] == "PASS", "gate")
        binary = bind_binary(tag, root)
        label = f"read-{i}-{tag}"
        result = read(label + ".json")
        need(result == report["results"][i] and result["index"] == i and result["arm"] == tag, "run")
        start = read(label + ".start")
        need(all(result[k] == v for k, v in start.items()), "before/after")
        need(result["tree"] == root and result["exe_sha256"] == binary["sha256"], "binary identity")
        need(result["argv"] == [binary["name"], *ARGS] and result["TRNM_TRACE_ARCHIVE96"] == "1", "invocation")
        need(result["filesystem"] == plan["volume"] == "ext4 8:2" and result["tmpdir"] == "tmp/call-" + str(i) + "-" + tag, "medium")
        need(min(result["before_free"], result["after_free"]) > 22 * 2**30, "capacity")
        log = (RUN / (label + ".log")).read_bytes()
        need(sha(log) == result["sha256"] and len(log) == result["nbytes"], "log")
        parsed = archive["analyze"](log, 96, tag)
        need(parsed["pid"] == result["pid"] and result["rc"] == (0 if parsed["pass_assertions"] else 101), "outcome")
        failure = retained_failure(tag, parsed, log, result["rc"])
        seconds = log.decode().rsplit("finished in ", 1)[-1].split("s", 1)[0]
        prior = [float(x["harness_s"]) for x in old["cases"] if x["arm"] == tag]
        need(len(prior) == 2, "prior sample")
        if parsed["pass_assertions"]:
            need(len(parsed["first_lookup_windows_ns"]) == (5 if tag == "A" else 3), "lookup pairs")
            parsed["transaction_lookup_windows_total_ns"] = sum(t for where, _, t in parsed["first_lookup_windows_ns"] if where == "transaction_lookup")
            measured = parsed["first_lookup_windows_ns"]
            endpoints = [(role, end) for role, end, _ in measured]
            tx = [("transaction_lookup", "lookup_hit")]
            if tag == "A":
                tx = [("transaction_lookup", "lookup_miss"), *tx, *tx]
            need(endpoints == tx + [("outside_lookup", "lookup_hit")] * 2, "lookup ordering")
            if tag == "A":
                parsed["old_duplicate_lookup_windows_ns"] = measured[0][2] + measured[2][2]
            timeline = parsed["first_elapsed_ns"]
            prelock = parsed["first_locator_windows_ns"]["physical_lock_begin"]
            parsed["budget_left_at_lock_ns"] = 100_000_000 - prelock
            body = timeline["catalog_body_ok"] - timeline["catalog_acquired"]
            commit = timeline["catalog_committed"] - timeline["catalog_commit"]
            parsed["transaction_body_ns"] = body
            parsed["catalog_commit_ns"] = commit
            need(parsed["transaction_lookup_windows_total_ns"] <= body and prelock >= timeline["physical_begin"], "nested intervals")
        summary[tag] = dict(raw_sha256=sha(log), tree=root, binary=binary, result=parsed, deadline_analysis=failure,
                            uninstrumented_harness_s=prior, instrumented_harness_s=float(seconds),
                            harness_in_prior_range=min(prior) <= float(seconds) <= max(prior))
    need(summary["A"]["binary"]["sha256"] != summary["B"]["binary"]["sha256"], "different builds")
    return dict(arms=summary, calls_per_arm=1, exact_instrumentation_overhead_ns=None,
                archived44_catalog_body_ns=[r["disjoint_ns"]["catalog_acquired_to_catalog_body_ok"] for r in reference.values()])


if __name__ == "__main__":
    text = json.dumps(check(), indent=2, sort_keys=True) + "\n"
    if sys.argv[1:] == ["--check"]:
        need((ROOT / "diagnostic.json").read_text() == text, "diagnostic report")
        print("Verified both recorded 100 ms failures (exit 101 each) and their separate ABBA parents.")
    elif not sys.argv[1:]:
        print(text, end="")
    else:
        raise SystemExit("verify_probe.py [--check]")
