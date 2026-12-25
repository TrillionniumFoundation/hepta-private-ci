"""Read-only gates for the fixed critic run; no scientific module imports."""
import hashlib
import json
import os
from pathlib import Path
import stat
import sys

HERE = Path(__file__).resolve().parent
EXECUTION = ("collect.py", "outer_common.py", "EXECUTION_PROTOCOL.md")
SCIENCE = ("exact_math.py", "node_ledger.py", "other_cases.py", "check_critic.py",
           "INPUT_BINDINGS.json", "EXECUTION_PROTOCOL.md")
COUNTS = {"cases_started": 62, "cases_completed": 62, "named_checks": 366,
          "node_records": 126, "direction_records": 48, "counterexample_records": 4,
          "update_records": 31, "reference_started": 18, "reference_completed": 18}
UPDATES = {"accepted_strict_positive": 15, "accepted_zero_step": 1, "rejected": 15,
           "actual_negative_gain": 9, "positive_gain_rejected": 6}
LIMITS = {"child_wait_seconds": 180, "leader_reap_seconds": 5, "adopted_drain_seconds": 5,
          "supervisor_seconds": 300, "memory_max_bytes": 536870912,
          "cpu_quota_percent": 100, "nice": 10}
OWNER = {"bytes": 7343, "sha256": "a242cbb4618a7db9f4fbad0cfe928137ec27b2637024e3e87c1710e8bd7bb372"}
STDLIB_ROOT = Path("/usr/lib/python3.14")
ALLOWED_STDLIB_LINKS = {
    "_sysconfigdata__x86_64-linux-gnu.py": (
        "_sysconfigdata__linux_x86_64-linux-gnu.py",
        "/usr/lib/python3.14/_sysconfigdata__linux_x86_64-linux-gnu.py"),
    "sitecustomize.py": ("/etc/python3.14/sitecustomize.py", "/etc/python3.14/sitecustomize.py"),
    "config-3.14-x86_64-linux-gnu/libpython3.14.so": (
        "../../x86_64-linux-gnu/libpython3.14.so.1", "/usr/lib/x86_64-linux-gnu/libpython3.14.so.1.0"),
}
LIBPYTHON_INTERMEDIATE = Path("/usr/lib/x86_64-linux-gnu/libpython3.14.so.1")


def need(ok, why):
    if not ok:
        raise ValueError(why)


def identity(path):
    path = Path(os.path.abspath(path))
    need(path == path.resolve() and path.is_file() and not path.is_symlink(), "ordinary canonical file")
    digest, count = hashlib.sha256(), 0
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(65536), b""):
            digest.update(block)
            count += len(block)
    return {"bytes": count, "sha256": digest.hexdigest()}


def put(path, value):
    with path.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(value, sort_keys=True, allow_nan=False) + "\n")
        stream.flush()
        os.fsync(stream.fileno())


def directory(path, names):
    need(path == path.resolve() and path.is_dir(), "ordinary canonical directory")
    need({p.name for p in path.iterdir()} == set(names), "exact directory: " + str(path))
    return {name: identity(path / name) for name in sorted(names)}


def bound_link(path, root):
    """Read only an explicit entry/chain and its ordinary final file; never import it."""
    name = str(path.relative_to(root))
    need(name in ALLOWED_STDLIB_LINKS, "unlisted standard-library link: " + str(path))
    first_text, final_name = ALLOWED_STDLIB_LINKS[name]
    final, current, chain, seen = Path(final_name), path, [], set()
    allowed = {path}
    if name == "config-3.14-x86_64-linux-gnu/libpython3.14.so":
        allowed.add(LIBPYTHON_INTERMEDIATE)
    while current.is_symlink():
        need(current in allowed and current not in seen and len(chain) < 8, "unlisted/cyclic link chain")
        need(current.parent.resolve(strict=True) == current.parent, "ordinary link parent")
        seen.add(current)
        text = os.readlink(current)
        need(chain or text == first_text, "exact first readlink text")
        chain.append({"path": str(current), "link_text": text})
        target = Path(text) if Path(text).is_absolute() else current.parent / text
        current = Path(os.path.normpath(target))
        need(current == final or current in allowed, "declared link-chain target")
    need(chain and current == final and path.resolve(strict=True) == final, "declared final target")
    need(final.parent.resolve(strict=True) == final.parent
         and stat.S_ISREG(final.lstat().st_mode), "ordinary final file; no directory links")
    return {"chain": chain, "target": str(final), "target_identity": identity(final)}


