"""Retain real owner input observations and immutable candidates before labels."""

import sys
from dataclasses import asdict

import numpy as np
from artifacts import (
    HERE,
    arrays,
    clock,
    elapsed,
    file_row,
    read,
    sha,
    sources,
    write_json,
)
from data import generate, panel_keys, probe
from hepta_cells.calibrated_component import CalibratedCombiner
from hepta_cells.component_types import digest
from hepta_cells.lifecycle import CellOwner
from hepta_cells.population_session import PopulationSessions
from owner_support import BUDGET, TOTAL, loader, partition, plan
from source_import import create_source


def prepare(output, mode, study=None, original_tree=None):
    start = clock()
    output.mkdir(parents=True, exist_ok=False)
    owner, factory, readout_mac = None, None, 0
    try:
        p, manifest = read(HERE / "protocol.json"), sources()
        if mode not in ("fixture", "fixture-hold", "import"):
            raise ValueError("unknown preparation mode")
        write_json(output / "PROTOCOL.json", p)
        write_json(output / "SOURCE.json", manifest)
        write_json(output / "PREPARE_ATTEMPT.json", {"start": start, "mode": mode})
        pair, source_info, alpha = create_source(output, p, mode, study, original_tree)
        factory = CalibratedCombiner(pair)
        source = factory.model(1.0, "calibration:source:" + mode, cell_id=p["cell_id"])
        rule = digest(["fixed-alpha-readout-import-v1", p, mode, factory.profile])
        evaluation = digest(
            ["independent-new-label-admission-v1", p, mode, source_info["origin"]]
        )
        population, cells = plan(p, source, rule, evaluation, len(panel_keys(p, mode)))
        owner = CellOwner(output / "owner.sqlite", population=population)
        for name, component in cells.items():
            owner.create(
                partition(name), component, budget=BUDGET, total_work_units=TOTAL
            )
        (output / "inputs").mkdir()
        observations = []
        for task, family in panel_keys(p, mode):
            inputs, labels = generate(p, mode, source_info, task, family, reveal=False)
            if labels is not None:
                raise ValueError("new admission labels were opened during preparation")
            path = output / "inputs" / f"task{task}-family{family}.npz"
            arrays(path, episodes=inputs)
            request, payload = f"inputs:{task}:{family}", {"inputs": inputs.tolist()}
            receipt = owner.step(partition(p["cell_id"]), source, request, payload)
            if receipt["status"] != "committed" or receipt["state_applied"] is not True:
                raise ValueError("original source observation did not commit")
            readout_mac += 2 * len(inputs)
            observations.append(
                {
                    "task": task,
                    "family": family,
                    "file": str(path.relative_to(output)),
                    "sha256": sha(path),
                    "partition": asdict(partition(p["cell_id"])),
                    "request": request,
                    "payload_digest": digest(payload),
                    "receipt_digest": digest(receipt),
                }
            )
        write_json(output / "OBSERVATIONS.json", observations)
        dataset = digest(
            {
                "role": "unlabelled-admission-inputs",
                "observations": observations,
                "fixed_alpha_origin": source_info["origin"],
            }
        )
        models = {"source": source}
        for name, value in (("candidate", alpha), ("uniform", 0.0)):
            models[name] = factory.candidate(
                source,
                value,
                artifact_id="calibration:" + name + ":" + mode,
                dataset=dataset,
                update_rule=rule,
                evaluation_profile=evaluation,
            )
        sessions = PopulationSessions(owner, loader(p, models))
        old = sessions.open("before-adoption", {"inputs": probe()})
        write_json(output / "BEFORE_REQUEST.json", old.snapshot)
        owner.close()
        owner = None
        paths = sorted((output / "models").glob("*.npz")) + sorted(
            (output / "inputs").glob("*.npz")
        )
        paths += [output / "OBSERVATIONS.json", output / "BEFORE_REQUEST.json"]
        if sources() != manifest:
            raise ValueError("admission source changed during preparation")
        index = {
            "schema": "hepta.calibrated-owner-index.v1",
            "mode": mode,
            "source": source_info,
            "composition": factory.profile,
            "dataset_digest": dataset,
            "update_rule": rule,
            "evaluation_profile": evaluation,
            "protocol_sha256": sha(output / "PROTOCOL.json"),
            "source_manifest_sha256": sha(output / "SOURCE.json"),
            "population": population.record(),
            "profiles": {
                name: {
                    "alpha": float(model._cell.head.first[0, 1]),
                    "identity": model.identity.digest,
                    "bundle": model.bundle.record(),
                }
                for name, model in models.items()
            },
            "files": [file_row(output, path) for path in paths],
            "new_labels_generated": False,
            "source_forward_costs": factory.costs,
            "completed_readout_dense_mac": readout_mac,
            "runtime": {"python": sys.version, "numpy": np.__version__},
            "timing": elapsed(start),
        }
        write_json(output / "INDEX.json", index)
        return {
            "status": "PREPARED_WITHOUT_NEW_LABELS",
            "index_sha256": sha(output / "INDEX.json"),
        }
    except Exception as error:
        write_json(
            output / "FAILED_prepare.json",
            {
                "error": f"{type(error).__name__}: {error}",
                "timing": elapsed(start),
                "source_forward_costs": {} if factory is None else factory.costs,
                "completed_readout_dense_mac": readout_mac,
            },
        )
        raise
    finally:
        if owner is not None:
            owner.close()
