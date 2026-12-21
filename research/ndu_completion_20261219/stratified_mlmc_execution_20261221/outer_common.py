"""Outer byte and saved-structure gates; never execute allocation or old oracles."""
import gzip
import hashlib
import json
import os
from pathlib import Path
import stat
import sys

HERE = Path(__file__).resolve().parent
EXECUTION = ("run_once.py", "outer_common.py", "EXECUTION_PROTOCOL_ZH.md")
SCIENCE = ("compare_stratified.py", "PROTOCOL_ZH.md", "INPUT_BINDINGS.json")
ROOTS = ("original_run", "original_execution", "original_source", "cost_run", "cost_source", "receipts")
OWNER = {"bytes": 7343, "sha256": "a242cbb4618a7db9f4fbad0cfe928137ec27b2637024e3e87c1710e8bd7bb372"}
LIMITS = {"inner_deadline_seconds": 600, "child_wait_seconds": 660, "leader_reap_seconds": 5,
          "adopted_drain_seconds": 5, "supervisor_seconds": 1200,
          "required_free_bytes": 268435456, "state_json_bytes_limit": 134217728, "maximum_transitions": 8000000}
PROFILES, PARAMETERS = ("affine", "quadratic", "cubic", "reciprocal", "entropic"), ("1/4", "1/2", "3/4")
BUDGETS = (64, 128, 256, 512, 1024)


def need(ok, why):
    if not ok:
        raise ValueError(why)


def identity(path):
    path = Path(os.path.abspath(path))
    need(path == path.resolve() and path.is_file() and not path.is_symlink(), "Canonical ordinary file")
    digest, size = hashlib.sha256(), 0
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(65536), b""):
            digest.update(chunk)
            size += len(chunk)
    return {"bytes": size, "sha256": digest.hexdigest()}


def read(path):
    return json.loads(path.read_bytes())


def put(path, value):
    with path.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(value, sort_keys=True, allow_nan=False) + "\n")
        stream.flush()
        os.fsync(stream.fileno())


def directory(path, names):
    need(path == path.resolve() and path.is_dir(), "Canonical directory")
    need({p.name for p in path.iterdir()} == set(names), "Exact directory: " + str(path))
    return {n: identity(path / n) for n in sorted(names)}


def runtime_check(runtime, owner):
    need(sys.implementation.name == "cpython" and tuple(sys.version_info[:3]) == (3, 12, 16), "Fixed CPython3.12.16")
    need(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode and not sys.flags.optimize, "I/S/B and assertions")
    executable = Path(sys.executable).resolve()
    need(str(executable) == runtime["executable"]["path"] and identity(executable) ==
         {k: runtime["executable"][k] for k in ("bytes", "sha256")}, "Runtime executable")
    cache = Path(runtime["pycache_prefix"])
    need(cache == cache.resolve() and cache.is_dir() and not any(cache.iterdir())
         and sys.pycache_prefix is not None and Path(sys.pycache_prefix).resolve() == cache, "Empty fixed pycache")
    bad = sorted(k for k in ("LD_PRELOAD", "LD_LIBRARY_PATH", "LD_AUDIT") if os.environ.get(k))
    need(not bad, "Unbound loader environment keys: " + repr(bad))
    need([str(Path(p).resolve()) for p in sys.path] == runtime["sys_path"]
         and all(not Path(p).exists() for p in runtime["absent_search_paths"]), "Actual lookup paths")
    pending, inventory, total = [Path(runtime["stdlib_root"])], [], 0
    while pending:
        for p in sorted(pending.pop().iterdir()):
            if p.name in {"site-packages", "__pycache__"}:
                continue
            need(not p.is_symlink(), "No unbound stdlib link")
            mode = p.stat().st_mode
            if stat.S_ISDIR(mode):
                pending.append(p)
            else:
                need(stat.S_ISREG(mode), "Ordinary stdlib entry")
                inventory.append(str(p)); total += p.stat().st_size
                need(len(inventory) <= 4096 and total <= 256 << 20, "Stdlib bounds")
    need(sorted(inventory) == runtime["stdlib_inventory"], "Complete runtime inventory")
    ids = {p: identity(p) for p in runtime["files"]}
    need(ids == runtime["files"], "Frozen runtime bytes")
    allowed = {str(HERE / n) for n in EXECUTION if n.endswith(".py")} | {str(owner)}
    modules = {}
    for name, module in sorted(sys.modules.items()):
        origin = getattr(module, "__file__", None)
        if origin is not None:
            path = str(Path(origin).resolve())
            need(path in ids or path in allowed, "Bound loaded module: " + name)
            modules[name] = path
    mapped = set()
    for line in Path("/proc/self/maps").read_text().splitlines():
        parts = line.split(maxsplit=5)
        if len(parts) == 6 and parts[5].startswith("/"):
            need(not parts[5].endswith(" (deleted)"), "Mapped runtime file not deleted")
            path = str(Path(parts[5]).resolve())
            need(path == str(executable) or path in ids, "Bound mapped file")
            mapped.add(path)
    return ids, {"module_files": modules, "mapped_files": sorted(mapped)}


