"""R7: owning-distribution metadata and the unchanged selected-path requirement gate."""
import hashlib
import importlib
import importlib.metadata
import json
from pathlib import Path
import sys
import time
import zipfile
from full_common import identity, require, write_json
from official_wheels import normalized, parse_record, top_level_dist_info
from loaded_closure import wheel_destination

FUNASR_REQUIRED = frozenset(("scipy", "threadpoolctl", "librosa", "soundfile", "numpy",
    "pyyaml", "tqdm", "requests", "regex", "omegaconf", "huggingface-hub",
    "safetensors", "transformers", "sentencepiece", "kaldiio", "rapidfuzz"))
MAX_DISTS, MAX_CONTEXTS, MAX_ROWS, PLAN_CAP = 128, 256, 4096, 4 << 20


def verified_parser(target, wheelhouse, wheels, deadline):
    target = Path(target).resolve(strict=True)
    require(not any(n == "packaging" or n.startswith("packaging.") for n in sys.modules),
            "parser_not_imported_before_fixed_bytes")
    require(sys.flags.dont_write_bytecode and sys.pycache_prefix is not None and
            Path(sys.pycache_prefix).is_dir() and not any(Path(sys.pycache_prefix).rglob("*")),
            "preflight_fresh_no_write_pycache")
    dists = list(importlib.metadata.distributions(path=[str(target)]))
    expected = {normalized(w["name"]): w["version"] for w in wheels}
    actual = {normalized(d.metadata["Name"]): d.version for d in dists}
    require(actual == expected and len(dists) == len(wheels), "preflight_exact_target")
    known, metadata_proofs = {}, {}
    for item in wheels:
        require(time.monotonic() < deadline, "private_metadata_deadline")
        path = Path(wheelhouse) / item["filename"]
        got = identity(path)
        require(got["sha256"] == item["sha256"] and
                (item.get("size") is None or got["bytes"] == item["size"]),
                "preflight_whole_pinned_private_wheel")
        with zipfile.ZipFile(path) as z:
            record_name = top_level_dist_info(z.namelist(), item["name"], item["version"], "RECORD")
            require(z.getinfo(record_name).file_size <= 4 << 20, "private_record")
            rows = parse_record(z.read(record_name))
            require(record_name in rows and rows[record_name] is None, "private_record_self_blank")
        metadata = top_level_dist_info(rows, item["name"], item["version"], "METADATA")
        for name, expected_row in rows.items():
            if expected_row is None:
                continue
            wanted = name == metadata or (item["name"] == "packaging" and name.startswith("packaging/"))
            if not wanted:
                continue
            installed = wheel_destination(target, name)
            require(installed is not None and not installed.is_symlink(), "private_member_location")
            require(identity(installed) == expected_row, "private_member_exact:" + name)
            if name == metadata:
                metadata_proofs[normalized(item["name"])] = expected_row
            else:
                known[str(installed.resolve(strict=True))] = expected_row
    require(expected.get("packaging") == "26.4" and known, "fixed_packaging_parser")
    package = target / "packaging"
    require(not package.is_symlink() and
            {str(p.resolve()) for p in package.rglob("*") if p.is_file()} == set(known) and
            not any(p.is_symlink() for p in package.rglob("*")), "complete_parser_tree")
    from packaging.requirements import Requirement
    from packaging.specifiers import SpecifierSet
    from packaging.version import Version
    from packaging.markers import default_environment
    for name, module in tuple(sys.modules.items()):
        if name == "packaging" or name.startswith("packaging."):
            path = str(Path(module.__file__).resolve(strict=True))
            require(path in known and identity(path) == known[path], "parser_module_origin")
    require(time.monotonic() < deadline, "verified_parser_before_deadline")
    return (Requirement, SpecifierSet, Version, default_environment), {
        "files": known, "private_metadata": metadata_proofs, "version": "26.4"}


def observe_distribution(name):
    dist = importlib.metadata.distribution(name)
    require(normalized(dist.metadata["Name"]) == name, "metadata_distribution_name")
    member = top_level_dist_info(dist.files or [], name, dist.version, "METADATA")
    path = Path(dist.locate_file(member))
    return {"name": name, "version": dist.version, "requires_python": dist.metadata.get("Requires-Python"),
            "requires_dist": list(dist.requires or []),
            "provides_extra": list(dist.metadata.get_all("Provides-Extra", [])),
            "metadata": identity(path, 4 << 20), "metadata_path": str(path.resolve()),
            "official_native_files_verified": False}


