"""Recover both retained requests from checkpoint bytes in a new process."""

import json

import numpy as np
from artifacts import clock, elapsed, load, pinned, read, sha, sources, write_json
from hepta_cells.component_types import digest
from hepta_cells.lifecycle import CellOwner
from hepta_cells.population_session import PopulationSessions
from owner_support import loader, partition, state_image


def retained_state(owner, session, cell_id):
    row = owner.db.execute(
        "SELECT state FROM cells WHERE partition=?",
        (session.partition(cell_id).digest,),
    ).fetchone()
    return json.loads(row[0])


def cold(output, index_pin, admission_pin):
    start = clock()
    write_json(
        output / "COLD_ATTEMPT.json",
        {
            "start": start,
            "external_index_pin": index_pin,
            "external_admission_pin": admission_pin,
        },
    )
    owner, factory, readout_mac = None, None, 0
    try:
        p, index, factory, models = load(output, index_pin)
        admission = pinned(output / "ADMISSION.json", admission_pin)
        evaluation = pinned(output / "EVALUATION.json", admission["evaluation_sha256"])
        if (
            admission["index_sha256"] != index_pin
            or evaluation["index_sha256"] != index_pin
            or admission["accepted"]
            is not evaluation["decisions"]["candidate"]["accepted"]
        ):
            raise ValueError(
                "cold admission no longer binds the independent evaluation"
            )
        owner = CellOwner(output / "owner.sqlite")
        if owner.population_plan.record() != index["population"]:
            raise ValueError("cold owner has a different population")
        sessions = PopulationSessions(owner, loader(p, models))
        requests = {
            "old": sessions.resume("before-adoption"),
            "new": sessions.resume("after-admission"),
        }
        cell_id = p["cell_id"]
        before = {
            name: retained_state(owner, request, cell_id)
            for name, request in requests.items()
        }
        if (
            before["old"]["steps"] != 1
            or before["old"]["observations"] != 2
            or before["new"]["steps"] != 0
            or before["new"]["observations"] != 0
        ):
            raise ValueError("nonzero old request state or fresh new request was lost")
        expected = {
            "old": models["source"],
            "new": models["candidate"] if admission["accepted"] else models["source"],
        }
        receipts = {}
        for name, request in requests.items():
            if request.snapshot != admission[name + "_request"]:
                raise ValueError("cold request changed its pinned version vector")
            receipt = request.step(cell_id, "cold", request.payload)
            if (
                receipt["status"] != "committed"
                or receipt["state_applied"] is not True
                or receipt["identity_digest"] != expected[name].identity.digest
            ):
                raise ValueError("cold invocation did not execute the pinned profile")
            receipts[name] = receipt
            readout_mac += 2 * len(request.payload["inputs"])
        old_logits, new_logits = (
            np.asarray(receipts[name]["output"]["logits"]) for name in ("old", "new")
        )
        factor = (
            index["profiles"]["candidate"]["alpha"] if admission["accepted"] else 1.0
        )
        if not np.allclose(
            old_logits,
            admission["warm_receipt"]["output"]["logits"],
            rtol=1e-12,
            atol=1e-12,
        ) or not np.allclose(new_logits, factor * old_logits, rtol=1e-12, atol=1e-12):
            raise ValueError(
                "cold source/model reconstruction changed the actual inference"
            )
        after = {
            name: retained_state(owner, request, cell_id)
            for name, request in requests.items()
        }
        if (
            after["old"]["steps"] != 2
            or after["old"]["observations"] != 4
            or after["new"]["steps"] != 1
            or after["new"]["observations"] != 2
        ):
            raise ValueError(
                "cold continuation did not advance each request state exactly once"
            )
        retries = {}
        for name, request in requests.items():
            image, costs = state_image(owner), factory.costs
            receipt = request.step(cell_id, "cold", request.payload)
            current = state_image(owner)
            retries[name] = {
                "receipt": receipt,
                "source_costs_before": costs,
                "source_costs_after": factory.costs,
                "before_state_digest": digest(image),
                "after_state_digest": digest(current),
            }
            if receipt != receipts[name] or current != image or factory.costs != costs:
                raise ValueError(
                    "completed cold request replay changed its receipt, executed, or changed state"
                )
        consumed = sorted(
            tuple(row)
            for row in owner.db.execute(
                "SELECT partition,request FROM population_consumed"
            )
        )
        if [list(row) for row in consumed] != admission["consumed_observation_keys"]:
            raise ValueError(
                "cold continuation changed the admitted observation consumption"
            )
        unused = set(
            owner._population.observations(cell_id, models["source"].identity, 0)
        )
        expected_unused = {
            tuple(row)
            for row in admission["unused_source_observations_after_transition"]
        } | {
            (requests["old"].partition(cell_id).digest, "warm"),
            (requests["old"].partition(cell_id).digest, "cold"),
        }
        if not admission["accepted"]:
            expected_unused.add((requests["new"].partition(cell_id).digest, "cold"))
        status = owner.status(partition(cell_id))
        current = owner.db.execute(
            "SELECT identity,epoch FROM population_current WHERE cell_id=?", (cell_id,)
        ).fetchone()
        version = {
            "identity": digest(json.loads(current["identity"])),
            "logical_epoch": current["epoch"],
            "training_generation": status["epoch"],
        }
        if (
            unused != expected_unused
            or digest(status["identity"]) != expected["new"].identity.digest
            or version != admission["version_after"]
        ):
            raise ValueError(
                "cold continuation changed the active version or unused observation set"
            )
        original = {
            tuple(row) for row in admission["unused_source_observations_before"]
        }
        if unused & original != (set() if admission["accepted"] else original):
            raise ValueError("cold continuation lost original unconsumed observations")
        if sources() != read(output / "SOURCE.json"):
            raise ValueError("cold inference implementation changed")
        record = {
            "schema": "hepta.calibrated-owner-cold-result.v1",
            "status": "PASS",
            "index_sha256": index_pin,
            "admission_sha256": admission_pin,
            "admission_status": admission["status"],
            "active_version": version,
            "unused_source_observation_keys": [list(row) for row in sorted(unused)],
            "original_observations_still_unused": [
                list(row) for row in sorted(unused & original)
            ],
            "before_states": before,
            "after_states": after,
            "receipts": receipts,
            "replays": retries,
            "replay_performed_new_forward": False,
            "source_forward_costs": factory.costs,
            "completed_readout_dense_mac": readout_mac,
            "inference_scope": "Python research owner, real MEM+GRU, full-episode batch",
            "timing": elapsed(start),
        }
        write_json(output / "COLD_REQUESTS.json", record)
        return {"status": "PASS", "cold_sha256": sha(output / "COLD_REQUESTS.json")}
    except Exception as error:
        write_json(
            output / "FAILED_cold.json",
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
