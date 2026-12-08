"""First complete fresh DEV under the predeclared paid online policy protocol."""

import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import platform
import resource
import shutil
import subprocess
import sys
import time


PACKAGE = "experiments/multimodal_output_portfolio/joint_hepta_20261029"
MODULE = PACKAGE.replace("/", ".")


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def cpu():
    return sum(value.ru_utime + value.ru_stime for value in
               (resource.getrusage(resource.RUSAGE_SELF), resource.getrusage(resource.RUSAGE_CHILDREN)))


def write(path, value):
    with Path(path).open("x") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False); stream.write("\n")


def run(args):
    started, started_cpu = time.perf_counter(), cpu()
    source = args.source.resolve()
    if not Path(__file__).resolve().is_relative_to(source) or os.getpriority(os.PRIO_PROCESS, 0) != 10:
        raise ValueError("The actual entry script must belong to the pinned source and run at nice 10")
    if shutil.disk_usage(args.output.parent).free < 4 * 1024 ** 3:
        raise ValueError("Full original online output retention requires at least four GiB free")
    sys.path.insert(0, str(source))
    from experiments.multimodal_output_portfolio.joint_hepta_20261029.evaluate_online_portfolio_v4 import qualification_admission
    from experiments.multimodal_output_portfolio.joint_hepta_20261029.online_portfolio_binding_v4 import load_bound_models
    from experiments.multimodal_output_portfolio.joint_hepta_20261029.online_portfolio_coordinator_v4 import assemble_online
    from experiments.multimodal_output_portfolio.joint_hepta_20261029.online_portfolio_study_v4 import OnlinePlanV4
    from experiments.multimodal_output_portfolio.joint_hepta_20261029.sampled_branch_worker_v3 import verify_source
    from experiments.multimodal_output_portfolio.joint_hepta_20261029.runtime import TARIFF
    import torch
    import numpy
    import PIL

    torch.set_num_threads(1)
    source_manifest = source / "FINAL_SOURCE_MANIFEST.json"
    verify_source(source_manifest, args.source_sha256)
    if sha(args.qualification) != args.qualification_sha256:
        raise ValueError("Qualified policy/source admission differs from its independent pin")
    qualification = json.loads(args.qualification.read_text())
    frozen = Path(qualification["frozen"]); frozen_sha = qualification["FROZEN_BEFORE_DEV_sha256"]
    qualification_admission(args.qualification, args.qualification_sha256,
                            source_sha256=args.source_sha256, frozen_sha256=frozen_sha)
    if qualification["source"] != str(source) or sha(qualification["archive"]["archive"]) != qualification["archive"]["archive_sha256"]:
        raise ValueError("The full source/fit/actual-qualification archive changed")
    versions = {"python": sys.version, "platform": platform.platform(), "torch": str(torch.__version__),
                "numpy": numpy.__version__, "Pillow": PIL.__version__, "torch_threads": torch.get_num_threads()}
    if versions != qualification["versions"]:
        raise ValueError("The actual native environment differs from the bound qualification")
    models, policies, _, cold = load_bound_models(args.checkpoints, frozen, frozen_sha,
        source_sha256=args.source_sha256, parent_frozen_path=args.parent_frozen)
    del models, policies
    plan = OnlinePlanV4()
    supplement = source / PACKAGE / "closure_v3/ONLINE_PORTFOLIO_NATIVE_EXECUTION_V4.md"
    output = args.output.resolve(); output.mkdir(parents=True, exist_ok=False)
    write(output / "PLAN.json", {"schema": "hepta.online-portfolio.first-native-DEV.v4", "population": plan.declaration(),
        "source_manifest_sha256": args.source_sha256, "qualification_sha256": args.qualification_sha256,
        "FROZEN_BEFORE_DEV_sha256": frozen_sha, "execution_supplement_sha256": sha(supplement),
        "cold_policy_bindings": cold, "versions": versions, "host": "rog", "device": "cpu", "nice": 10,
        "formal_DEV_constructed_at_freeze": False, "all_five_arms_and_four_ancestors_retained": True,
        "physical_independence_certified": False, "generation_state_or_output_reused_between_arms": False})
    sealer_path = source / PACKAGE / "closure_v3/compute/seal_sampled_headroom_tree_v3.py"
    spec = importlib.util.spec_from_file_location("online_study_complete_tree_sealer", sealer_path)
    sealer = importlib.util.module_from_spec(spec); spec.loader.exec_module(sealer)
    environment = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1",
                       OPENBLAS_NUM_THREADS="1", VECLIB_MAXIMUM_THREADS="1")
    blocks, archive_receipts, services = [], [], []
    try:
        for index in range(plan.declaration()["source_blocks"]):
            block, cases = plan.block(index)
            key = f"block-{index:02d}"; directory = output / key
            command = [sys.executable, "-m", MODULE + ".evaluate_online_portfolio_v4", "--checkpoint-manifest", str(args.checkpoints),
                "--frozen", str(frozen), "--frozen-sha256", frozen_sha, "--parent-frozen", str(args.parent_frozen),
                "--source-manifest", str(source_manifest), "--source-sha256", args.source_sha256,
                "--output", str(directory), "--index", str(index),
                "--qualification", str(args.qualification), "--qualification-sha256", args.qualification_sha256]
            print(json.dumps({"stage": "BLOCK_START", "index": index, "planned_requests": len(cases)}), flush=True)
            before, before_cpu = time.perf_counter(), cpu()
            with (output / (key + ".stdout")).open("x") as stdout, (output / (key + ".stderr")).open("x") as stderr:
                completed = subprocess.run(command, cwd=source, env=environment, stdout=stdout, stderr=stderr, timeout=900)
            write(output / (key + ".EXECUTION.json"), {"command": command, "exit_code": completed.returncode,
                "cpu_seconds": cpu() - before_cpu, "wall_seconds": time.perf_counter() - before,
                "source_block": block, "host": "rog", "device": "cpu", "nice": 10})
            if completed.returncode != 0:
                raise RuntimeError("An actual source block failed; all partial rows are retained and no request is resampled")
            final = json.loads((directory / "FINAL_SEAL.json").read_text())
            if final["actual_requests"] != 1280:
                raise ValueError("A source block changed the planned actual population")
            archive = sealer.seal(directory, output / "archives" / (key + ".tar.gz"))
            if (archive["actual_trajectories"] != 1280 or archive["actual_media_files"] < final["verified_media_files"]
                    or archive["actual_media_files"] > 5120):
                raise ValueError("A complete archive omitted a validated actual request/output")
            blocks.append({"index": index, "directory": str(directory), "seal_sha256": sha(directory / "FINAL_SEAL.json")})
            archive_receipts.append(archive); services.append(final["service_cost"])
            print(json.dumps({"stage": "BLOCK_VERIFIED", "index": index, "actual_requests": 1280,
                "failed_requests_retained": final["failed_requests_retained"], "archive_bytes": archive["archive_bytes"]}), flush=True)
        write(output / "BLOCKS.json", {"blocks": blocks})
        result = assemble_online(blocks, frozen, frozen_sha, args.parent_frozen, source_manifest,
                                 args.source_sha256, output / "analysis")
        if result["actual_requests"] != 10240 or len(result["models"]) != 4:
            raise ValueError("Final analysis does not retain all planned models, policies and requests")
        verify_source(source_manifest, args.source_sha256)
        files = {str(path.relative_to(output)): sha(path) for path in sorted(output.rglob("*")) if path.is_file()}
        write(output / "ALL_FILES.json", {"files": files})
        elapsed_cpu, elapsed_wall = cpu() - started_cpu, time.perf_counter() - started
        service = sum(services)
        receipt = {"schema": "hepta.online-portfolio.complete-native-DEV.v4", "source_manifest_sha256": args.source_sha256,
            "qualification_sha256": args.qualification_sha256, "FROZEN_BEFORE_DEV_sha256": frozen_sha,
            "RESULTS_sha256": sha(output / "analysis/RESULTS.json"), "all_files_sha256": sha(output / "ALL_FILES.json"),
            "verified_complete_blocks": 8, "actual_requests": 10240, "verified_media_files": result["actual_media_files"],
            "retained_raw_media_files": sum(item["actual_media_files"] for item in archive_receipts),
            "failed_requests_retained": result["failed_requests_retained"], "whole_process_cpu_seconds": elapsed_cpu,
            "whole_process_wall_seconds": elapsed_wall, "service_cost": service,
            "whole_process_cost": service + TARIFF["cpu_second"] * elapsed_cpu + TARIFF["wall_second"] * elapsed_wall,
            "versions": versions, "host": "rog", "device": "cpu", "nested_receipts_are_not_disjoint": True,
            "cost_scope": "worker_entry_through_complete_actual_execution_cold_setup_archiving_analysis_and_final_inventory",
            "excluded_costs": "final_receipt_write_external_scheduling_and_transfers; TRAIN_fit_separately_reported",
            "query_work_in_each_deployed_request_cost": True, "all_original_bytes_retained": True,
            "other_hosts_substituted": False, "physical_independence_certified": False}
        write(output / "NATIVE_RUN.json", receipt)
        print(json.dumps(receipt, sort_keys=True), flush=True)
    except BaseException as exc:
        write(output / "ABORTED.json", {"type": type(exc).__name__, "error": str(exc), "completed_blocks": len(blocks),
            "all_partial_files_retained": True, "failed_requests_resampled": False, "source_manifest_sha256": args.source_sha256})
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("source", "qualification", "checkpoints", "parent-frozen", "output"):
        parser.add_argument("--" + name, required=True, type=Path)
    parser.add_argument("--source-sha256", required=True); parser.add_argument("--qualification-sha256", required=True)
    run(parser.parse_args())