def requirements_plan(expected, parser, read_distribution, deadline):
    Requirement, SpecifierSet, Version, default_environment = parser
    env = default_environment()
    contexts = [(name, ()) for name in sorted(expected)]
    seen, distributions, rows, errors, root_checks = set(), {}, [], [], []
    selected_funasr = set()
    def observe(name):
        if name not in distributions:
            require(len(distributions) < MAX_DISTS, "preflight_distribution_bound")
            try:
                value = read_distribution(name)
                require(value["name"] == name, "preflight_named_distribution")
                distributions[name] = value
            except Exception as exc:
                distributions[name] = {"name": name, "version": None,
                    "error": {"type": type(exc).__name__, "message": str(exc)[:2048]}}
        return distributions[name]
    while contexts:
        require(time.monotonic() < deadline, "complete_metadata_before_deadline")
        name, extras = contexts.pop(0)
        state = (name, extras)
        if state in seen:
            continue
        require(len(seen) < MAX_CONTEXTS, "preflight_context_bound")
        seen.add(state)
        data = observe(name)
        if "error" in data:
            errors.append({"distribution": name, "reason": "required_metadata_missing_or_invalid"})
            continue
        try:
            Version(data["version"])
            if name in expected:
                accepted = data["version"] == expected[name]
                root_checks.append({"name": name, "expected": expected[name],
                                    "observed": data["version"], "accepted": accepted})
                if not accepted:
                    errors.append({"distribution": name, "reason": "fixed_version"})
            rp = data.get("requires_python")
            if rp and Version(env["python_full_version"]) not in SpecifierSet(rp):
                errors.append({"distribution": name, "reason": "requires_python", "requires_python": rp})
            declared = {normalized(x) for x in data.get("provides_extra", [])}
            require(set(extras) <= declared, "requested_extra_declared")
        except Exception as exc:
            errors.append({"distribution": name, "reason": "metadata_header",
                           "type": type(exc).__name__, "message": str(exc)[:2048]})
        for text in data.get("requires_dist", []):
            require(len(rows) < MAX_ROWS and isinstance(text, str) and len(text) <= 8192,
                    "bounded_complete_requirement_rows")
            row = {"parent": name, "parent_extras": list(extras), "requirement": text,
                   "active": None, "enforced": None, "observed_version": None, "satisfied": False}
            try:
                req = Requirement(text)
                child = normalized(req.name)
                active = req.marker is None or any(req.marker.evaluate({**env, "extra": extra})
                                                   for extra in ("", *extras))
                enforced = active and (name != "funasr" or child in FUNASR_REQUIRED)
                row.update(name=child, active=active, enforced=enforced, extras=sorted(req.extras))
                if active:
                    observed = observe(child)
                    row["observed_version"] = observed["version"]
                    row["satisfied"] = (req.url is None and observed["version"] is not None and
                                        Version(observed["version"]) in req.specifier)
                    if enforced:
                        if not row["satisfied"]:
                            errors.append({"distribution": child, "parent": name,
                                           "reason": "required_dependency", "requirement": text})
                        contexts.append((child, tuple(sorted(normalized(x) for x in req.extras))))
                        if name == "funasr":
                            selected_funasr.add(child)
            except Exception as exc:
                row["error"] = {"type": type(exc).__name__, "message": str(exc)[:2048]}
                errors.append({"parent": name, "reason": "requirement_parse_or_observation",
                               "requirement": text, **row["error"]})
            rows.append(row)
    if not FUNASR_REQUIRED <= selected_funasr:
        errors.append({"distribution": "funasr", "reason": "incomplete_selected_declarations",
                       "missing": sorted(FUNASR_REQUIRED - selected_funasr)})
    return {"schema": "hepta.omni.r6.selected-requirements.v1", "complete": True,
            "passed": not errors, "environment": env, "root_checks": root_checks,
            "distributions": distributions, "contexts": [
                {"name": n, "extras": list(e)} for n, e in sorted(seen)],
            "requirements": rows, "errors": errors, "full_funasr_distribution_health_claimed": False,
            "nonselected_funasr_requirements_observed_but_not_promoted": True,
            "native_abi_verified": False, "model_imported": False}


def selected_expected_versions(expected_base, wheels):
    expected = {normalized(n): v for n, v in expected_base.items()}
    require(len(expected) == len(expected_base), "unambiguous_base_names")
    for item in wheels:
        name = normalized(item["name"])
        require(name not in expected or expected[name] == item["version"], "private_base_version_agreement")
        expected[name] = item["version"]
    return expected


def record_setuptools_preload(output, deadline, emit):
    roots = {"setuptools", "pkg_resources", "_distutils_hack", "distutils"}
    modules = {name: getattr(module, "__file__", None) for name, module in tuple(sys.modules.items())
               if name.split(".")[0] in roots}
    require(len(modules) <= 1024 and all(p is None or isinstance(p, str) for p in modules.values()),
            "bounded_early_setuptools_module_observation")
    row = {"schema": "hepta.omni.setuptools-preload-observation.v1", "modules": modules,
           "official_sources_verified": False, "modules_removed_or_replaced": False,
           "scope": "paths already present after provider startup; observation only"}
    require(len(json.dumps(row).encode()) <= 131072, "early_setuptools_record_extent")
    path = Path(output) / "SETUPTOOLS_PRELOAD_OBSERVATION.json"
    write_json(path, row)
    pin = identity(path)
    emit({"event": "setuptools_preload_paths_observed", "modules": len(modules),
          "record_identity": pin, "official_sources_verified": False})
    require(time.monotonic() < deadline, "setuptools_observation_return_before_deadline")
    return pin


