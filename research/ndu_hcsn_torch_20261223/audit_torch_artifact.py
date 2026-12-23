"""Read-only independent Torch artifact audit. Never imports Torch, NumPy or physics."""
import argparse
import csv
import json
from pathlib import Path
import re

from torch_audit_bindings import load
from torch_audit_io import Archive, identity, json_bytes, npz, require, sha
from torch_audit_numerical import finite_differences, numerical
from torch_audit_structure import invalid, structure

AUDIT_PROTOCOL_SHA = "f6a703b6ca3e657a357725c15f46156e44cc6ce3b4e9842fdf4a442317d69da2"
SOURCES = ("audit_torch_artifact.py", "torch_audit_io.py", "torch_audit_bindings.py",
           "torch_audit_numerical.py", "torch_audit_structure.py", "TORCH_ARTIFACT_AUDIT_PROTOCOL.json")


class Retained:
    def __init__(self, archive):
        self.index = archive.json("EVIDENCE_INDEX.json")
        self.arrays, self.used = {}, set()
        expected_paths, count, raw_bytes, scalars = set(), 0, 0, 0
        for name, entry in self.index.items():
            require(re.fullmatch(r"[A-Za-z0-9_.-]+", name) is not None, "Safe logical case name")
            path = "arrays/"+name+".npz"
            require(entry["path"] == path and path not in expected_paths, "Unique indexed NPZ path")
            expected_paths.add(path)
            raw = archive.read(path)
            require(identity(raw) == {"bytes": entry["bytes"], "sha256": entry["sha256"]},
                    "Complete NPZ file identity")
            fields = npz(raw)
            require({key: value.metadata for key, value in fields.items()} == entry["arrays"],
                    "Every NPY dtype/shape/raw-word identity, including 0-D")
            self.arrays[name] = fields
            count += len(fields)
            raw_bytes += sum(len(value.raw) for value in fields.values())
            scalars += sum(value.shape == () for value in fields.values())
        require({name for name in archive.names if name.startswith("arrays/")} == expected_paths,
                "No unindexed or missing NPZ file")
        self.summary = dict(logical_cases=len(self.index), primitive_arrays=count,
            canonical_array_bytes=raw_bytes, scalar_0d_fields=scalars,
            complete_npz_bytes=sum(entry["bytes"] for entry in self.index.values()))

    def case(self, name):
        require(name in self.index, "Missing logical case: "+name)
        self.used.add(name)
        return self.arrays[name], self.index[name]["details"]


def source_seal(expected):
    root = Path(__file__).resolve().parent
    raw = (root/"TORCH_AUDIT_SOURCE_MANIFEST.json").read_bytes()
    require(sha(raw) == expected, "Externally pinned audit source closure")
    manifest = json_bytes(raw)["files"]
    require(set(manifest) == set(SOURCES), "Exact six-file auditor closure")
    for name, wanted in manifest.items():
        require(identity((root/name).read_bytes()) == wanted, "Auditor source identity: "+name)
    require(sha((root/"TORCH_ARTIFACT_AUDIT_PROTOCOL.json").read_bytes()) == AUDIT_PROTOCOL_SHA,
            "Prespecified audit protocol identity")
    return manifest


