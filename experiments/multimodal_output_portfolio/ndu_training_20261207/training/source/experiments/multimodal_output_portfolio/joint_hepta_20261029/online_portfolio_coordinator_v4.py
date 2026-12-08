"""Verify all actual online blocks before a complete paired analysis."""

import argparse
import json
from pathlib import Path
import time

from .contract import digest
from .evaluate_online_portfolio_v4 import verify_online_outputs
from .online_portfolio_analysis_v4 import analyze_online
from .online_portfolio_binding_v4 import read_bound_frozen
from .online_portfolio_study_v4 import OnlinePlanV4
from .sampled_branch_worker_v3 import _cpu, _json, _sha, verify_source


def inspect_online_block(directory, seal_sha256, plan, *, index, source_sha256, frozen, frozen_sha256):
    directory = Path(directory).resolve()
    if _sha(directory / "FINAL_SEAL.json") != seal_sha256:
        raise ValueError("An actual block final seal differs from its independent pin")
    seal = json.loads((directory / "FINAL_SEAL.json").read_text())
    inventory_path = directory / "ALL_FILES.json"
    if _sha(inventory_path) != seal["all_files_sha256"]:
        raise ValueError("The actual block inventory changed")
    inventory = json.loads(inventory_path.read_text())["files"]
    actual = {str(path.relative_to(directory)) for path in directory.rglob("*") if path.is_file()}
    if actual != set(inventory) | {"ALL_FILES.json", "FINAL_SEAL.json"}:
        raise ValueError("An actual block has missing or undeclared files")
    for relative, pin in inventory.items():
        path = directory / relative
        if (Path(relative).is_absolute() or ".." in Path(relative).parts or path.is_symlink()
                or any(parent.is_symlink() for parent in path.parents if parent.is_relative_to(directory))
                or not path.resolve().is_relative_to(directory) or _sha(path) != pin):
            raise ValueError("An actual byte changed, is linked or escaped its block")
    block, cases = plan.block(index)
    declaration = json.loads((directory / "PLAN.json").read_text())
    if (seal["schema"] != "hepta.online-portfolio.actual-block-seal.v4"
            or seal["block"] != block or digest(seal["population"]) != digest(plan.declaration())
            or seal["source_manifest_sha256"] != source_sha256 or seal["FROZEN_BEFORE_DEV_sha256"] != frozen_sha256
            or declaration["source_manifest_sha256"] != source_sha256
            or declaration["FROZEN_BEFORE_DEV_sha256"] != frozen_sha256 or declaration["block"] != block
            or declaration["ordered_cases_sha256"] != digest([case.declaration() for case in cases])):
        raise ValueError("A block changed the frozen source, policy binding or complete planned population")
    with (directory / "ROWS.jsonl").open() as stream:
        rows = [json.loads(line) for line in stream]
    policies = {label: {arm: digest(policy) for arm, policy in record["policies"].items()}
                for label, record in frozen["models"].items()}
    verification = verify_online_outputs(directory, rows, cases,
        expected_profile_sha256=digest(frozen["runtime_profile"]), expected_policy_pins=policies)
    if any(seal[key] != value for key, value in verification.items()):
        raise ValueError("A final block count differs from its independently verified actual files")
    return rows, {"directory": str(directory), "seal_sha256": seal_sha256, "verification": verification,
                  "all_files_sha256": seal["all_files_sha256"], "block": block}


def assemble_online(blocks, frozen_path, frozen_sha256, parent_frozen_path,
                     source_manifest, source_sha256, output, *, integration=False):
    started, started_cpu = time.perf_counter(), _cpu()
    source = verify_source(source_manifest, source_sha256)
    frozen, _ = read_bound_frozen(frozen_path, frozen_sha256, source_sha256=source_sha256,
                                  parent_frozen_path=parent_frozen_path)
    plan = OnlinePlanV4(integration)
    indexes = [block["index"] for block in blocks]
    if len(indexes) != len(set(indexes)) or set(indexes) != set(range(plan.declaration()["source_blocks"])):
        raise ValueError("Every complete source block is required; none may be repeated or omitted")
    rows, receipts = [], []
    for block in sorted(blocks, key=lambda item: item["index"]):
        current, receipt = inspect_online_block(block["directory"], block["seal_sha256"], plan, index=block["index"],
            source_sha256=source_sha256, frozen=frozen, frozen_sha256=frozen_sha256)
        rows.extend(current); receipts.append(receipt)
    results = analyze_online(rows, plan)
    results.update(source_manifest_sha256=source_sha256, FROZEN_BEFORE_DEV_sha256=frozen_sha256,
                   complete_actual_block_receipts=receipts, global_static_choices={name: value["global_static_choice"]
                       for name, value in frozen["models"].items()})
    output = Path(output); output.mkdir(parents=True, exist_ok=False)
    _json(output / "RESULTS.json", results)
    verify_source(source_manifest, source_sha256)
    files = {str(path.relative_to(output)): _sha(path) for path in sorted(output.rglob("*")) if path.is_file()}
    _json(output / "ALL_FILES.json", {"files": files})
    elapsed_cpu, elapsed_wall = _cpu() - started_cpu, time.perf_counter() - started
    from .runtime import TARIFF
    _json(output / "FINAL_SEAL.json", {"schema": "hepta.online-portfolio.complete-analysis-seal.v4",
        "source": source, "all_files_sha256": _sha(output / "ALL_FILES.json"),
        "RESULTS_sha256": _sha(output / "RESULTS.json"), "actual_requests": len(rows),
        "offline_cpu_seconds": elapsed_cpu, "offline_wall_seconds": elapsed_wall,
        "offline_physical_cost": TARIFF["cpu_second"] * elapsed_cpu + TARIFF["wall_second"] * elapsed_wall,
        "included_in_outer_whole_process_only": True,
        "scope": "complete_actual_file_readback_and_source_bootstrap_through_inventory"})
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("blocks", "frozen", "parent-frozen", "source-manifest", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--frozen-sha256", required=True); parser.add_argument("--source-sha256", required=True)
    parser.add_argument("--integration", action="store_true")
    args = parser.parse_args()
    results = assemble_online(json.loads(args.blocks.read_text())["blocks"], args.frozen, args.frozen_sha256,
        args.parent_frozen, args.source_manifest, args.source_sha256, args.output, integration=args.integration)
    print(json.dumps({"actual_requests": results["actual_requests"],
                      "failed_requests_retained": results["failed_requests_retained"]}), flush=True)