def runtime_check(runtime, allowed_sources):
    need(sys.implementation.name == "cpython" and tuple(sys.version_info[:3]) == (3, 14, 4), "CPython version")
    need("sitecustomize" not in sys.modules and "usercustomize" not in sys.modules, "no site customization import")
    need(sys.flags.isolated == 1 and sys.flags.no_site == 1
         and sys.dont_write_bytecode and not sys.flags.optimize, "I/S/B and assertions")
    executable = Path(sys.executable).resolve()
    need(str(executable) == runtime["executable"]["path"], "actual executable")
    need(identity(executable) == {k: runtime["executable"][k] for k in ("bytes", "sha256")}, "Python bytes")
    cache = Path(runtime["pycache_prefix"])
    need(cache == cache.resolve() and cache.is_dir() and not any(cache.iterdir()), "empty owned pycache")
    need(sys.pycache_prefix is not None and Path(sys.pycache_prefix).resolve() == cache, "actual cache prefix")
    bad = sorted(k for k in ("LD_PRELOAD", "LD_LIBRARY_PATH", "LD_AUDIT") if os.environ.get(k))
    need(not bad, "unbound loader environment keys: " + repr(bad))
    need([str(Path(p).resolve()) for p in sys.path] == runtime["sys_path"], "isolated lookup paths")
    need(all(not Path(p).exists() for p in runtime["absent_search_paths"]), "absent lookup paths remain absent")
    root, pending, inventory, total = Path(runtime["stdlib_root"]), [Path(runtime["stdlib_root"])], [], 0
    need(root == STDLIB_ROOT, "fixed observed standard-library root")
    links = {}
    while pending:
        for path in sorted(pending.pop().iterdir()):
            if path.name in {"site-packages", "__pycache__"}:
                continue
            if path.is_symlink():
                links[str(path)] = bound_link(path, root)
                continue
            mode = path.stat().st_mode
            if stat.S_ISDIR(mode):
                pending.append(path)
            else:
                need(stat.S_ISREG(mode), "ordinary standard library")
                inventory.append(str(path))
                total += path.stat().st_size
                need(len(inventory) <= 4096 and total <= 256 << 20, "bounded standard library")
    need(sorted(inventory) == runtime["stdlib_inventory"], "same complete stdlib inventory")
    need(set(links) == {str(root / n) for n in ALLOWED_STDLIB_LINKS}
         and links == runtime["stdlib_links"], "all three exact readlink chains and target bytes")
    actual = {p: identity(p) for p in runtime["files"]}
    need(actual == runtime["files"], "all frozen runtime bytes")
    module_paths = {}
    for name, module in sorted(sys.modules.items()):
        origin = getattr(module, "__file__", None)
        if origin is not None:
            path = str(Path(origin).resolve())
            need(path in actual or path in allowed_sources, "declared imported module: " + name)
            module_paths[name] = path
    mapped = set()
    for line in Path("/proc/self/maps").read_text().splitlines():
        parts = line.split(maxsplit=5)
        if len(parts) == 6 and parts[5].startswith("/"):
            need(not parts[5].endswith(" (deleted)"), "mapped file not deleted")
            name = str(Path(parts[5]).resolve())
            need(name == str(executable) or name in actual, "declared mapped runtime file")
            mapped.add(name)
    return actual, {"module_files": module_paths, "mapped_files": sorted(mapped)}


