"""Read-only replay of the archive deltas, historical logs and the Desktop ABBA."""
from pathlib import Path
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
LOG = ROOT / "records"
REL = Path("trillionnium/crates/trnm-data-availability/src/cell")
PATHS = ["archive.rs", "archive_tests.rs"]
BASE = "538f5baf08762f5d5a1ca34b44334ee6a2001b1b"
PLAN = "ef33592225d6ecd93c939ddc3058e26cb303ce71e874d7827484b74af1533625"
SELECTORS = [
    "cell::archive::tests::partial_physical_reservation_keeps_complete_pending_root_across_restart",
    "cell::discovery::tests::discovery_and_cell_requests_share_original_connection_and_actual_byte_budgets",
    "cell::version_retention::tests::shard_plan::capacity::retained_shard_plan_initial_128_profile_accepts_complete_65_and_128_chunk_catalogs",
]
FLAGS = [SELECTORS[0], "--exact", "--nocapture", "--test-threads=1"]
DELTA = {"control": "3742ae03079d578fb7893e85d6c41390647f2ab1f10d25445be1fb388c17195c",
         "source": "a84cdeb2c8bfd046fd16f030c15c941f4ceaa69d67dc970bd1313273127f80d3"}
BLOBS = {
    "base": ["f4fdacb2d186172244f403e948d42175f45496a6", "0033aaf4e6ceb3a2f8d63d4c707e2e71699bb80b"],
    "control": ["5137d104d8ba90e134dc8b00b451b5ff57deeb64", "26d21825dbb4a58abde9980cb1fa600f52dd48c6"],
    "source": ["cd9ad3b324e19ad96a4cb893b2c10cfe6a063a24", "d4633c7dbf902990bb39fed7fa01bdc06d7aaa3f"],
}


def need(test, label):
    if not test:
        raise ValueError(label)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def blob(data):
    return hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()


def read(name):
    return json.loads((LOG / name).read_bytes())



def tree(tag):
    witness = read("tree-proof.json")
    parts = REL.parts
    for f, old, new in zip(PATHS, BLOBS["base"], BLOBS[tag]):
        need(witness[str(REL)][f] == ["100644", old], f)
        witness[str(REL)][f] = ["100644", new]
    for depth in reversed(range(len(parts) + 1)):
        rows = witness["/".join(parts[:depth])]
        if depth < len(parts):
            rows[parts[depth]] = ["40000", digest]
        raw = b"".join(mode.encode() + b" " + k.encode() + b"\0" + bytes.fromhex(oid)
                       for k, (mode, oid) in sorted(rows.items(), key=lambda v: v[0] + ("/" if v[1][0] == "40000" else "")))
        digest = hashlib.sha1(f"tree {len(raw)}\0".encode() + raw).hexdigest()
    return digest



def confirm_scope(old, new):
    # Compare actual source slices. Only the two target projections, the
    # return type and the test-only observation hook may change.
    need(old.split("fn reserve_release_mode", 1)[0] == new.split("fn reserve_release_mode", 1)[0], "entry")
    need(old.split("fn acknowledge_release", 1)[1].split("fn audit(", 1)[0] ==
         new.split("fn acknowledge_release", 1)[1].split("fn audit(", 1)[0], "other archive operations")
    n = new.split("fn audit_catalog(", 1)[1].split("    check_deadline(deadline)?;", 1)[1].split("fn read_row(", 1)[0]
    o = old.split("fn audit(", 1)[1].split("    check_deadline(deadline)?;", 1)[1].split("fn read_row(", 1)[0]
    filtered = n.replace("    let mut target = None;\n", "")
    filtered = re.sub(r"        if let Some\(contract\) = expected\.filter\(.*?\n        }\n", "", filtered, flags=re.S)
    filtered = filtered.replace("Ok(CatalogAudit { ids, target })", "Ok(ids)")
    need(filtered == o, "entire audit body except target projection")
    need("same_contract: &duty.contract == contract," in n and "status: duty.status," in n, "projection")
    old_terms = old.split("let mut all_operations:", 1)[1].split("            audit(tx,", 1)[0]
    new_terms = new.split("let mut all_operations:", 1)[1].split("            let durable = audit_catalog", 1)[0]
    need(old_terms == new_terms, "new duty history, ownership and physical preflight")
    need(new.count("audit_catalog(tx, &self.config, deadline, Some(&contract))?") == 2, "both scans")
    need(old.count("write_catalog_until(") == new.count("write_catalog_until("), "write boundaries")
    need(old.count("transaction.commit()?") == new.count("transaction.commit()?"), "durability")


