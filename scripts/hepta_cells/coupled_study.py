"""Fresh, frozen three-arm mechanism experiment with cold post-seal scoring."""

import argparse
import hashlib
import json
import platform
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

from .bundle import Bundle
from .coupled_proposal import propose_coupled, update_rules
from .joint_continual_evidence_v2 import (
    PanelArchive,
    save_model_pair,
    seal_fit,
    verify_fit,
)
from .joint_continual_selection_v2 import StudyOwnerV2, decide
from .joint_continual_support import (
    combinations,
    initial_pair,
    losses,
    margins,
    panel,
    propose,
)
from .population_closure import write_json
from .semantic import LocalHead, SemanticCell
from .semantic_component import SemanticComponent
from .temporal import TemporalKernel
from .temporal_component import TemporalComponent


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def source_manifest():
    scripts = Path(__file__).resolve().parents[1]
    return {
        str(f.relative_to(scripts)): sha(f)
        for package in ("hepta_cells", "hepta_pred1")
        for f in sorted((scripts / package).glob("*.py"))
    }


def fit_case(p, seed, rho, root):
    root.mkdir()
    shared = defaultdict(int)
    archive = PanelArchive(root / "fit-panels", p, "fit")
    warm = panel(p, seed, rho, 0, 0, "warmup", p["warmup_rows"])
    archive.retain("warmup", warm, logical_tick=-1, arm="shared")
    initial, warm_receipt = propose(
        initial_pair(p, seed), warm, p, "coupled:warmup", shared, warmup=True
    )
    old = panel(p, seed, rho, 0, 0, "old", p["gate_rows"])
    train = panel(p, seed, rho, 1, 0, "train", p["train_rows"], clock=2)
    gate_data = panel(p, seed, rho, 1, 0, "gate", p["gate_rows"], clock=2)
    for name, data in (("old", old), ("train", train), ("gate", gate_data)):
        archive.retain(name, data, logical_tick=2, arm="shared")
    anchor = losses(sum(margins(initial, old, p, shared, "anchor")), old["labels"])[
        "nll"
    ]
    models = [save_model_pair(root / "models", "initial", initial)]
    results = {}
    for arm in p["arms"]:
        settings = dict(p, mem_steps=36 if arm == "independent36" else 8)
        started, cpu = time.perf_counter(), time.process_time()
        owner = StudyOwnerV2(
            root / (arm + ".sqlite"),
            initial,
            settings,
            update_rules=update_rules(settings) if arm == "coupled8" else None,
        )
        try:
            source, partitions = owner.observe(initial, train)
            proposal = propose_coupled if arm == "coupled8" else propose
            candidate, receipt = proposal(source, train, settings, arm, owner.meter)
            actual = owner.meter["training_dense_mac"]
            if (
                actual != p["expected_training_dense_mac"][arm]
                or actual > p["candidate_mac_ceiling"]
            ):
                raise ValueError("actual training MAC differs from the frozen protocol")
            new_score = combinations(
                source, candidate, gate_data, p, owner.meter, "gate"
            )
            old_score = combinations(source, candidate, old, p, owner.meter, "gate")
            gate = ((np.array(new_score["nll"]) + old_score["nll"]) / 2).tolist()
            selection = decide(gate, old_score["nll"], anchor, "enumeration", [0, 1], p)
            evaluation = {
                "gate": gate,
                "old": old_score,
                "current_task": new_score,
                "anchor": anchor,
                "selection_policy": "enumeration",
                "order": [0, 1],
                "selection": selection,
                "source_identities": [x.identity.digest for x in source],
                "candidate_identities": [x.identity.digest for x in candidate],
                "source_population_digest": owner.owner.population_snapshot()["digest"],
            }
            selected, adoption = owner.adopt_selected(
                source, candidate, partitions, evaluation
            )
            for name, pair in (("candidate", candidate), ("selected", selected)):
                models.append(save_model_pair(root / "models", arm + "-" + name, pair))
            results[arm] = {
                "training": receipt,
                "evaluation": evaluation,
                "adoption": adoption,
                "costs": dict(owner.meter),
                "wall_seconds": time.perf_counter() - started,
                "cpu_seconds": time.process_time() - cpu,
            }
        finally:
            owner.owner.close()
    archive.finish(["warmup", "old", "train", "gate"])
    record = {
        "seed": seed,
        "rho": rho,
        "models": models,
        "arms": results,
        "shared_costs": dict(shared),
        "warmup_training": warm_receipt,
    }
    write_json(root / "FIT.json", record)
    record["fit_sha256"] = seal_fit(root)
    return record


