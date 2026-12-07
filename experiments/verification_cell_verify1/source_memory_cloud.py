"""One sealed CPU capsule for source-memory confirmation and actual costs."""

import importlib.metadata
import json
from pathlib import Path
import platform
import subprocess
import sys
import tarfile
import time
import traceback


def cost_roster(confirmation, protocol, protocol_sha):
    from .model_protocol import digest
    from .software_source_checker_worker import checked_roster
    receipt = json.loads((Path(confirmation)/"SOURCE_ROSTER.json").read_text())
    if (receipt["schema"] != "hepta.first-source-memory-roster.v1"
            or receipt["protocol_sha256"] != protocol_sha
            or receipt["groups_sha256"] != digest(receipt["groups"])
            or receipt["prior_observations_in_roster"] != 0
            or receipt["oracle_inputs_visible_to_selector"] is not False):
        raise ValueError("first generated source-only roster required")
    design = protocol["cost_design"]
    selected = [group for group in receipt["groups"] if group["population"] in design["populations"]
        and int(group["source_group"].rsplit("/", 1)[1]) in design["source_group_indices"]]
    roster = [dict(population=group["population"], **pair) for group in selected for pair in group["pairs"]]
    if (len(selected) != design["source_groups"] or len(roster) != design["pairs"]
            or {group["population"] for group in selected} != set(design["populations"])):
        raise ValueError("fixed cost subset differs from the original generated source roster")
    return checked_roster(roster)


def run(root, output, package_sha):
    root, output = Path(root), Path(output)
    began = time.perf_counter_ns()
    result = dict(schema="hepta.source-memory-cloud-result.v1", status="STARTED", package_sha256=package_sha,
        python=platform.python_version(), actual_model_forwards=0, actual_training_updates=0, device="cpu",
        scope="ordinary public representation and count memory; no seven-cell superiority or adoption")
    try:
        dependency_began = time.perf_counter_ns()
        try:
            installed_version = importlib.metadata.version("numpy")
        except importlib.metadata.PackageNotFoundError:
            installed_version = None
        installation = dict(version_before=installed_version, installation_required=installed_version != "2.1.3")
        if installation["installation_required"]:
            try:
                installed = subprocess.run([sys.executable, "-m", "pip", "install", "--quiet", "--no-user", "numpy==2.1.3"],
                    capture_output=True, text=True, timeout=180)
                installation.update(returncode=installed.returncode, stdout=installed.stdout, stderr=installed.stderr)
            except BaseException as error:
                installation.update(error=dict(type=type(error).__name__, message=str(error)),
                                    wall_ns=time.perf_counter_ns()-dependency_began)
                (root/"dependency_install.json").write_text(json.dumps(installation, sort_keys=True)+"\n")
                raise
            installation["wall_ns"] = time.perf_counter_ns()-dependency_began
            (root/"dependency_install.json").write_text(json.dumps(installation, sort_keys=True)+"\n")
            if installed.returncode:
                raise RuntimeError("pinned NumPy dependency did not install")
        import numpy
        if numpy.__version__ != "2.1.3" or importlib.metadata.version("numpy") != "2.1.3":
            raise ValueError("loaded and installed NumPy differ from the frozen version")
        installation.update(loaded_version=numpy.__version__, wall_ns=time.perf_counter_ns()-dependency_began)
        (root/"dependency_install.json").write_text(json.dumps(installation, sort_keys=True)+"\n")
        result["dependencies"] = installation
        from .model_protocol import canonical, file_sha
        from .source_memory_experiment import read_frozen, run as confirm
        from .software_source_checker import run_cost_study
        frozen = root/"frozen"
        protocol_sha = file_sha(frozen/"PROTOCOL.json")
        protocol, _, _ = read_frozen(frozen, protocol_sha)
        risk = confirm(frozen, protocol_sha, root/"confirmation")
        result["confirmation"] = risk
        # Cost receives the same first-generated cases, never confirmation labels.
        # A risk-gate HOLD does not filter tasks or prevent the fixed cost study.
        roster = cost_roster(root/"confirmation", protocol, protocol_sha)
        cost_protocol = frozen/"SOURCE_CHECKER_PROTOCOL.json"
        cost = run_cost_study(roster, frozen/"CHECKPOINT.json", root/"checker-cost", cost_protocol,
                             protocol["frozen_sha256"][cost_protocol.name])
        result["checker_cost"] = cost
        result.update(status="COMPLETED" if risk["status"] == cost["status"] == "COMPLETED" else "FAILED",
            component_measurement_statuses=dict(confirmation=risk.get("measurement_status"),
                                               checker_cost=cost.get("measurement_status")),
            source_roster_sha256=file_sha(root/"confirmation/SOURCE_ROSTER.json"),
            cost_cohort_sha256=file_sha(root/"checker-cost/COHORT.json"),
            cost_prior_outcomes_loaded=0, protocol_sha256=protocol_sha)
        (root/"SOURCE_HANDOFF.json").write_text(canonical(dict(
            source_roster_sha256=result["source_roster_sha256"], cost_cohort_sha256=result["cost_cohort_sha256"],
            exact_fixed_subset=True, prior_outcomes_loaded=0, repeated_cost_checks_add_independent_samples=0))+"\n")
    except BaseException as error:
        result.update(status="FAILED", error=dict(type=type(error).__name__, message=str(error), traceback=traceback.format_exc()))
    finally:
        result.update(wall_ns=time.perf_counter_ns()-began, transport_status="RESULT_WRITTEN",
            adoption_status="NO_ADOPTION", authority=False, iid_claim=False)
        encoded = json.dumps(result, sort_keys=True, indent=2, allow_nan=False)+"\n"
        (root/"CLOUD_RESULT.json").write_text(encoded)
        (output/"source_memory_result.json").write_text(encoded)
        with tarfile.open(output/"source_memory_evidence.tar.gz", "w:gz") as archive:
            for path in sorted(root.rglob("*")):
                if path.is_file() and "__pycache__" not in path.relative_to(root).parts:
                    archive.add(path, arcname=path.relative_to(root).as_posix())
        print(json.dumps(dict(phase="source_memory_artifacts_finished", status=result["status"],
            component_measurement_statuses=result.get("component_measurement_statuses"),
            wall_seconds=result["wall_ns"]/1e9, error=result.get("error"))), flush=True)
    return result