def verify(args, outer_freeze):
    source, owner = args.source.absolute(), args.owner.absolute()
    outer_ids = directory(HERE, EXECUTION + ("SOURCE_FREEZE.json",))
    need(outer_ids["SOURCE_FREEZE.json"]["sha256"] == args.execution_freeze_sha256
         and outer_freeze["schema"] == "hepta.mlmc-stratified.execution.freeze.v1"
         and outer_freeze["limits"] == LIMITS
         and {n: outer_ids[n] for n in EXECUTION} == outer_freeze["sources"], "Execution source freeze")
    need(outer_freeze["owner"] == {"path": str(owner), **OWNER} and identity(owner) == OWNER, "Exact old Owner")
    science_ids = directory(source, SCIENCE + ("SOURCE_FREEZE.json",))
    need(science_ids["SOURCE_FREEZE.json"]["sha256"] == args.science_freeze_sha256
         and science_ids["SOURCE_FREEZE.json"] == outer_freeze["science_freeze"], "Science freeze bytes")
    freeze, bindings = read(source / "SOURCE_FREEZE.json"), read(source / "INPUT_BINDINGS.json")
    need(freeze["schema"] == "hepta.mlmc-stratified.freeze.v1"
         and {n: science_ids[n] for n in SCIENCE} == freeze["sources"]
         and freeze["inputs"] == bindings["roots"] and freeze["plan"] == bindings["plan"], "Science source/input binding")
    need(freeze["plan"]["rows"] == 75 and freeze["plan"]["dp_states_including_bases"] == 76035
         and freeze["plan"]["budgets"] == list(BUDGETS), "Fixed complete comparison")
    roots = {n: getattr(args, n).absolute() for n in ROOTS}
    need({n: str(p) for n, p in roots.items()} == freeze["root_paths"], "Actual prepared six roots")
    input_ids = {}
    for key, root in roots.items():
        for name, fixed in bindings["roots"][key].items():
            need(not Path(name).is_absolute() and ".." not in Path(name).parts, "Relative bound input")
            input_ids[key + "/" + name] = identity(root / name)
            need(input_ids[key + "/" + name] == fixed, "Retained input bytes")
    receipt_id = identity(args.publication_receipt)
    need(receipt_id["sha256"] == args.publication_receipt_sha256, "Actual publication receipt bytes")
    receipt = read(args.publication_receipt)
    need(receipt["schema"] == "hepta.mlmc-stratified.publication.v1" and receipt["publication"] == args.publication
         and receipt["remote_content_and_git_blobs_verified"] is True
         and receipt["science"] == freeze["sources"] and receipt["scientific_freeze"] == science_ids["SOURCE_FREEZE.json"]
         and receipt["execution"] == outer_freeze["sources"] and receipt["execution_freeze"] == outer_ids["SOURCE_FREEZE.json"],
         "Full source/freeze publication binding")
    checks = {r["path"]: r for r in receipt["readback_checks"]}
    for folder, names in (("stratified_mlmc_hard_budget_20261221", SCIENCE), ("stratified_mlmc_execution_20261221", EXECUTION)):
        for name in (*names, "SOURCE_FREEZE.json"):
            row = checks["research/ndu_completion_20261219/" + folder + "/" + name]
            need(row["status"] == "fulfilled" and row["content_equal"] is True and row["git_blob_equal"] is True, "Exact Git readback")
    need(receipt["actual_ls_remote"]["exit_code"] == 0 and receipt["actual_ls_remote"]["head"] == args.publication, "Actual remote ref")
    runtime_ids, loaded = runtime_check(freeze["runtime"], owner)
    return freeze, bindings, {"frozen": {"science": science_ids, "execution": outer_ids, "inputs": input_ids,
            "owner": identity(owner), "publication_receipt": receipt_id, "runtime": runtime_ids,
            "python": identity(Path(sys.executable).resolve())}, "loaded_runtime": loaded}