def preflight(target, wheelhouse, wheels, expected_base, output, deadline, emit):
    require(not any(n == "torch" or n.startswith("torch.") for n in sys.modules),
            "requirements_before_torch_import")
    preload = record_setuptools_preload(output, deadline, emit)
    expected = selected_expected_versions(expected_base, wheels)
    require("setuptools" not in expected, "provider_setuptools_not_replaced_by_private_pin")
    parser, proof = verified_parser(target, wheelhouse, wheels, deadline)
    require(expected.get("rapidfuzz") == "3.14.3" and expected.get("six") == "1.17.0",
            "fixed_required_funasr_additions")
    plan = requirements_plan(expected, parser, observe_distribution, deadline)
    plan["parser_identity"] = proof
    raw = (json.dumps(plan, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
    require(len(raw) <= PLAN_CAP, "complete_requirements_plan_bound")
    # Durable complete table precedes any rejection and all large wheel streams.
    write_json(Path(output) / "DEPENDENCY_REQUIREMENTS_PLAN.json", plan)
    emit({"event": "selected_requirements_observed_before_large_downloads",
          "passed": plan["passed"], "distributions": len(plan["distributions"]),
          "requirement_rows": len(plan["requirements"]), "errors": plan["errors"],
          "plan_identity": identity(Path(output) / "DEPENDENCY_REQUIREMENTS_PLAN.json")})
    for path, expected_row in proof["files"].items():
        require(identity(path) == expected_row, "parser_unchanged_after_metadata")
    require(time.monotonic() < deadline, "requirements_return_before_deadline")
    require(plan["passed"], "complete_selected_dependency_requirements")
    return {"passed": True, "plan_identity": identity(Path(output) / "DEPENDENCY_REQUIREMENTS_PLAN.json"),
            "distributions": len(plan["distributions"]), "requirements": len(plan["requirements"]),
            "setuptools_preload_observation": preload,
            "full_funasr_distribution_health_claimed": False}


def verify_preflight(path, expected_identity, deadline):
    require(identity(path) == expected_identity, "fixed_early_requirements_plan")
    plan = json.loads(Path(path).read_bytes())
    require(plan["complete"] and plan["passed"], "complete_early_requirements_pass")
    count = 0
    for name, row in plan["distributions"].items():
        require(time.monotonic() < deadline, "metadata_recheck_deadline")
        if "metadata" in row:
            require(identity(row["metadata_path"], 4 << 20) == row["metadata"] and
                    importlib.metadata.version(name) == row["version"],
                    "dependency_metadata_unchanged:" + name)
            count += 1
    require(time.monotonic() < deadline, "metadata_recheck_return_deadline")
    return {"observed_metadata_files_rechecked": count, "plan_identity": expected_identity}


def qualify_required_additions(module_identity, emit, deadline):
    rapid, rapid_identity = module_identity("rapidfuzz")
    six, six_identity = module_identity("six")
    lev, lev_identity = module_identity("rapidfuzz.distance.Levenshtein")
    backend = lev.distance.__module__
    require(backend.startswith("rapidfuzz.distance.metrics_cpp"), "actual_rapidfuzz_native_backend")
    native, native_identity = module_identity(backend)
    rows = []
    for left, right, expected in (("", "", 0), ("abc", "axc", 1), ("kitten", "sitting", 3)):
        emit({"event": "required_dependency_probe_attempt", "index": len(rows),
              "left": left, "right": right, "expected": expected})
        value = lev.distance(left, right)
        emit({"event": "required_dependency_probe_return", "index": len(rows), "observed": value})
        require(type(value) is int and value == expected, "finite_rapidfuzz_native_distance")
        rows.append({"left": left, "right": right, "expected": expected, "observed": value})
    require(six.PY3 is True and rapid.__version__ == "3.14.3", "required_addition_runtime_identity")
    require(time.monotonic() < deadline, "required_additions_before_deadline")
    report = {"checks": rows, "native_calls": 3, "linear_macs": 0, "model_forwards": 0,
              "backend": backend, "modules": {"rapidfuzz": rapid_identity, "six": six_identity,
              "rapidfuzz.distance.Levenshtein": lev_identity, backend: native_identity}}
    emit({"event": "required_funasr_additions_qualified", **report})
    return report
