"""Byte-only gates; numerical modules are imported only after a complete snapshot."""
import hashlib
import json
import os
from pathlib import Path
import stat
import sys

SOURCE_NAMES = {"step_math.py", "step_case.py", "primitive_checks.py", "envelope_checks.py", "qualify.py", "gate.py",
                "WORK_PLAN.json", "PROTOCOL_ZH.md", "SOURCE_BINDINGS.json"}
REFERENCE_NAMES = {"finite_ndu.py", "joint_history_graph.py", "joint_global_bounds.py",
                   "joint_interval_primitives.py", "interval_math.py"}


def need(ok, label):
    if not ok:
        raise ValueError(label)


def identity(path):
    path = Path(path)
    resolved = path.resolve(strict=True)
    before = resolved.stat()
    need(stat.S_ISREG(before.st_mode), "ordinary_identity_target")
    digest = hashlib.sha256()
    with resolved.open("rb") as stream:
        for block in iter(lambda: stream.read(1048576), b""):
            digest.update(block)
    after = resolved.stat()
    fields = ("st_dev", "st_ino", "st_mode", "st_nlink", "st_size", "st_mtime_ns", "st_ctime_ns")
    need(all(getattr(before, k) == getattr(after, k) for k in fields), "stable_file_identity")
    return dict(path=str(path), resolved_path=str(resolved), bytes=after.st_size,
                sha256=digest.hexdigest())


def checked(row):
    for link in row.get("links", []):
        need(os.readlink(link["path"]) == link["target"], "runtime_symlink")
    got = identity(row["path"])
    target = row.get("resolved_path", row.get("resolved"))
    need(target == got["resolved_path"] and all(row[k] == got[k] for k in ("bytes", "sha256")),
         "fixed_identity:" + row["path"])
    if "nlink" in row:
        need(Path(target).stat().st_nlink == row["nlink"], "runtime_link_count")
    return got


def closed_directory(path, names):
    need(path.is_dir() and not path.is_symlink() and path.resolve() == path, "canonical_source_directory")
    members = list(path.iterdir())
    need({p.name for p in members} == set(names), "closed_file_set:" + str(path))
    need(all(p.is_file() and not p.is_symlink() for p in members), "ordinary_closed_source_files")


def manifest_members(root):
    result = set()
    for directory, dirs, files in os.walk(root, followlinks=False):
        current = Path(directory)
        need(current.resolve(strict=True) == current, "no_implicit_runtime_directory_link")
        need(all(not (current / name).is_symlink() for name in dirs), "no_runtime_directory_link")
        dirs[:] = sorted(name for name in dirs if name != "__pycache__")
        for name in files:
            path = current / name
            need(not path.is_symlink() and stat.S_ISREG(path.lstat().st_mode), "ordinary_numpy_file")
            if path.suffix != ".pyc":
                result.add(str(path))
    return result


def runtime_snapshot(frozen):
    docs, identities = {}, []
    for name, row in frozen["runtime_manifests"].items():
        identities.append(checked(row))
        docs[name] = json.loads(Path(row["path"]).read_text())
    need(set(docs) == {"base", "extra", "numpy", "metadata_actual"}, "runtime_document_set")
    base, extra, numpy = docs["base"], docs["extra"], docs["numpy"]
    need(base["schema"] == "hepta.joint-step.numpy-runtime-base.v1", "numpy_base_projection")
    actual = docs["metadata_actual"]
    need(actual["schema"] == "hepta.joint-step.numpy-metadata-actual.v1"
         and actual["exit_code"] == 0 and actual["state"] == "succeeded"
         and actual["timed_out"] is False and actual["output_complete"] is True
         and actual["output_durable"] is True and actual["terminal_publication_confirmed"] is True
         and actual["stdout_eof"] is True and actual["stderr_eof"] is True
         and actual["numpy_files_sha256"] == frozen["runtime_manifests"]["numpy"]["sha256"],
         "actual_metadata_success")
    need(extra["schema"] == "hepta.selected-qplus-path.runtime-extra.v1"
         and numpy["schema"] == "hepta.joint-step.numpy-runtime-files.v1"
         and numpy["before_after_equal"] is True and numpy["numerical_imports"] == 0,
         "inherited_and_fresh_metadata_schemas")
    need(sys.version == base["python_version"] == numpy["python_version"]
         and sys.executable == base["executable"], "actual_interpreter")
    for link in base["link_chain"]:
        need(os.readlink(link["path"]) == link["target"], "interpreter_link_chain")
    rows = list(extra["files"].values())
    rows.extend(base[key] for key in ("python_binary", "libpython", "venv_config"))
    rows.extend(base["packages"]["numpy"]["files"])
    rows.extend(numpy["files"].values())
    need(base["packages"]["numpy"]["version"] == "2.3.5", "retained_numpy_version")
    site = frozen["numpy_site"]
    roots = [str(Path(site) / name) for name in ("numpy", "numpy.libs", "numpy-2.3.5.dist-info")]
    need(numpy["roots"] == roots, "fixed_numpy_roots")
    need(set().union(*(manifest_members(Path(p)) for p in roots)) == set(numpy["files"]),
         "exact_numpy_file_inventory")
    stdlib = Path("/usr/lib/python3.14")
    stdlib_paths = set()
    for path in stdlib.rglob("*"):
        need(not (path.is_symlink() and path.is_dir()), "no_stdlib_directory_link")
        if path.is_file() and path.suffix in (".py", ".so"):
            stdlib_paths.add(str(path))
    expected_stdlib = {p for p in extra["files"] if p.startswith(str(stdlib) + "/")}
    need(stdlib_paths == expected_stdlib, "exact_stdlib_file_inventory")
    need(not Path("/usr/lib/python314.zip").exists()
         and not Path("/usr/lib/python314.zip").is_symlink(), "no_unpinned_stdlib_zip")
    identities.extend(checked(row) for row in rows)
    return identities, list(extra["startup_sys_path"]), site