def runtime_records(archive, status, context):
    records = {}
    for suffix in ("BEFORE", "AFTER"):
        value = archive.json("ENVIRONMENT_"+suffix+".json")
        require(value["computation_device"] == "cpu" and value["torch_threads"] == 1
                and value["torch_interop_threads"] == 1 and value["deterministic_algorithms"] is True
                and value["cpu_autocast_enabled"] is False, "Recorded CPU/determinism environment")
        require(all(v == "1" for v in value["requested_threads"].values()), "Recorded BLAS thread request")
        for name in ("numpy", "scipy", "mpmath", "torch"):
            actual = value["actual_modules"][name]
            require(actual["version"] == value["package_versions"][name]
                    and re.fullmatch(r"[0-9a-f]{64}", actual["module_file_sha256"])
                    and actual["module_file_bytes"] > 0, "Actual/distribution version record")
        pools = value["observed_threadpools"]
        require(pools is None or all(p["num_threads"] == 1 for p in pools if p.get("user_api") == "blas"),
                "Recorded observed BLAS threads")
        records[suffix.lower()] = value
    dependency = context.inputs["dependency_deployment"]
    if dependency["mode"] == "exact_offline_scipy_overlay":
        raw = archive.read("DEPENDENCY_DEPLOYMENT.json")
        item = archive.json("DEPENDENCY_DEPLOYMENT.json")
        require(identity(raw) == {"bytes": dependency["bytes"], "sha256": dependency["sha256"]}
                and dependency["passed"] is True and item["passed"] is True
                and item["base_metadata_unchanged"] is True
                and item["verified_wheel_members"] == 1417
                and item["wheel"]["sha256"] == "72d1717fd3b5e6ec747327ce9bda32d5463f472c9dce9f54499e81fbd50245a1",
                "Exact admitted dependency deployment receipt")
    else:
        require(dependency["mode"] == "existing_installed_dependencies", "Admitted dependency mode")
    for name in ("runtime_before", "runtime_after", "invariants"):
        require(all(value is True for value in status[name].values()), "Recorded runtime/invariant gates")
    return dict(passed=True, before=records["before"], after=records["after"],
        scope="Authenticated saved runtime reports; no new import, ABI test, device or threadpool replay")