def verify(args, execution_freeze):
    fixed, science, owner = HERE.parent, args.science.absolute(), args.owner.absolute()
    need(science == fixed / "recursive_critic_qualification_20261221"
         and owner == fixed / "ownership" / "ownership.py", "fixed sibling layout")
    need({p.name for p in fixed.iterdir()} == {"execution", "ownership", science.name,
         "recursive_critic_bounds_20261221", "recursive_reach_adjoint_20261221"}, "closed fixed root")
    need(directory(HERE, EXECUTION + ("SOURCE_FREEZE.json",))["SOURCE_FREEZE.json"]["sha256"]
         == args.execution_freeze_sha256, "actual outer freeze")
    need(execution_freeze["schema"] == "hepta.ndu.recursive-critic-execution.freeze.v1"
         and execution_freeze["limits"] == LIMITS and execution_freeze["owner"] == OWNER, "outer contract")
    need({n: identity(HERE / n) for n in EXECUTION} == execution_freeze["sources"], "outer sources")
    need(directory(owner.parent, ("ownership.py",))["ownership.py"] == OWNER, "unchanged owner")
    science_ids = directory(science, SCIENCE + ("SOURCE_FREEZE.json",))
    need(science_ids["SOURCE_FREEZE.json"]["sha256"] == args.science_freeze_sha256
         and science_ids["SOURCE_FREEZE.json"] == execution_freeze["science_freeze"], "science freeze binding")
    freeze = json.loads((science / "SOURCE_FREEZE.json").read_text())
    need(freeze["schema"] == "hepta.ndu.recursive-critic-qualification.freeze.v1"
         and freeze["source_publication"] == "d61c6bb6a834cc6c222c7ac8c47755e3b01dcc48"
         and freeze["expected_counts"] == COUNTS and freeze["expected_update_tally"] == UPDATES, "fixed science plan")
    need({n: science_ids[n] for n in SCIENCE} == freeze["sources"], "six science bytes")
    bindings = json.loads((science / "INPUT_BINDINGS.json").read_text())
    inputs = {n: identity(science / n) for n in bindings["files"]}
    need(inputs == bindings["files"] == freeze["input_bindings"], "seven bound input bytes")
    parents = {}
    for name in inputs:
        path = Path(os.path.abspath(science / name))
        need(path.is_relative_to(fixed), "input within fixed tree")
        parents.setdefault(path.parent, []).append(path.name)
    for path, names in parents.items():
        directory(path, names)
    allowed = {str(HERE / n) for n in EXECUTION if n.endswith(".py")} | {str(owner)}
    runtime_ids, loaded = runtime_check(freeze["runtime"], allowed)
    observed = {"outer": {n: identity(HERE / n) for n in EXECUTION + ("SOURCE_FREEZE.json",)},
                "science": science_ids, "inputs": inputs, "owner": OWNER, "runtime": runtime_ids,
                "executable": identity(Path(freeze["runtime"]["executable"]["path"]))}
    return freeze, bindings, {"frozen": observed, "loaded_runtime": loaded}


def science_observation(science, freeze, bindings):
    result = {"source_inventory": {n: {"regular_file": True, "symlink": False}
                                  for n in SCIENCE + ("SOURCE_FREEZE.json",)}}
    paths = {"source/" + n: science / n for n in SCIENCE}
    paths["SOURCE_FREEZE.json"] = science / "SOURCE_FREEZE.json"
    paths.update({"input/" + n: science / n for n in bindings["files"]})
    paths["runtime/executable"] = Path(freeze["runtime"]["executable"]["path"])
    paths.update({"runtime/" + n: Path(n) for n in freeze["runtime"]["files"]})
    result.update({n: identity(p) for n, p in paths.items()})
    return result


def check_output(inner, args, freeze, bindings):
    ids = directory(inner, ("records.jsonl", "RESULT.json", "MANIFEST.json"))
    manifest = json.loads((inner / "MANIFEST.json").read_text())
    need(manifest["files"] == {n: ids[n] for n in ("records.jsonl", "RESULT.json")}, "complete inner manifest")
    result = json.loads((inner / "RESULT.json").read_text())
    need(result["schema"] == "hepta.ndu.recursive-critic-qualification.v1" and result["passed"] is True
         and result["intended_exit_code"] == 0 and result["publication"] == args.publication
         and result["source_freeze_sha256"] == args.science_freeze_sha256, "inner result identity/pass")
    need(result["counts"] == COUNTS and result["groups"] == {"T": 18, "H": 9, "N": 4, "U": 31}
         and result["update_tally"] == UPDATES and not result["failures"] and not result["io_failures"], "full finite counts")
    need(all(result[k] == 0 for k in ("model_calls", "training_updates", "native_calls",
         "torch_calls", "numpy_calls", "new_data_rows")), "zero excluded scientific work")
    need(result["identity_before"] == result["identity_after"] ==
         science_observation(args.science.absolute(), freeze, bindings), "actual scientific before/after")
    kinds, checks, rows, first, last = {}, 0, 0, None, None
    with (inner / "records.jsonl").open() as stream:
        for line in stream:
            row = json.loads(line)
            first = row if first is None else first
            last, rows = row, rows + 1
            kind = row["kind"]
            kinds[kind] = kinds.get(kind, 0) + 1
            if kind == "named_check":
                need(row["passed"] is True, "saved named check passed")
                checks += 1
    need(rows == 578 and checks == 366 and kinds == {"begin": 1, "node": 126, "direction": 48,
         "counterexample": 4, "update": 31, "named_check": 366, "structural_totals": 1, "finished": 1},
         "complete saved record structure")
    need(first["kind"] == "begin" and first["identity"] == result["identity_before"]
         and last["kind"] == "finished" and last["counts"] == COUNTS and not last["failures"]
         and not last["io_failures"] and last["identity_after"] == result["identity_after"], "boundary records")
    return {"files": ids, "counts": COUNTS, "update_tally": UPDATES, "records_rows": rows,
            "scope": "Saved-byte/structure checks; no mathematical recomputation."}
