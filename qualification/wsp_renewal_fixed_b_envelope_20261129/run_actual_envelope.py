"""Authenticate cached GEN scores/actions and compute exact fixed-B Bellman envelopes."""
import argparse
import copy
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import sys
import time
import traceback

ROOT = Path(__file__).resolve().parent


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def bound(path, expected, cap=32 << 20):
    with Path(path).open("rb") as handle:
        raw = handle.read(cap + 1)
    if len(raw) > cap or digest(raw) != expected:
        raise ValueError("bounded original artifact identity differs")
    return raw


def write(path, value):
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode() + b"\n"
    with Path(path).open("xb") as handle:
        handle.write(raw)
        handle.flush()
        os.fsync(handle.fileno())
    fd = os.open(Path(path).parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    return dict(bytes=len(raw), sha256=digest(raw))


def check_score_seal(original_fit, bank_parent, seal):
    if bank_parent["status"] != "BANK83_GENERATION_DIAGNOSTIC_COMPLETE":
        raise ValueError("original bank diagnostic incomplete")
    if (seal["parent_model_sha256"] != original_fit["model"]["sha256"]
            or seal["hidden_cache_sha256"] != original_fit["hidden"]["sha256"]
            or seal["parameters_changed"] is not False):
        raise ValueError("score seal parent/hidden/edit identity differs")
    if (seal["scores_archive_sha256"] != bank_parent["scores_archive_sha256"]
            or seal["worlds"] != bank_parent["source_reconstruction"]):
        raise ValueError("score seal not bound to complete original bank RESULT")
    worlds = seal["worlds"]
    if len(worlds) != 32 or len({x["world_index"] for x in worlds}) != 32:
        raise ValueError("complete unique original GEN worlds required")
    expected = {x["world_index"]: x["graph"]["sha256"] for x in original_fit["graphs"]}
    if {x["world_index"]: x["graph_sha256"] for x in worlds} != expected:
        raise ValueError("score seal graph set differs")
    return {x["world_index"]: x for x in worlds}


def number(pair):
    return Fraction(int(pair["numerator"]), int(pair["denominator"]))


def metrics(records):
    def summary(values):
        ordered = sorted(values)
        n = len(values)
        mean = sum(values, Fraction(0)) / n
        def quantile(numerator, denominator):
            coordinate = Fraction(n - 1) * Fraction(numerator, denominator)
            low = coordinate.numerator // coordinate.denominator
            weight = coordinate - low
            return ordered[low] * (1 - weight) + ordered[min(low + 1, n - 1)] * weight
        return dict(mean_exact=dict(numerator=str(mean.numerator), denominator=str(mean.denominator)),
            mean=float(mean), minimum=float(ordered[0]), maximum=float(ordered[-1]),
            median=float(quantile(1, 2)), p90=float(quantile(9, 10)),
            positive_worlds=sum(x > 0 for x in values), zero_worlds=sum(x == 0 for x in values),
            negative_worlds=sum(x < 0 for x in values))
    quantities = {key: [] for key in (
        "all_minus_fixed_b", "fixed_b_minus_v3", "all_minus_v3", "v3_minus_parent",
        "fixed_b_minus_parent", "all_minus_parent")}
    for row in records:
        report = row["exact"]
        values = {k: number(v["initial_value"]) for k, v in report["policies"].items()}
        quantities["all_minus_fixed_b"].append(values["all_action_envelope"] - values["fixed_b_envelope"])
        quantities["fixed_b_minus_v3"].append(values["fixed_b_envelope"] - values["candidate"])
        quantities["all_minus_v3"].append(values["all_action_envelope"] - values["candidate"])
        quantities["v3_minus_parent"].append(values["candidate"] - values["parent"])
        quantities["fixed_b_minus_parent"].append(values["fixed_b_envelope"] - values["parent"])
        quantities["all_minus_parent"].append(values["all_action_envelope"] - values["parent"])
    return {key: summary(values) for key, values in quantities.items()}


def main(args):
    start, wall = time.process_time(), time.monotonic()
    protocol_raw = (ROOT / "DRIVER_PROTOCOL.json").read_bytes()
    protocol = json.loads(protocol_raw)
    for name, expected in protocol["source_sha256"].items():
        bound(ROOT / name, expected)
    core_protocol = json.loads(bound(ROOT / "CORE_PROTOCOL.json", protocol["core_protocol_sha256"]))
    for name, expected in core_protocol["source_sha256"].items():
        bound(ROOT / name, expected)
    exact_root = ROOT.parent / "wsp_renewal_exact_certificate_20261129"
    bound(exact_root / "exact_dag_certificate.py", core_protocol["exact_checker"]["sha256"])
    for pin in protocol["loader_source_pins"]:
        bound(args.pinned / pin["path"], pin["sha256"])
    original = json.loads(bound(args.original_protocol, protocol["original_protocol_sha256"]))
    bank = json.loads(bound(args.bank_output / "RESULT.json", protocol["bank_result_sha256"]))
    v3 = json.loads(bound(args.v3_output / "RESULT.json", protocol["v3_result_sha256"]))
    if (original["fit_ids"] != protocol["fits"] or bank["protocol_sha256"] != protocol["bank_protocol_sha256"]
            or bank["implementation_sha256"] != protocol["bank_implementation_sha256"]
            or v3["frozen_protocol_sha256"] != protocol["v3_protocol_sha256"]):
        raise ValueError("original completed study identity differs")
    if any(os.environ.get(key) != "1" for key in protocol["single_thread_env"]):
        raise ValueError("one numerical thread required")
    sys.path[:0] = [str(args.pinned), str(exact_root)]
    import numpy as np
    import study_io as io
    import data_contract as dc
    import value_graph as vg
    from envelope import envelope
    if np.__version__ != "2.3.5" or len(os.sched_getaffinity(0)) != 1:
        raise ValueError("fixed cached-array profile")
    before = dict(vg.WORK)
    args.output.mkdir(mode=0o700, parents=True, exist_ok=False)
    identity = args.output.stat().st_dev, args.output.stat().st_ino
    write(args.output / "PROTOCOL_COPY.json", protocol)
    all_records, parents, work = [], {}, dict(model_reads=0, exact_radius_checks=0,
        protected_model_comparisons=0, score_seal_checks=0, cached_score_worlds=0,
        old_action_argmax_replays=0, bound_action_archives_read=0, complete_worlds=0)
    def budget():
        if time.process_time() - start > protocol["total_cooperative_cpu_seconds"]:
            raise TimeoutError("fixed complete old-GEN envelope budget")
    for fit in protocol["fits"]:
        directory = args.output / str(fit)
        directory.mkdir(mode=0o700)
        owned = directory.stat().st_dev, directory.stat().st_ino
        records, world_work = [], []
        fit_start = time.process_time()
        try:
            budget()
            spec, old_row = original["fits"][str(fit)], v3["parents"][str(fit)]
            bank_row = bank["parents"][str(fit)]
            bank_dir, v3_dir = args.bank_output / str(fit), args.v3_output / str(fit)
            seal_raw = (bank_dir / "SCORE_SEAL.json").read_bytes()
            seal = json.loads(seal_raw)
            if (seal["protocol_sha256"] != protocol["bank_protocol_sha256"]
                    or seal["implementation_sha256"] != protocol["bank_implementation_sha256"]):
                raise ValueError("original bank source seal differs")
            manifest = check_score_seal(spec, bank_row, seal)
            work["score_seal_checks"] += 1
            score_path = bank_dir / "SEALED_SCORES.npz"
            bound(score_path, protocol["score_archives_sha256"][str(fit)])
            if protocol["score_archives_sha256"][str(fit)] != seal["scores_archive_sha256"]:
                raise ValueError("sealed score archive binding differs")
            action_path = v3_dir / "safe_qp_BOUND_ACTIONS.npz"
            action_sha = old_row["methods"]["safe_qp"]["bound_actions_sha256"]
            if action_sha != protocol["v3_action_archives_sha256"][str(fit)]:
                raise ValueError("fixed V3 action archive differs")
            bound(action_path, action_sha)
            work["bound_action_archives_read"] += 1
            base = dc.read(io.checked(args.inputs, spec["model"])["path"])
            candidate_path = v3_dir / "safe_qp.model.json.gz"
            bound(candidate_path, old_row["methods"]["safe_qp"]["model_sha256"])
            candidate = dc.read(candidate_path)
            work["model_reads"] += 2
            parent_head, candidate_head = dc.head(base), dc.head(candidate)
            if (parent_head.shape != (4, 49) or candidate_head.shape != (4, 49)
                    or parent_head[3].tobytes() != candidate_head[3].tobytes()):
                raise ValueError("fixed actual B49 row required")
            protected = copy.deepcopy(candidate)
            protected["network"]["w2"] = base["network"]["w2"]
            protected["network"]["b2"] = base["network"]["b2"]
            if protected != base:
                raise ValueError("original non-readout model differs")
            work["protected_model_comparisons"] += 1
            radius = dc.exact_radius(parent_head, candidate_head)
            work["exact_radius_checks"] += 1
            if not radius["within_shared_ball"]:
                raise ValueError("fixed candidate is outside original shared ball")
            optimal_arrays = {}
            with np.load(score_path, allow_pickle=False) as scores_archive, np.load(action_path, allow_pickle=False) as actions_archive:
                keys = {str(x["world_index"]) + "/" + kind for x in spec["graphs"] for kind in ("old", "candidate")}
                if set(actions_archive.files) != keys:
                    raise ValueError("complete V3 action key set")
                for item in spec["graphs"]:
                    budget()
                    index = item["world_index"]
                    graph_pin = io.checked(args.inputs, item["graph"])
                    graph = dc.read(graph_pin["path"])
                    if graph["state_order_sha256"] != item["state_order_sha256"]:
                        raise ValueError("complete original state order")
                    scores = scores_archive[str(index) + "/original_belief"]
                    score_sha = digest(np.ascontiguousarray(scores, dtype="<f8").tobytes())
                    if score_sha != manifest[index]["scores_sha256"]["original_belief"]:
                        raise ValueError("actual parent scores differ from original seal")
                    masks = np.asarray(graph["masks"], dtype=bool)
                    if scores.shape != masks.shape or not np.isfinite(scores).all():
                        raise ValueError("complete finite actual parent scores")
                    old = actions_archive[str(index) + "/old"]
                    new = actions_archive[str(index) + "/candidate"]
                    if old.dtype != np.dtype("int8") or new.dtype != np.dtype("int8"):
                        raise ValueError("original bound action dtype")
                    if not np.array_equal(np.where(masks, scores, -np.inf).argmax(1), old):
                        raise ValueError("parent cached-score argmax is not the original V3 action")
                    work["old_action_argmax_replays"] += 1
                    work["cached_score_worlds"] += 1
                    ledger = {}
                    world_work.append(ledger)
                    report, arrays = envelope(graph, scores[:, [0, 4, 5]].tolist(), old.tolist(), new.tolist(), ledger)
                    record = dict(world_index=index, graph_sha256=graph_pin["sha256"],
                        state_order_sha256=graph["state_order_sha256"], original_score_sha256=score_sha,
                        exact=report)
                    write(directory / ("world_" + str(index) + ".json"), record)
                    records.append(record)
                    work["complete_worlds"] += 1
                    for key, values in arrays.items():
                        optimal_arrays[str(index) + "/" + key] = np.asarray(values, dtype=np.int8)
            budget()
            action_pin = dc.save_arrays(directory / "ENVELOPE_ACTIONS.npz", **optimal_arrays)
            with (directory / "ENVELOPE_ACTIONS.npz").open("rb") as handle:
                os.fsync(handle.fileno())
            row = dict(status="ALL32_EXACT_ENVELOPES_COMPLETE", records=records, metrics=metrics(records),
                bank_score_seal_sha256=digest(seal_raw), score_archive_sha256=seal["scores_archive_sha256"],
                original_model_sha256=spec["model"]["sha256"],
                v3_model_sha256=old_row["methods"]["safe_qp"]["model_sha256"],
                v3_action_archive_sha256=action_sha, protected_B49_and_other_model_fields_verified=True,
                radius=radius, envelope_actions_sha256=action_pin["sha256"],
                original_v3_f64_GEN_mean=old_row["methods"]["safe_qp"]["mean_f64_utility_delta"])
            all_records.extend(records)
        except Exception:
            row = dict(status="FAILED_OWNED_PARENT_ATTEMPT", error=traceback.format_exc(),
                completed_worlds=len(records), no_retry=True)
        row.update(cpu_seconds=time.process_time() - fit_start, world_work=world_work)
        if (directory.stat().st_dev, directory.stat().st_ino) != owned:
            raise RuntimeError("owned parent output changed")
        write(directory / "RESULT.json", row)
        parents[str(fit)] = row
    complete = all(x["status"] == "ALL32_EXACT_ENVELOPES_COMPLETE" for x in parents.values())
    result = dict(schema="hepta-actual-old-gen-fixed-b-envelopes-v1",
        status="ALL160_EXACT_ENVELOPES_COMPLETE" if complete else "INCOMPLETE_NO_WHOLE_STUDY_AGGREGATE",
        protocol_sha256=digest(protocol_raw), parents=parents, work=work,
        original_work={key: vg.WORK[key] - before[key] for key in before},
        metrics=metrics(all_records) if complete else None, cpu_seconds=time.process_time() - start,
        wall_seconds=time.monotonic() - wall, new_heads=0, model_forwards=0, gradients=0,
        new_entropy=0, fresh_worlds=0, production_promotions=0,
        scope="Existing 160 own-law GEN graphs. Exact statewise-Q fixed-terminal upper envelope; not shared-Q147 attainability or a repaired/fresh-confirmed policy.")
    if any(result["original_work"].values()):
        raise ArithmeticError("unexpected model/graph/ordered-DP call in cached-only envelope")
    if (args.output.stat().st_dev, args.output.stat().st_ino) != identity:
        raise RuntimeError("owned output changed")
    pin = write(args.output / "RESULT.json", result)
    print(json.dumps(dict(status=result["status"], result=pin, work=work), sort_keys=True), flush=True)
    if not complete:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("inputs", "pinned", "original-protocol", "bank-output", "v3-output", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    main(parser.parse_args())