def run(args, progress):
    progress["stage"] = "audit_source_identity"
    sources = source_seal(args.audit_source_manifest_sha256)
    require(re.fullmatch(r"[0-9a-f]{64}", args.sha256) is not None
            and re.fullmatch(r"[0-9a-f]{64}", args.vjp_audit_sha256) is not None, "Explicit lowercase artifact hashes")
    require(args.archive.stat().st_size <= 128*1024**2, "Bounded original artifact")
    raw = args.archive.read_bytes()
    require(sha(raw) == args.sha256, "Exact original Torch ZIP identity")
    archive = Archive(raw)
    manifest = archive.manifest()
    progress.update(stage="all_npz_reconstruction", outer_manifest_files=len(manifest))
    retained = Retained(archive)
    progress["retention"] = retained.summary
    require(retained.summary["logical_cases"] == 493, "All 493 prespecified NPZ cases")
    progress["stage"] = "input_checkpoint_source_binding"
    context = load(archive, args.training_archive.read_bytes(), args.original_archive.read_bytes(),
                   args.vjp_audit_sha256)
    status = archive.json("QUALIFICATION_STATUS.json")
    sections = {name: archive.json(name.upper()+"_RESULTS.json")
                for name in ("numerical", "finite_difference", "structure", "invalid")}
    results = {}
    progress["results"] = results
    progress["stage"] = "saved_numeric_comparisons"
    results["numerical"] = numerical(context, retained, sections["numerical"])
    progress["stage"] = "original_scalar_objective_and_stencils"
    bases, differences = finite_differences(context, retained, sections["finite_difference"])
    results["finite_difference_baselines"], results["finite_difference"] = bases, differences
    progress["stage"] = "structure_and_logged_rejections"
    results["structure"] = structure(context, retained, sections["structure"])
    results["invalid"] = invalid(context, retained, sections["invalid"])
    require(retained.used == set(retained.index), "Every indexed logical case must be consumed")
    records = [row for rows in results.values() for row in rows]
    progress["records"] = records
    derived = all(row["passed"] for row in records)
    recorded = all(status.get(key) is True for key in ("completed", "passed", "complete_evidence"))
    recorded &= all(value["passed"] is True for value in sections.values())
    require(status["numerical_cases"] == 96 and status["finite_difference_directions"] == 336
            and status["finite_difference_stencils"] == 1344 and status["structure_cases"] == 20
            and status["invalid_cases"] == 35 and status["expected_evidence_cases"] == 493,
            "Recorded qualification counts")
    require(status["evidence"]["logical_cases"] == retained.summary["logical_cases"]
            and status["evidence"]["arrays"] == retained.summary["primitive_arrays"]
            and status["evidence"]["stored_npz_bytes"] == retained.summary["complete_npz_bytes"],
            "Independent complete retention totals")
    progress["stage"] = "recorded_runtime_and_final_source_identity"
    runtime = runtime_records(archive, status, context)
    require(source_seal(args.audit_source_manifest_sha256) == sources, "Audit source unchanged")
    report = dict(schema="hepta.ndu.torch-independent-artifact-audit.v1",
        passed=bool(derived and recorded), independent_saved_array_gates_passed=derived,
        recorded_qualification_passed=bool(recorded), original_archive_sha256=args.sha256,
        original_archive_bytes=len(raw), outer_manifest_files=len(manifest), retention=retained.summary,
        audit_protocol_sha256=AUDIT_PROTOCOL_SHA,
        audit_source_manifest_sha256=args.audit_source_manifest_sha256, checker_sources=sources,
        scientific_source_manifest_sha256=context.source_manifest_sha256,
        independent_vjp_prerequisite_sha256=args.vjp_audit_sha256,
        expected_counts=dict(numerical=96, finite_difference_baselines=6, finite_difference_coordinates=336,
                             independent_objectives=1344, structure=20, invalid=35),
        observed_counts=dict(numerical_comparisons=sum("comparison" in row for row in results["numerical"]),
            finite_difference_baselines=sum("objective" in row for row in bases),
            finite_difference_coordinates=sum("independent_objectives" in row for row in differences),
            independent_objectives=sum(len(row.get("independent_objectives", [])) for row in differences),
            structure_records=len(results["structure"]), invalid_records=len(results["invalid"])),
        independent_objective_roundoff="128*2^-52*max(1,sum(abs(products))); fixed before outcomes",
        runtime_logged_evidence=runtime, results=results,
        not_replayed=["physical trajectories", "VJP or Torch backward", "encoder matrix products",
            "small-series branch classification from physical parameters", "autograd graph reuse",
            "requires_grad/gradient absence", "version counter mutation and rejection",
            "second-order rejection", "device/engine binding", "actual runtime environment or timing"],
        scope="Every NPY word/shape/dtype is reconstructed; numeric and stencil arithmetic are independent. Logged operations are identified and not claimed to have been independently replayed.")
    return report, records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("archive", "training-archive", "original-archive", "output"):
        parser.add_argument("--"+name, type=Path, required=True)
    for name in ("sha256", "vjp-audit-sha256", "audit-source-manifest-sha256"):
        parser.add_argument("--"+name, required=True)
    args = parser.parse_args()
    require(not args.output.exists(), "Audit output must be a new directory")
    args.output.mkdir(parents=True, exist_ok=False)
    report, records, progress = None, [], {}
    try:
        report, records = run(args, progress)
    except Exception as error:
        records = progress.get("records", [row for group in progress.get("results", {}).values() for row in group])
        report = dict(schema="hepta.ndu.torch-independent-artifact-audit.v1", passed=False,
            original_archive_sha256=args.sha256, audit_source_manifest_sha256=args.audit_source_manifest_sha256,
            failure_type=type(error).__name__, failure=str(error), original_rewritten=False,
            last_stage=progress.get("stage"), retained_partial_findings={key: value for key, value in progress.items()
                if key not in ("stage", "records")},
            scope="Audit failure retained; no candidate, Torch, NumPy, physical process or gradient executed.")
    (args.output/"summary.json").write_text(json.dumps(report, indent=2, sort_keys=True, allow_nan=False)+"\n")
    with (args.output/"case_results.csv").open("x", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=("case", "passed", "audit_error_type", "audit_error"))
        writer.writeheader()
        for item in records:
            writer.writerow({key: item.get(key, "") for key in writer.fieldnames})
    print(json.dumps({key: value for key, value in report.items()
                      if key not in ("results", "runtime_logged_evidence", "checker_sources")}, sort_keys=True))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
