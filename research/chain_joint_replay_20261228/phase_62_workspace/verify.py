"""Read existing files only. No native execution or OS setup. Python 3.9+."""
import ast
from hashlib import sha256
import json
import math
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
MARKER = "PUBLIC_HOST_KERNEL_PARENT"


def require(value, label):
    if not value:
        raise ValueError(label)


def checked(path, digest):
    d = path.read_bytes()
    require(sha256(d).hexdigest() == digest, path.name)
    return d


def registry(root):
    py = root / "scripts/ci/run_public_fixture_native.py"
    namespace = {}
    for statement in ast.parse((root / "formal/pon-nakamoto-v1/experiments/architecture_compare.py").read_bytes()).body:
        if isinstance(statement, ast.Assign) and any(
                isinstance(t, ast.Name) and t.id == "SELECTORS" for t in statement.targets):
            namespace["SELECTOR"] = ast.literal_eval(statement.value)[1]
    node = None
    for statement in ast.parse(py.read_bytes()).body:
        if isinstance(statement, ast.Assign) and isinstance(statement.targets[0], ast.Name):
            name = statement.targets[0].id
            if name == "TARGET":
                namespace[name] = ast.literal_eval(statement.value)
            if name == "FIXTURES":
                node = statement.value
    def keypart(arg):
        return namespace[arg.id] if isinstance(arg, ast.Name) else ast.literal_eval(arg)
    require(isinstance(node, ast.Dict) and len(node.keys) == 9, "registry")
    return {tuple(map(keypart, k.elts)): ast.literal_eval(v) for k, v in zip(node.keys, node.values)}



CATALOG = "1de6f001cf1be43055e0ed941763c969e94f40e962c64366cce7d6a130143228"
ROSTERS = {
    "81": ("roster50.json", "97f5d5a28d981ece31f6f80d23c0cff00401ca004720db9a851c6bfb21ec2478", "52"),
    "85": ("roster55.json", "81bc8d9d7f2e8903eb199d45e51b2cc2ff25b3c15c8467f43fa37dfac999ec52", "56"),
}
HOST_CASES = set(map(tuple, [
  [
    "architecture_delivery_compare",
    "signed_dag_delivery_comparison_uses_same_native_business_and_confirmation_contract"
  ],
  [
    "evaluation_sync_observation",
    "actual_public_full_sync_query_partial_refusals_reorg_and_retirement"
  ],
  [
    "mining_service_budget",
    "mining_runtime_ends_before_service_and_fresh_native_follower_confirms_last_chain"
  ],
  [
    "native_node",
    "test_authenticated_cli_push_and_sync_share_one_durable_outbox_owner"
  ],
  [
    "public_cli",
    "actual_public_cli_pins_server_denials_fail_and_sync_verifies_native_history"
  ],
  [
    "public_intake_v2",
    "one_packet_history_preserves_partial_progress_and_independent_validation"
  ],
  [
    "public_intake_v2",
    "unknown_caller_cannot_override_ledger_and_full_sync_independently_verifies_actual_work"
  ],
  [
    "public_pool_cli",
    "actual_pinned_peer_cli_follows_native_blocks_and_closes_shared_owner"
  ],
  [
    "public_pool_cli",
    "actual_v3_cli_unknown_guest_funding_and_atomic_renewal_reach_native_receiver"
  ]
]))
ADDED = set([
  "adopted::cached_route_replays_rollback_after_writer_exit",
  "adopted::cached_route_staging_preserves_scores_through_handoff_and_rollback",
  "cell::residency::release_selection::tests::cached_snapshot_reopens_shared_chunks_and_switches_back_explicitly",
  "cell::residency::release_selection::tests::cached_snapshot_returns_last_free_slot_on_partial_staging",
  "cell::residency::release_selection::tests::cached_snapshot_task_limit_refunds_only_new_mappings"
])
RECOVERY = {"trnm-data-availability", "trnm-checkpoint-store", "trnm-sqlite-io-boundary", "trnm-state-import"}


def bucket(pkg):
    if pkg == "trnm-pon-node":
        return "node"
    return "recovery" if pkg in RECOVERY else "core"


def check_log(root, row, entry):
    file, name, _, _, _, _, rc, counts, size, digest, _, failed, markers = row
    log = checked(root / (file + ".log"), digest)
    require(len(log) == size and log.count(MARKER.encode()) == markers, "log size or marker")
    results = re.findall(rb"test result: (?:ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored;", log)
    require(results and list(map(int, results[-1])) == counts, "log footer")
    if rc == 0:
        return
    first, bodies, footer = log.decode().split("\nfailures:\n")
    ids = re.findall(r"^    ([A-Za-z_][A-Za-z_0-9]*)$", footer, re.M)
    require(sorted(ids) == sorted(failed), "selector footer")
    for test in failed:
        require(test in entry[4] and test not in entry[5], "default selector")
        section = bodies.split("---- " + test + " stdout ----")[1].split("\n---- ")[0]
        line = first.split("test " + test + " ... ")[1].split("\ntest ")[0]
        require(MARKER in section or MARKER in line, "fixture prerequisite")


