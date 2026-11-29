"""One cold-start solver ablation of the already executed V2 halfspaces."""
import argparse
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import sys
import time
import traceback

ROOT = Path(__file__).resolve().parent


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    for name in ("inputs", "pinned", "original-protocol", "v2-result", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    started, cpu = time.monotonic(), time.process_time()
    protocol_path = ROOT / "PROTOCOL_FROZEN.json"
    protocol = json.loads(protocol_path.read_text())
    for name, expected in protocol["source_sha256"].items():
        if digest(ROOT / name) != expected:
            raise ValueError("new source changed: " + name)
    base_root = ROOT.parent / "wsp_renewal_safe_q_20261129"
    for name, expected in protocol["v1_source_sha256"].items():
        if digest(base_root / name) != expected:
            raise ValueError("immutable V1 source changed: " + name)
    exact_root = ROOT.parent / "wsp_renewal_exact_certificate_20261129"
    if digest(exact_root / "exact_dag_certificate.py") != protocol["exact_certificate_sha256"]:
        raise ValueError("independent exact checker changed")
    gain_root = ROOT.parent / "wsp_renewal_safe_q_gain_20261129"
    for name, expected in protocol["v2_source_sha256"].items():
        if digest(gain_root / name) != expected:
            raise ValueError("immutable V2 source changed: " + name)
    if digest(args.v2_result) != protocol["prior_actual_v2_result_sha256"]:
        raise ValueError("prior actual V2 evidence changed")
    if any(os.environ.get(name) != "1" for name in protocol["single_thread_env"]):
        raise ValueError("fixed single-thread numerical environment required")
    old_protocol = json.loads((base_root / "DRIVER_PROTOCOL.json").read_text())
    if old_protocol["cpu_seconds_per_parent"] != 120:
        raise ValueError("original per-parent CPU cap changed")
    if digest(args.original_protocol) != old_protocol["original_protocol_sha256"]:
        raise ValueError("original input protocol changed")
    for item in old_protocol["loader_source_pins"]:
        if digest(args.pinned / item["path"]) != item["sha256"]:
            raise ValueError("original loader changed")
    sys.path[:0] = [str(base_root), str(gain_root), str(args.pinned), str(exact_root)]
    import run_safe_q as driver
    import safe_q
    import study_io
    import value_graph
    import data_contract
    import exact_dag_certificate
    from gain_selector import GainCore
    from active_adapter import ActiveCore
    original = data_contract.read(args.original_protocol)
    if original["fit_ids"] != old_protocol["fits"] or old_protocol["worlds_per_fit"] != 32:
        raise ValueError("fixed five-parent GEN profile")
    gain_core = GainCore(safe_q, original["mean_improvement_threshold"], 32)
    # Only solve_dual differs; actual V2 target and matrix bytes are checked.
    execution_protocol = dict(old_protocol, method_sha256=digest(protocol_path))
    args.output.mkdir(mode=0o700, parents=True, exist_ok=False)
    driver.save(args.output / "PROTOCOL_COPY.json", protocol)
    parents = {}
    for fit in old_protocol["fits"]:
        core = ActiveCore(gain_core, protocol["executed_v2_cases"][str(fit)])
        modules = study_io, value_graph, data_contract, exact_dag_certificate, core
        directory = args.output / str(fit)
        directory.mkdir(mode=0o700)
        stat = directory.stat()
        owned = stat.st_dev, stat.st_ino
        before = dict(value_graph.WORK)
        state = dict(work={}, cpu_start=time.process_time(), wall_start=time.monotonic())
        try:
            result = driver.one_parent(fit, args.inputs, original, directory,
                                       modules, state, execution_protocol)
        except Exception:
            result = dict(status="FAILED_OWNED_PARENT_ATTEMPT", traceback=traceback.format_exc(),
                          work=state["work"], no_retry=True, production_promotions=0)
        result.update(cpu_seconds=time.process_time() - state["cpu_start"],
            wall_seconds=time.monotonic() - state["wall_start"],
            original_work={key: value_graph.WORK[key] - before[key] for key in before},
            exact_gain_cutoff=32 * Fraction.from_float(original["mean_improvement_threshold"]))
        stat = directory.stat()
        if (stat.st_dev, stat.st_ino) != owned:
            raise RuntimeError("owned parent evidence directory was replaced")
        driver.save(directory / "RESULT.json", result)
        parents[str(fit)] = result
    result = dict(schema="hepta-safe-q147-dual-active-v3", parents=parents,
        frozen_protocol_sha256=digest(protocol_path),
        wall_seconds=time.monotonic() - started, cpu_seconds=time.process_time() - cpu,
        fresh_worlds=0, neural_backprop_steps=0, neural_loss_gradients=0,
        numerical_optimization_used=True, production_promotions=0,
        scope="GEN solver-only ablation of authenticated V2 target/halfspaces; V1/V2 retained; no fresh test.")
    driver.save(args.output / "RESULT.json", result)
    print(json.dumps({fit: row["status"] for fit, row in parents.items()}, sort_keys=True))
    if any(row["status"] == "FAILED_OWNED_PARENT_ATTEMPT" for row in parents.values()):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