def fit(protocol, output, workers):
    p = json.loads(protocol.read_text())
    if p["schema"] != "hepta.coupled-fresh-study.v1" or workers not in (1, 2):
        raise ValueError("fixed protocol and one/two workers required")
    output.mkdir(parents=True, exist_ok=False)
    manifest = source_manifest()
    started, cpu = time.perf_counter(), time.process_time()
    write_json(output / "PROTOCOL.json", p)
    write_json(output / "SOURCE.json", manifest)
    cases = [
        (seed, rho) for seed in p["seeds"] for rho in range(len(p["correlations"]))
    ]
    try:

        def run_case(key):
            return fit_case(p, *key, output / f"{key[0]}-{key[1]}")

        with ThreadPoolExecutor(max_workers=workers) as executor:
            records = list(executor.map(run_case, cases))
        if manifest != source_manifest():
            raise ValueError("source changed during fit")
        if list(output.rglob("confirmation*.npz")):
            raise ValueError("confirmation was generated during fit")
        seal = {
            "schema": "hepta.coupled-fresh-seal.v1",
            "status": "FITTED_WITHOUT_CONFIRMATION",
            "protocol_sha256": sha(output / "PROTOCOL.json"),
            "source": manifest,
            "cases": records,
            "confirmation_generated": False,
            "workers": workers,
            "wall_seconds": time.perf_counter() - started,
            "cpu_seconds": time.process_time() - cpu,
            "python": platform.python_version(),
            "numpy": np.__version__,
        }
        write_json(output / "GLOBAL_SEAL.json", seal)
        print(
            json.dumps(
                {
                    "status": seal["status"],
                    "cases": len(records),
                    "seal_sha256": sha(output / "GLOBAL_SEAL.json"),
                    "wall_seconds": seal["wall_seconds"],
                }
            ),
            flush=True,
        )
    except Exception as error:
        write_json(
            output / "FAILED.json",
            {
                "error": f"{type(error).__name__}: {error}",
                "receipt": getattr(error, "receipt", None),
            },
        )
        raise


def restore(root, row, p, seed):
    base, _ = initial_pair(p, seed)
    for kind in ("mem", "pred"):
        if (
            sha(root / (row["name"] + "-" + kind + ".npz"))
            != row[kind + "_checkpoint_sha256"]
        ):
            raise ValueError("sealed model file differs")
    with np.load(root / (row["name"] + "-mem.npz"), allow_pickle=False) as saved:
        head = LocalHead(saved["first"], saved["bias"])
    cell = SemanticCell("mem", base._cell.binding, head, base._cell.objective)
    mem = SemanticComponent(base._pool, cell, Bundle(**row["bundles"][0]))
    _, initial = initial_pair(p, seed)
    kernel, state = TemporalKernel.restore_checkpoint(
        root / (row["name"] + "-pred.npz"),
        expected_sha256=row["pred_checkpoint_sha256"],
        cell_id="pred",
        config=initial.kernel.config,
    )
    pred = TemporalComponent(kernel, Bundle(**row["bundles"][1]), "sealed")
    if (
        state != kernel.initial_state("sealed")
        or [mem.identity.digest, pred.identity.digest] != row["identities"]
        or kernel.optimizer_sha256 != row["optimizer_sha256"]
    ):
        raise ValueError("restored model, optimizer or state differs")
    return mem, pred