def evaluate(tag, catalog, inputs, base=None):
    number = 1 if tag == "81" else 2
    filename, digest, run = ROSTERS[tag]
    programs = {}
    cases = {}
    if base:
        index = json.loads(checked(base / ("all" + tag) / filename, digest))
        require(len(index) == 388, "roster size")
        programs = {row[0]: row for row in index}
        require(len(programs) == 388, "roster IDs")
        require(set(registry(base / ("public" + tag))) == HOST_CASES, "actual fixture registry")
    expected = {}
    for record in catalog:
        (pkg, name, kinds), meta = record[0], record[number]
        file, exe, total, skipped, selectors = meta
        require(re.fullmatch(r"[A-Za-z0-9_-]+", file) and file not in expected, "file")
        require(type(total) is int and type(skipped) is int and 0 <= skipped <= total, "sizes")
        require(all(re.fullmatch("[a-f0-9]{64}", h) for h in (exe, selectors)), "hash format")
        expected[file] = (name, pkg, exe, total, skipped)
        if base:
            entry = programs[file]
            require(entry[:4] == [file, name, kinds, exe], "program identity")
            require(len(set(entry[4])) == len(entry[4]) == total and len(set(entry[5])) == len(entry[5]) == skipped, "roster totals")
            require(set(entry[5]) <= set(entry[4]), "ignored subset")
            require(sha256(json.dumps(entry[4:], separators=(",", ":")).encode()).hexdigest() == selectors, "selector digest")
            cases[file] = [set(entry[4]), set(entry[5])]

    actual = set()
    observed = []
    sums = {}
    codes = 0
    for part in ("core", "recovery", "node"):
        doc = tag + "-" + part + ".json"
        table = json.loads(checked(HERE / doc, inputs[doc]))
        subtotal = [0, 0, 0]
        raw_rows = []
        for row in table:
            file, name, pkg, exe, n, m, rc, stats, size, digest, seconds, failures, markers = row
            require(file not in actual and expected[file] == (name, pkg, exe, n, m), "unique covered executable")
            actual.add(file)
            require(bucket(pkg) == part and n > 0, "scope")
            require(len(stats) == 3 and all(type(x) is int and x >= 0 for x in stats), "result counts")
            require(sum(stats) == n and stats[2] == m and stats[1] == len(failures), "case totals")
            require(rc == (101 if failures else 0), "exit code")
            require(size > 0 and math.isfinite(seconds) and seconds >= 0 and re.fullmatch("[a-f0-9]{64}", digest), "receipt")
            require(markers >= len(failures) and bool(markers) == bool(failures), "host markers")
            codes += int(bool(rc))
            observed.extend((name, test) for test in failures)
            subtotal = [x + y for x, y in zip(subtotal, stats)]
            if base:
                path = base / ("default" + run + "-" + part)
                check_log(path, row, programs[file])
                raw_rows.append([file, name, n, m, rc, stats, size, digest, seconds])
        if base:
            require(raw_rows == list(map(json.loads, (path / "cases.ndjson").read_bytes().splitlines())), "native manifest")
            require([r[1:-1] for r in raw_rows] == json.loads((path / "receipt.json").read_bytes()), "native receipt")
        sums[part] = [len(table)] + subtotal
    require(actual == {f for f, t in expected.items() if t[3]} and len(actual) == 379, "nonempty coverage")
    require(codes == 7 and len(observed) == 9 and set(observed) == HOST_CASES, "failed tests")
    totals = [sum(v[j] for v in sums.values()) for j in range(4)]
    require(totals == [379, 6173 + (5 if tag == "85" else 0), 9, 108], "whole run")
    return dict(groups=sums, programs_passed_failed_ignored=totals, failed_programs=codes), cases


def main(base):
    inputs = json.loads((HERE / "inputs.json").read_bytes())
    require(set(inputs) == {k + "-" + p + ".json" for k in ROSTERS for p in ("core", "recovery", "node")}, "files")
    catalog = json.loads(checked(HERE / "catalog.json", CATALOG))
    require(len(catalog) == len({(k[0], k[1], tuple(k[2])) for k, _, _ in catalog}) == 388, "logical identity")
    require(len({k[0] for k, _, _ in catalog}) == 26, "packages")
    require(all(a[0] == b[0] and a[3] == b[3] for _, a, b in catalog), "program names and ignores")
    changes = {(k[0], k[1]): b[2] - a[2] for k, a, b in catalog if a[4] != b[4]}
    require(changes == {("trnm-data-availability", "route_hot"): 2, ("trnm-data-availability", "trnm_data_availability"): 3}, "selector delta")
    reused = sum(a[1] == b[1] for _, a, b in catalog)
    require(reused == 259, "executable byte matches")
    old, a = evaluate("81", catalog, inputs, base)
    new, b = evaluate("85", catalog, inputs, base)
    if base:
        require(all(a[f][0] <= b[f][0] and a[f][1] == b[f][1] for f in a), "only additions")
        require({t for f in a for t in b[f][0] - a[f][0]} == ADDED, "added names")
    report = dict(chain_361cd6de=old, chain_878b8f9b=new, tests_added=5, equal_executables=reused,
                  equal_selector_lists=386, failed_selectors=sorted(HOST_CASES), production=False)
    print(json.dumps(report, sort_keys=True, indent=2))


if __name__ == "__main__":
    require(len(sys.argv) in (1, 2), "usage: verify.py [directory-with-original-logs]")
    main(Path(sys.argv[1]).resolve(strict=True) if len(sys.argv) == 2 else None)