def snapshot(args, loaded=False, extra_sources=()):
    here = Path(__file__).resolve().parent
    need(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode
         and sys.flags.optimize == 0 and __debug__, "I_S_B_no_O")
    need(sys.pycache_prefix is not None, "explicit_fresh_cache")
    cache = Path(sys.pycache_prefix)
    need(cache.is_dir() and not cache.is_symlink() and not any(cache.iterdir()), "fresh_empty_cache")
    need(here.resolve() == here and not here.is_symlink(), "canonical_science_root")
    need({p.name for p in here.iterdir()} == SOURCE_NAMES | {"SOURCE_FREEZE.json", "references"},
         "closed_science_with_one_reference_directory")
    need(all((here / n).is_file() and not (here / n).is_symlink()
             for n in SOURCE_NAMES | {"SOURCE_FREEZE.json"}), "ordinary_science_sources")
    sf = identity(here / "SOURCE_FREEZE.json")
    need(sf["sha256"] == args.freeze_sha256, "source_freeze_hash")
    frozen = json.loads((here / "SOURCE_FREEZE.json").read_text())
    need(frozen["schema"] == "hepta.joint-step.source-freeze.v1"
         and set(frozen["sources"]) == SOURCE_NAMES, "source_freeze_schema_and_members")
    identities = [sf]
    for name, row in sorted(frozen["sources"].items()):
        got = identity(here / name)
        need(all(got[k] == row[k] for k in ("bytes", "sha256")), "source_bytes:" + name)
        identities.append(got)
    bindings = json.loads((here / "SOURCE_BINDINGS.json").read_text())
    references = Path(frozen["reference_root"])
    need(references == here / "references", "fixed_reference_subdirectory")
    closed_directory(references, REFERENCE_NAMES)
    need(set(frozen["references"]) == REFERENCE_NAMES == set(bindings["references"]), "reference_names")
    for name, row in sorted(frozen["references"].items()):
        need(row["path"] == str(references / name) and
             all(row[k] == bindings["references"][name][k] for k in ("bytes", "sha256")),
             "original_reference_binding")
        identities.append(checked(row))
    runtime, startup, site = runtime_snapshot(frozen)
    identities.extend(runtime)
    expected_path = [str(here), str(references), *startup, site] if loaded else [str(here), *startup]
    need(sys.path == expected_path and "sitecustomize" not in sys.modules
         and "usercustomize" not in sys.modules, "explicit_import_path_only")
    pub = identity(args.publication)
    need(pub["sha256"] == args.publication_sha256, "publication_receipt_identity")
    published = json.loads(Path(args.publication).read_text())
    need(published["schema"] == "hepta.joint-step.science-publication.v1"
         and published["source_freeze_sha256"] == sf["sha256"]
         and published["all_source_readbacks_equal"] is True
         and published["git_ref_exit_code"] == 0 and published["git_ref_matches_commit"] is True,
         "actual_source_publication")
    identities.append(pub)
    identities.extend(extra_sources)  # The frozen outer supplies only its already-verified source identities.
    covered = {row["resolved_path"] for row in identities}
    for name, module in tuple(sys.modules.items()):
        filename = getattr(module, "__file__", None)
        if isinstance(filename, str) and filename:
            need(str(Path(filename).resolve(strict=True)) in covered, "unfrozen_loaded_module:" + name)
    need("torch" not in sys.modules, "no_torch_model_runtime")
    return dict(identities=identities, source_freeze_sha256=sf["sha256"]), frozen


def save(path, value):
    with Path(path).open("x", encoding="utf-8") as stream:
        json.dump(value, stream, allow_nan=False, sort_keys=True, separators=(",", ":"))
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())


def inventory(root):
    rows = []
    for path in sorted(Path(root).rglob("*")):
        need(not path.is_symlink(), "output_no_symlink")
        if path.is_dir():
            continue
        need(path.is_file(), "output_regular")
        row = identity(path)
        rows.append(dict(path=str(path.relative_to(root)), bytes=row["bytes"], sha256=row["sha256"]))
    return rows