def confirm(output, expected_seal):
    seal_path = output / "GLOBAL_SEAL.json"
    if sha(seal_path) != expected_seal:
        raise ValueError("global seal differs from the external caller's pin")
    seal = json.loads(seal_path.read_text())
    p = json.loads((output / "PROTOCOL.json").read_text())
    if (
        seal["source"] != source_manifest()
        or seal["protocol_sha256"] != sha(output / "PROTOCOL.json")
        or seal["status"] != "FITTED_WITHOUT_CONFIRMATION"
        or seal["confirmation_generated"] is not False
        or (output / "FAILED.json").exists()
    ):
        raise ValueError("fit source, protocol or completion differs")
    wanted = {
        (seed, rho) for seed in p["seeds"] for rho in range(len(p["correlations"]))
    }
    if (
        len(seal["cases"]) != len(wanted)
        or {(r["seed"], r["rho"]) for r in seal["cases"]} != wanted
    ):
        raise ValueError("the complete case set must be frozen")
    restored = []
    # Every fit/model/optimizer is checked before generating any new label.
    names = {"initial"} | {
        a + "-" + k for a in p["arms"] for k in ("candidate", "selected")
    }
    for row in seal["cases"]:
        root = output / f"{row['seed']}-{row['rho']}"
        verify_fit({"root": root, "fit_evidence_sha256": row["fit_sha256"]})
        if (
            len(row["models"]) != len(names)
            or {r["name"] for r in row["models"]} != names
        ):
            raise ValueError("missing or extra model")
        restored.append(
            (
                row,
                {
                    r["name"]: restore(root / "models", r, p, row["seed"])
                    for r in row["models"]
                },
            )
        )
    confirmation_root = output / "confirmation"
    confirmation_root.mkdir()
    started, cpu = time.perf_counter(), time.process_time()
    reports = []
    for row, models in restored:
        root = confirmation_root / f"{row['seed']}-{row['rho']}"
        root.mkdir()
        panels = {
            (t, f): panel(
                p,
                row["seed"],
                row["rho"],
                t,
                0,
                "confirmation",
                p["confirmation_rows"],
                family=f,
                sealed=True,
            )
            for t in (0, 1)
            for f in (0, 1)
        }
        for (task, family), data in panels.items():
            with (root / f"confirmation-{task}-{family}.npz").open("xb") as stream:
                np.savez_compressed(
                    stream, **{k: data[k] for k in ("features", "episodes", "labels")}
                )
        values, meter = {}, defaultdict(int)
        for arm in ["frozen", *p["arms"]]:
            pair = models["initial" if arm == "frozen" else arm + "-selected"]
            scores = [
                dict(
                    task=t,
                    family=f,
                    **losses(
                        sum(margins(pair, data, p, meter, "confirmation")),
                        data["labels"],
                    ),
                )
                for (t, f), data in panels.items()
            ]
            values[arm] = {
                "nll": float(np.mean([s["nll"] for s in scores])),
                "error": float(np.mean([s["error"] for s in scores])),
                "panels": scores,
            }
        report = {
            "seed": row["seed"],
            "rho": row["rho"],
            "arms": values,
            "costs": dict(meter),
        }
        write_json(root / "RESULT.json", report)
        reports.append(report)
    arms = ["frozen", *p["arms"]]
    by_seed = [
        {
            "seed": s,
            "nll": {
                a: float(
                    np.mean([r["arms"][a]["nll"] for r in reports if r["seed"] == s])
                )
                for a in arms
            },
        }
        for s in p["seeds"]
    ]
    for row in by_seed:
        row["primary_delta"] = row["nll"]["coupled8"] - row["nll"]["independent36"]
        row["secondary_delta"] = row["nll"]["coupled8"] - row["nll"]["independent8"]
    result = {
        "schema": "hepta.coupled-fresh-result.v1",
        "seal_sha256": expected_seal,
        "cases": len(reports),
        "sampling_units": len(by_seed),
        "by_seed": by_seed,
        "mean_nll": {a: float(np.mean([r["nll"][a] for r in by_seed])) for a in arms},
        "primary_delta": float(np.mean([r["primary_delta"] for r in by_seed])),
        "secondary_delta": float(np.mean([r["secondary_delta"] for r in by_seed])),
        "primary_improved_seeds": sum(r["primary_delta"] < 0 for r in by_seed),
        "primary_worse_seeds": sum(r["primary_delta"] > 0 for r in by_seed),
        "fit_wall_seconds": seal["wall_seconds"],
        "fit_process_cpu_seconds": seal["cpu_seconds"],
        "confirmation_wall_seconds": time.perf_counter() - started,
        "confirmation_process_cpu_seconds": time.process_time() - cpu,
        "inference": p["inference"],
        "scope": p["scope"],
    }
    write_json(output / "RESULT.json", result)
    print(json.dumps(result), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("fit", "confirm"))
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--protocol", type=Path)
    parser.add_argument("--seal-sha256")
    parser.add_argument("--workers", type=int, default=2)
    args = parser.parse_args()
    if args.stage == "fit":
        if args.protocol is None:
            parser.error("fit requires --protocol")
        fit(args.protocol, args.output, args.workers)
    else:
        if not args.seal_sha256:
            parser.error("confirm requires an externally retained --seal-sha256")
        confirm(args.output, args.seal_sha256)


if __name__ == "__main__":
    main()