def sources():
    rows = {}
    for tag in BLOBS:
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / REL
            shutil.copytree(ROOT / "base" / REL, target)
            if tag in DELTA:
                patch = ROOT / (tag + "95.patch")
                need(sha(patch.read_bytes()) == DELTA[tag], "delta " + tag)
                subprocess.run(["git", "apply", str(patch)], cwd=folder, check=True)
            pair = [(target / f).read_bytes() for f in PATHS]
            need(list(map(blob, pair)) == BLOBS[tag], "blobs " + tag)
            rows[tag] = [b.decode() for b in pair]
    old, old_test = rows["base"]
    confirm_scope(old, rows["source"][0])
    case = old_test.split("fn " + SELECTORS[0].split("::")[-1] + "()", 1)[1].split("\n#[test]", 1)[0]
    for term in ["started + Duration::from_millis(100)", "elapsed < Duration::from_millis(600)",
                 "BEGIN IMMEDIATE", "DatabaseBusy", "DatabaseLocked", "CellReleaseRetentionStoreV2::open"]:
        need(term in case, term)
    hook = "    #[cfg(test)]\n    tests::observe_duty_lookup(connection.is_autocommit(), raw.is_some());\n"
    need(rows["control"][0].replace(hook, "") == old, "control")
    projected = {}
    for tag in ["control", "source"]:
        code, tests = rows[tag]
        need(code.count(hook) == 1 and tests.startswith(old_test), "instrumentation")
        start = "        })?;\n        self.check(deadline)?;\n        let durable = required_row(&self.catalog, &self.config, contract.operation)?;"
        end = "    pub fn acknowledge_release("
        need(code.split(start)[1].split(end)[0] == old.split(start)[1].split(end)[0], "post-commit")
        need(code.split("fn write_row(")[1] == old.split("fn write_row(")[1], "write readback")
        need(code.count("check_deadline(") == old.count("check_deadline("), "deadlines")
        group = tests.split("fn reservation_reuses_only_the_current_catalog_audit()")[1]
        actual = re.findall(r"transactional: (\d+),\s*outside: (\d+),\s*hits: (\d+),\s*},\s*(\d+),", group)
        projected[tag] = [list(map(int, a)) for a in actual]
        expected = []
        extra = int(tag == "control")
        for count, insert in [(0, 1), (1, 0), (1, 1), (2, 0)]:
            outside = count + (count + insert) + 1
            transaction = count + (count + insert) + count * insert + 2 * extra
            expected.append([transaction, outside, transaction + outside - insert * extra, insert])
        need(projected[tag] == expected, "counter assertions")
    need(tree("base") == BASE, "base witness")
    return dict(blobs=BLOBS, patch_sha256=DELTA, case_sha256=sha(case.encode()), trees={"A": tree("base"), "B": tree("source")},
                assertion_columns=["transactional", "outside", "hits", "inserts"], assertion_values=projected)


def decode(name, expected):
    data = (LOG / name).read_bytes()
    text = data.decode()
    need(re.findall(r"^test (cell::\w+(?:::\w+)*) \.\.\.", text, re.M) == [expected], name)
    matches = re.findall(r"test result: (ok|FAILED)\. ([01]) passed; ([01]) failed; 0 ignored; 0 measured; (\d+) filtered out; finished in ([0-9.]+)s", text)
    need(len(matches) == 1, "harness " + name)
    status, passed, failed, filtered, seconds = matches[0]
    ok = status == "ok"
    need(int(passed) == int(ok) and int(failed) == int(not ok), "result " + name)
    where = None if ok else text.split("panicked at ", 1)[1].split("note:", 1)[0][:320]
    return dict(sha256=sha(data), bytes=len(data), passed=ok, filtered=int(filtered), harness_s=seconds, failure=where)


def history():
    need(sha((LOG / "history.json").read_bytes()) == "beac72ea5f72b5d9efc89b2414d84599bd8050fa1bcc00cac684937c5c6381d0", "history projection")
    original = read("history.json")
    need(original["observations_sha256"] == "3337308ca2bc0ab1be7598299362418f9bf7350331a5636798647c9cc77021dc", "step37 digest")
    need(len(original["logs"]) == 24, "history count")
    historical_index = read("observations37.json")["bindings"]
    need(sha((LOG / "observations37.json").read_bytes()) == original["observations_sha256"], "index bytes")
    result = {name: [] for name in SELECTORS}
    for i, stored in enumerate(original["logs"]):
        block, case, position = i // 12, (i // 4) % 3, i % 4
        file = f"{block}-{case}-{position}.log"
        selector = SELECTORS[case]
        row = decode("history-" + file, selector)
        need(stored == dict(selector=selector, path="step34/paired35b/" + file, **row), "old binding " + file)
        need(historical_index[stored["path"]] == {"bytes": row["bytes"], "sha256": row["sha256"]}, "step37 binding")
        result[selector].append(dict(file=file, **row))
    failures = [r for r in result[SELECTORS[0]] if not r["passed"]]
    need([r["file"] for r in failures] == [f"1-0-{i}.log" for i in (1, 2, 3)], "archive failures")
    need(all('archive_tests.rs:469:5:\nInvalid("archive operation deadline")' in r["failure"] for r in failures), "old deadline")
    totals = [sum(r["passed"] for r in result[k]) for k in SELECTORS]
    need(totals == [5, 5, 1], "historical denominators")
    return dict(passed_of_eight=totals, selectors=SELECTORS, cases=result)


