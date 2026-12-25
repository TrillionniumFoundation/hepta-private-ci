"""SOURCE ONLY: finite metadata/closure regression; no Torch, GPU, model or network."""
import argparse
import ast
import copy
import hashlib
import importlib.metadata
import json
from pathlib import Path, PurePosixPath
import sys
import time
import traceback
import zipfile


def require(ok, code):
    if not ok:
        raise ValueError(code)


def ident(path):
    raw = Path(path).read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def save(path, value):
    raw = (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
    with Path(path).open("xb") as f:
        f.write(raw)
        f.flush()
        __import__("os").fsync(f.fileno())


def source_gate(source, sha):
    f = source / "SOURCE_FREEZE.json"
    require(ident(f)["sha256"] == sha, "fixed_candidate_freeze")
    table = json.loads(f.read_bytes())
    require(table["schema"] == "hepta.omni.fulltext.freeze.v1" and len(table["sources"]) == 21,
            "complete_r6_science_count")
    require({p.name for p in source.iterdir()} == set(table["sources"]) | {"SOURCE_FREEZE.json"},
            "closed_source_directory")
    for name, row in table["sources"].items():
        p = source / name
        require(p.is_file() and not p.is_symlink() and ident(p) == row, "fixed_science_source:" + name)
        if name.endswith(".py"):
            ast.parse(p.read_bytes())
    return table


def fixtures(required):
    def item(name, version="1.0", requirements=(), extras=(), python=">=3.10"):
        return {"name": name, "version": version, "requires_dist": list(requirements),
                "provides_extra": list(extras), "requires_python": python}
    base = {n: item(n) for n in required}
    expected = {"funasr": "1.4.30", "packaging": "26.4", "six": "1.17.0",
                "rapidfuzz": "3.14.3", "numpy": "2.4.6"}
    for n, v in expected.items():
        base[n] = item(n, v)
    base["funasr"]["requires_dist"] = [n + ">=1" for n in sorted(required)] + ["unused-global>=1"]
    out = []
    def add(name, accepted, change):
        data = copy.deepcopy(base)
        change(data)
        out.append((name, accepted, data))
    add("complete_selected_missing_unselected_global", True, lambda d: None)
    add("missing_rapidfuzz", False, lambda d: d.pop("rapidfuzz"))
    add("wrong_rapidfuzz", False, lambda d: d["rapidfuzz"].update(version="0.9"))
    add("missing_six", False, lambda d: d.pop("six"))
    add("wrong_pinned_base", False, lambda d: d["numpy"].update(version="2.4.5"))
    add("missing_recursive_requirement", False,
        lambda d: d["numpy"].update(requires_dist=["nested>=2"]))
    def old_nested(d):
        d["numpy"]["requires_dist"] = ["nested>=2"]
        d["nested"] = item("nested", "1.0")
    add("old_recursive_requirement", False, old_nested)
    def addon(d, selected=True, declared=True):
        d["numpy"]["requires_dist"] = ["addon[fast]>=1" if selected else "addon>=1"]
        d["addon"] = item("addon", requirements=['leaf>=2; extra == "fast"'],
                          extras=["fast"] if declared else [])
    add("selected_extra_missing_leaf", False, addon)
    add("inactive_extra_not_required", True, lambda d: addon(d, selected=False))
    add("inactive_python_marker", True,
        lambda d: d["numpy"].update(requires_dist=['absent>=1; python_version < "3.0"']))
    add("invalid_requirement", False,
        lambda d: d["numpy"].update(requires_dist=["not a requirement >>>"]))
    def direct_url(d):
        d["numpy"]["requires_dist"] = ["leaf @ https://example.invalid/leaf.whl"]
        d["leaf"] = item("leaf", "2.0")
    add("unsupported_direct_url", False, direct_url)
    add("undeclared_requested_extra", False, lambda d: addon(d, declared=False))
    add("incompatible_requires_python", False, lambda d: d["numpy"].update(requires_python=">=99"))
    add("missing_selected_funasr_declaration", False,
        lambda d: d["funasr"]["requires_dist"].remove("rapidfuzz>=1"))
    def cycle(d):
        d["numpy"]["requires_dist"] = ["alpha>=1"]
        d["alpha"] = item("alpha", requirements=["numpy>=1"])
    add("cycle_terminates", True, cycle)
    def normalize(d):
        d["numpy"]["requires_dist"] = ["some_name>=1"]
        d["some-name"] = item("some-name")
    add("normalized_requirement_name", True, normalize)
    add("all_missing_rows_retained", False,
        lambda d: d["numpy"].update(requires_dist=["missing-a>=1", "missing-b>=2"]))
    def two_extras(d):
        d["numpy"]["requires_dist"] = ["addon[fast]>=1", "addon[slow]>=1"]
        d["addon"] = item("addon", requirements=['leaf-a>=1; extra == "fast"',
                                                'leaf-b>=1; extra == "slow"'], extras=["fast", "slow"])
        d["leaf-a"], d["leaf-b"] = item("leaf-a"), item("leaf-b")
    add("separate_extra_contexts", True, two_extras)
    def release_padding(d):
        d["numpy"]["requires_dist"] = ["release==1.2.3"]
        d["release"] = item("release", "1.2.3.0")
    add("pep440_release_zero_padding", True, release_padding)
    def base_with_extra(d, complete=False):
        addon(d)
        d["leaf"] = item("leaf", "2.0")
        d["addon"]["requires_dist"].append('base-leaf>=3; extra == ""')
        if complete:
            d["base-leaf"] = item("base-leaf", "3.0")
    add("selected_extra_keeps_missing_base_marker", False, base_with_extra)
    add("selected_extra_and_base_both_present", True, lambda d: base_with_extra(d, complete=True))
    require(len(out) == 22 and sum(a for _, a, _ in out) == 8, "fixed_22_metadata_fixtures")
    return expected, out


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--source", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--parser-wheel", type=Path, required=True)
    p.add_argument("--freeze-sha256", required=True)
    p.add_argument("--checker-sha256", required=True)
    args = p.parse_args()
    require(ident(__file__)["sha256"] == args.checker_sha256, "fixed_regression_source")
    require(sys.flags.isolated and sys.flags.dont_write_bytecode and not sys.flags.optimize,
            "isolated_no_pyc_regression")
    table = source_gate(args.source, args.freeze_sha256)
    require(not args.output.exists(), "new_regression_output")
    args.output.mkdir()
    started, deadline = time.monotonic(), time.monotonic() + 60
    rows = []
    result = {"passed": False, "planned_cases": 27, "planned_accept": 10, "planned_reject": 17,
              "model_calls": 0, "GPU_allocations": 0, "network_requests": 0,
              "native_distance_calls": 0, "scope": "synthetic metadata plans and parser identity only"}
    result["runtime"] = {"python": sys.version, "executable": str(Path(sys.executable).resolve()),
                         "executable_identity": ident(Path(sys.executable).resolve())}
    def record(name, accepted, expected, detail):
        row = {"name": name, "observed_accepted": accepted, "expected_accepted": expected,
               "check_passed": accepted is expected, **detail}
        rows.append(row)
        save(args.output / ("case_%02d.json" % len(rows)), row)
        require(row["check_passed"], "finite_metadata_expectation:" + name)
    try:
        import os
        pycache = Path(sys.pycache_prefix) if sys.pycache_prefix else None
        require(pycache == args.output / "pycache" and not pycache.exists(), "new_explicit_regression_pycache")
        pycache.mkdir()
        target, wh = args.output / "target", args.output / "wheelhouse"
        target.mkdir(); wh.mkdir()
        wheels = json.loads((args.source / "WHEELS.json").read_bytes())
        selected = [x for x in wheels if x["name"] == "packaging"]
        require(len(selected) == 1 and ident(args.parser_wheel) ==
                {"bytes": selected[0]["size"], "sha256": selected[0]["sha256"]}, "fixed_official_parser_wheel")
        copied = wh / selected[0]["filename"]
        with copied.open("xb") as f:
            f.write(args.parser_wheel.read_bytes())
        with zipfile.ZipFile(copied) as z:
            names = set()
            for entry in z.infolist():
                name = PurePosixPath(entry.filename)
                require(entry.filename not in names and not name.is_absolute() and ".." not in name.parts and
                        "\\" not in entry.filename and (entry.external_attr >> 16) & 0o170000 != 0o120000,
                        "bounded_regular_parser_extraction")
                names.add(entry.filename)
                if entry.is_dir():
                    require(entry.file_size == 0, "empty_zip_directory")
                    continue
                require(entry.file_size <= 4 << 20, "parser_member_bound")
                path = target / name
                path.parent.mkdir(parents=True, exist_ok=True)
                with path.open("xb") as f:
                    f.write(z.read(entry))
        sys.path.insert(0, str(args.source))
        import dependency_preflight as candidate
        sys.path.insert(0, str(target))
        wrong = copy.deepcopy(selected); wrong[0]["sha256"] = "0" * 64
        try:
            candidate.verified_parser(target, wh, wrong, deadline)
        except ValueError as exc:
            require(str(exc) == "preflight_whole_pinned_private_wheel", "specific_parser_rejection")
            record("reject_wrong_parser_wheel_before_import", False, False, {"error": str(exc)})
        else:
            record("reject_wrong_parser_wheel_before_import", True, False, {})
        require(not any(n == "packaging" or n.startswith("packaging.") for n in sys.modules),
                "no_parser_import_on_wrong_whole_sha")
        parser, proof = candidate.verified_parser(target, wh, selected, deadline)
        base_versions = json.loads((args.source / "BASE_RUNTIME.json").read_bytes())["base_versions"]
        merged = candidate.selected_expected_versions(base_versions, wheels)
        require(merged["packaging"] == "26.4", "same_base_private_version")
        record("base_private_versions_agree", True, True, {"versions": merged})
        bad_base = dict(base_versions, packaging="26.3")
        try:
            candidate.selected_expected_versions(bad_base, wheels)
        except ValueError as exc:
            require(str(exc) == "private_base_version_agreement", "specific_configuration_rejection")
            record("base_private_conflict_rejected", False, False, {"error": str(exc)})
        else:
            record("base_private_conflict_rejected", True, False, {})
        environment = parser[3]()
        environment.update(python_version="3.13", python_full_version="3.13.18")
        synthetic_parser = (*parser[:3], lambda: dict(environment))
        expected, cases = fixtures(candidate.FUNASR_REQUIRED)
        negative_reason = {
            "missing_rapidfuzz": ("required_dependency", "rapidfuzz"),
            "wrong_rapidfuzz": ("fixed_version", "rapidfuzz"),
            "missing_six": ("required_metadata_missing_or_invalid", "six"),
            "wrong_pinned_base": ("fixed_version", "numpy"),
            "missing_recursive_requirement": ("required_dependency", "nested"),
            "old_recursive_requirement": ("required_dependency", "nested"),
            "selected_extra_missing_leaf": ("required_dependency", "leaf"),
            "invalid_requirement": ("requirement_parse_or_observation", None),
            "unsupported_direct_url": ("required_dependency", "leaf"),
            "undeclared_requested_extra": ("metadata_header", "addon"),
            "incompatible_requires_python": ("requires_python", "numpy"),
            "missing_selected_funasr_declaration": ("incomplete_selected_declarations", "funasr"),
            "all_missing_rows_retained": ("required_dependency", "missing-a"),
            "selected_extra_keeps_missing_base_marker": ("required_dependency", "base-leaf")}
        for name, accepted, data in cases:
            def read_distribution(n):
                if n not in data:
                    raise importlib.metadata.PackageNotFoundError(n)
                return copy.deepcopy(data[n])
            plan = candidate.requirements_plan(expected, synthetic_parser, read_distribution, deadline)
            require(plan["complete"], "fixture_full_observation")
            if not accepted:
                reason, distribution = negative_reason[name]
                require(any(e["reason"] == reason and (distribution is None or
                            e.get("distribution") == distribution) for e in plan["errors"]),
                        "intended_negative_reason:" + name)
            if name == "all_missing_rows_retained":
                missing = {r.get("name") for r in plan["requirements"] if r.get("enforced") and not r["satisfied"]}
                require({"missing-a", "missing-b"} <= missing, "both_missing_requirements_retained")
            if name == "separate_extra_contexts":
                require({("addon", ("fast",)), ("addon", ("slow",))} <=
                        {(r["name"], tuple(r["extras"])) for r in plan["contexts"]}, "both_extra_contexts")
            record(name, plan["passed"], accepted, {"plan": plan})
        observed = candidate.observe_distribution("packaging")
        binding = {"complete": True, "passed": True, "distributions": {"packaging": observed}}
        path = args.output / "BOUND_PLAN.json"
        save(path, binding); pin = ident(path)
        info = candidate.verify_preflight(path, pin, deadline)
        record("exact_saved_metadata_binding", True, True, info)
        with path.open("ab") as f:
            f.write(b" ")
        try:
            candidate.verify_preflight(path, pin, deadline)
        except ValueError as exc:
            require(str(exc) == "fixed_early_requirements_plan", "specific_saved_plan_rejection")
            record("changed_saved_plan_rejected", False, False, {"error": str(exc)})
        else:
            record("changed_saved_plan_rejected", True, False, {})
        require(len(rows) == 27 and sum(r["observed_accepted"] for r in rows) == 10, "all_27_fixed_cases")
        require(not any(n == "torch" or n.startswith("torch.") or n == "rapidfuzz" or
                        n.startswith("rapidfuzz.") for n in sys.modules), "no_science_or_native_import")
        require(not any(pycache.rglob("*")), "no_regression_cache_bytes")
        result["passed"] = True
        result["parser_provenance"] = proof
    except BaseException as exc:
        result["error"] = {"type": type(exc).__name__, "message": str(exc), "traceback": traceback.format_exc()}
    finally:
        result.update(actual_cases=len(rows), actual_accepted=sum(r["observed_accepted"] for r in rows),
                      actual_rejected=sum(not r["observed_accepted"] for r in rows),
                      elapsed_seconds=time.monotonic() - started,
                      torch_imported=any(n == "torch" or n.startswith("torch.") for n in sys.modules))
        try:
            source_gate(args.source, args.freeze_sha256)
        except BaseException as exc:
            result["passed"] = False; result["final_source_error"] = repr(exc)
        save(args.output / "RESULT.json", result)
        print(json.dumps(result, sort_keys=True, separators=(",", ":")), flush=True)
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