def expected_science_identity(args, bindings):
    source = args.source.absolute()
    result = {"source/" + n: identity(source / n) for n in (*SCIENCE, "SOURCE_FREEZE.json")}
    for key in ROOTS:
        result.update({key + "/" + n: fixed for n, fixed in bindings["roots"][key].items()})
    runtime = read(args.original_source / "SOURCE_FREEZE.json")["runtime"]
    result["runtime/python"] = {k: runtime["python"][k] for k in ("bytes", "sha256")}
    result.update({"runtime/" + n: fixed for n, fixed in (runtime["stdlib_files"] | bindings["additional_stdlib_files"]).items()})
    for prefix, root in (("original_inner", args.original_run / "qualification"),
                         ("cost_inner", args.cost_run / bindings["cost_child"])):
        manifest = read(root / "MANIFEST.json")
        need(manifest["output_complete"] is True, "Closed retained inner")
        result.update({prefix + "/" + n: fixed for n, fixed in manifest["files"].items()})
    result["publication_receipt"] = identity(args.publication_receipt)
    return result


def check_output(inner, args, bindings):
    names = ("LEVEL_MOMENTS.json", "DP_STATES.jsonl.gz", "COMPARISONS.json", "SUMMARY.json", "RESULT.json", "MANIFEST.json")
    ids = directory(inner, names)
    manifest = read(inner / "MANIFEST.json")
    need(manifest["output_complete"] is True and manifest["files"] ==
         {n: ids[n] for n in names if n != "MANIFEST.json"}, "Complete mathematical output manifest")
    result = read(inner / "RESULT.json")
    need(result["schema"] == "hepta.mlmc-stratified.result.v1" and result["passed"] is True
         and result["intended_exit_code"] == 0 and result["errors"] == []
         and result["publication"] == args.publication and result["source_freeze_sha256"] == args.science_freeze_sha256,
         "Scientific result provenance and reported pass")
    need(result["completed_rows"] == 75 and result["states"] == 76035
         and 0 < result["transitions"] <= LIMITS["maximum_transitions"]
         and result["state_json_bytes"] <= LIMITS["state_json_bytes_limit"]
         and all(result[k] == 0 for k in ("new_random_draws", "new_atoms", "model_calls", "training_updates")), "Complete fixed scope")
    need(result["identity_before"] == result["identity_after"] == expected_science_identity(args, bindings), "Exact complete scientific identity scope")
    rows, moments, summary = (read(inner / n) for n in ("COMPARISONS.json", "LEVEL_MOMENTS.json", "SUMMARY.json"))
    families = {(p, q) for p in PROFILES for q in PARAMETERS}
    need(len(moments) == 15 and {(r["profile"], r["p"]) for r in moments} == families, "All retained laws")
    need(len(rows) == 75 and {(r["profile"], r["p"], r["budget"]) for r in rows}
         == {(p, q, b) for p, q in families for b in BUDGETS}, "All fixed law/budget rows")
    for row in rows:
        need(set(row["methods"]) == {"stratified_oracle", "direct_fine", "zero_tail_cap", "conditioned_cap"}, "Four declared methods")
        if row["profile"] == "affine":
            need(row["methods"]["stratified_oracle"]["comparison_to_direct"] == "higher", "All affine negative results retained")
    need(summary["all_rows"] == 75 and all(summary[k] == result[k] for k in ("states", "transitions", "state_json_bytes"))
         and len(summary["timings"]) == 15, "Saved planning summary")
    seen, byte_count, family_counts = set(), 0, {}
    with gzip.open(inner / "DP_STATES.jsonl.gz", "rb") as stream:
        for line in stream:
            byte_count += len(line)
            need(byte_count <= LIMITS["state_json_bytes_limit"], "Bounded expanded state stream")
            row = json.loads(line)
            key = (row["profile"], row["p"], row["level"], row["cost"])
            need(key[:2] in families and key not in seen and -1 <= key[2] <= 4, "Unique DP state key")
            need((key[2] == -1 and key[3] == 0) or (key[2] >= 0 and (1 << (key[2] + 1)) - 1 <= key[3] <= 1024), "Reachable declared state")
            seen.add(key)
            family_counts[key[:2]] = family_counts.get(key[:2], 0) + 1
    need(len(seen) == 76035 and byte_count == result["state_json_bytes"]
         and family_counts == {f: 5069 for f in families}, "Complete compressed state log including EOF/CRC")
    return {"files": ids, "rows": 75, "families": 15, "states": len(seen),
            "transitions_reported_by_science": result["transitions"], "state_json_bytes": byte_count,
            "scope": "Saved-byte and structural validation, no DP or Fraction recomputation."}