def desktop(case_sha):
    trees = read("trees.json")
    need(trees["A"]["tree"] == BASE and trees["B"]["tree"] == tree("source"), "trees")
    need(trees["A"]["lock"] == trees["B"]["lock"], "lock")
    binaries = {}
    for tag in "AB":
        proof = trees[tag]
        need(proof["preflight"] == proof["staged"] == "PASS" and proof["files"] == 5692, "preflight")
        need(proof["blobs"] == BLOBS["base" if tag == "A" else "source"], "base/candidate")
        need(proof["case_sha256"] == case_sha, "selector bytes")
        binary = read(f"binary-{tag}.json")
        build = read(f"compile-{tag}.json")
        need(build["argv"] == ["cargo", "test", "--offline", "--locked", "-j", "1", "-p", "trnm-data-availability", "--lib", "--no-run"], "build")
        need(build["rc"] == 0 and build["least_recorded_free"] > 22 * 2**30, "build status")
        need(binary["tree"] == proof["tree"], "binary")
        build_log = (LOG / f"compile-{tag}.log").read_bytes()
        need(build["projected_sha256"] == sha(build_log) and (f"target-{tag}/debug/deps/" + binary["name"]).encode() in build_log, "build output")
        roster = (LOG / f"list-{tag}.log").read_text()
        need(roster.strip() == SELECTORS[0] + ": test\n\n1 test, 0 benchmarks", "listed")
        need((LOG / f"ignored-{tag}.log").read_text().strip() == "0 tests, 0 benchmarks", "not ignored")
        binaries[tag] = binary
    need(binaries["A"]["sha256"] != binaries["B"]["sha256"], "different executables")
    report = read("complete.json")
    need(report["order"] == "ABBA" and len(report["results"]) == 4 and report["rechecked"], "order")
    observed = []
    for n, row in enumerate(report["results"]):
        tag = "ABBA"[n]
        name = f"read-{n}-{tag}"
        need(row == read(name + ".json") and row["name"] == name + ".log", "receipt")
        start = read(name + ".start")
        need(all(row[k] == value for k, value in start.items()), "first recorded args")
        need(row["index"] == n and row["arm"] == tag and row["tree"] == trees[tag]["tree"], "order")
        need(row["exe_sha256"] == binaries[tag]["sha256"] and row["argv"] == [binaries[tag]["name"], *FLAGS], "argv")
        need(row["filesystem"] == "ext4 8:2" and row["tmpdir"] == f"tmp/call-{n}-{tag}", "disk")
        need(min(row["before_free"], row["after_free"]) > 22 * 2**30, "disk space")
        record = decode(name + ".log", SELECTORS[0])
        need(record["sha256"] == row["sha256"] and record["bytes"] == row["nbytes"], "raw binding")
        need(row["rc"] == (0 if record["passed"] else 101), "result")
        observed.append(dict(index=n, arm=tag, rc=row["rc"], **record))
    need(len({x["pid"] for x in report["results"]}) == 4, "independent test processes")
    return dict(selector=SELECTORS[0], argv=FLAGS, arms=trees, binary_refs=binaries, cases=observed,
                passed_of_two={tag: sum(r["passed"] for r in observed if r["arm"] == tag) for tag in "AB"},
                first_each=observed[:2], filesystem="ext4 8:2")


def main():
    plan = read("plan.json")
    need(sha((ROOT / "run96.py").read_bytes()) == "9db62b962a0c1a39d1949789dfa9e463c2afb505c232b19efb2ad42a2220ae14", "runner")
    need(read("initial-copy.json")["missing"] == 1056 and read("initial-copy.json")["no_compilation"], "pre-build stop")
    need(sha((LOG / "plan.json").read_bytes()) == PLAN, "plan")
    need(plan["order"] == "ABBA" and plan["argv_after_exe"] == FLAGS and plan["old_selectors"] == SELECTORS, "plan fields")
    need(plan["patch_sha256"] == DELTA["source"] and plan["arms"]["A"] == BASE, "plan targets")
    pre = sources()
    before = history()
    if sys.argv[1:] == ["--history-only"]:
        print("Historical passes out of eight", before["passed_of_eight"], "with unchanged archive case", pre["case_sha256"], "and trees", pre["trees"])
        return
    now = desktop(pre["case_sha256"])
    report = json.dumps(dict(inputs=pre, historical=before, desktop=now), indent=2, sort_keys=True) + "\n"
    if sys.argv[1:] == ["--check"]:
        need(report == (ROOT / "verified.json").read_text(), "projection")
        print("Verified 24 historical observations and Desktop archive ABBA", now["passed_of_two"])
    elif not sys.argv[1:]:
        print(report, end="")
    else:
        raise SystemExit("verify96.py [--check|--history-only]")


if __name__ == "__main__":
    main()
