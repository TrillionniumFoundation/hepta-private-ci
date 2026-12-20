"""Apply only the externally pinned, independent admission to the real owner."""

import json
from dataclasses import asdict

from artifacts import (
    clock,
    elapsed,
    load,
    pinned,
    read,
    sha,
    sources,
    verify_files,
    write_json,
)
from hepta_cells.component_types import (
    CellError,
    Partition,
    Qualification,
    RequestConflict,
    digest,
)
from hepta_cells.lifecycle import CellOwner
from hepta_cells.population_session import PopulationSessions
from owner_support import loader, partition, state_image


def reject(output, owner, factory, reason, operation, expected_error=CellError):
    before, costs = state_image(owner), factory.costs
    try:
        operation()
    except expected_error as error:
        after = state_image(owner)
        record = {
            "case": reason,
            "error": f"{type(error).__name__}: {error}",
            "before_state_digest": digest(before),
            "after_state_digest": digest(after),
            "source_costs_before": costs,
            "source_costs_after": factory.costs,
        }
        write_json(output / "rejections" / (reason + ".json"), record)
        if after != before or factory.costs != costs:
            raise ValueError(
                "rejection changed owner state or executed a source model"
            ) from error
        return record
    raise ValueError("required rejection unexpectedly succeeded: " + reason)


def admit(output, index_pin, evaluation_pin):
    start = clock()
    write_json(
        output / "ADMIT_ATTEMPT.json",
        {
            "start": start,
            "external_index_pin": index_pin,
            "external_evaluation_pin": evaluation_pin,
        },
    )
    owner, factory, readout_mac = None, None, 0
    try:
        p, index, factory, models = load(output, index_pin)
        result = pinned(output / "EVALUATION.json", evaluation_pin)
        if (
            result["index_sha256"] != index_pin
            or result["evaluation_profile"] != index["evaluation_profile"]
            or result["dataset_digest"] != index["dataset_digest"]
            or result["source_identity"] != models["source"].identity.digest
            or result["candidate_identities"]
            != {k: models[k].identity.digest for k in ("candidate", "uniform")}
            or result["raw_old_guard_inherited"] is not False
            or result["no_alpha_fit_or_fallback"] is not True
        ):
            raise ValueError(
                "independent evaluation does not bind this candidate and data"
            )
        verify_files(output, result["files"])
        decisions = result["decisions"]
        if set(decisions) != {"candidate", "uniform"} or any(
            type(d["accepted"]) is not bool for d in decisions.values()
        ):
            raise ValueError("canonical independent admission decisions required")
        if decisions["uniform"]["accepted"] is not False:
            raise ValueError("uniform cannot pass the predeclared strict uniform gate")
        owner = CellOwner(output / "owner.sqlite")
        if owner.population_plan.record() != index["population"]:
            raise ValueError("retained owner population differs")
        sessions = PopulationSessions(owner, loader(p, models))
        old = sessions.resume("before-adoption")
        old_snapshot = read(output / "BEFORE_REQUEST.json")
        if old.snapshot != old_snapshot:
            raise ValueError("old request no longer retains its original combination")
        part, source = partition(p["cell_id"]), models["source"]
        status = owner.status(part)
        current = owner.db.execute(
            "SELECT identity,epoch FROM population_current WHERE cell_id=?",
            (p["cell_id"],),
        ).fetchone()
        version_before = {
            "identity": digest(json.loads(current["identity"])),
            "logical_epoch": current["epoch"],
            "training_generation": status["epoch"],
        }
        if digest(status["identity"]) != source.identity.digest or version_before != {
            "identity": source.identity.digest,
            "logical_epoch": 0,
            "training_generation": 0,
        }:
            raise ValueError("owner source already changed before admission")
        observations = read(output / "OBSERVATIONS.json")
        expected_observations = {
            (Partition(**row["partition"]).digest, row["request"])
            for row in observations
        }
        unused = set(owner._population.observations(p["cell_id"], source.identity, 0))
        if (
            unused != expected_observations
            or owner.db.execute("SELECT COUNT(*) FROM population_consumed").fetchone()[
                0
            ]
            != 0
        ):
            raise ValueError("the prepared unused observation set changed")
        qualifications = {
            name: Qualification(
                source.identity.digest, models[name].identity.digest, evaluation_pin
            )
            for name in decisions
        }
        (output / "rejections").mkdir()
        rejected = [
            reject(
                output,
                owner,
                factory,
                "missing-independent-host-admission",
                lambda: owner.adopt(
                    part, models["candidate"], qualifications["candidate"]
                ),
            )
        ]
        admitted = {
            qualifications[name]: decisions[name]["accepted"] for name in qualifications
        }
        owner.qualify = lambda checked: admitted.get(checked, False)
        unrelated = Qualification(
            source.identity.digest,
            models["candidate"].identity.digest,
            digest(["unrelated-evaluation", evaluation_pin]),
        )
        rejected.append(
            reject(
                output,
                owner,
                factory,
                "unrelated-evaluation-digest",
                lambda: owner.adopt(part, models["candidate"], unrelated),
            )
        )
        rejected.append(
            reject(
                output,
                owner,
                factory,
                "uniform-fails-independent-gate",
                lambda: owner.adopt(part, models["uniform"], qualifications["uniform"]),
            )
        )
        accepted = decisions["candidate"]["accepted"]
        if index["mode"] == "fixture-hold" and accepted:
            raise ValueError(
                "alpha-zero fixture unexpectedly passed the unchanged admission gate"
            )
        transition = None
        if accepted:
            transition = owner.adopt(
                part, models["candidate"], qualifications["candidate"]
            )
        else:
            rejected.append(
                reject(
                    output,
                    owner,
                    factory,
                    "fixed-candidate-held",
                    lambda: owner.adopt(
                        part, models["candidate"], qualifications["candidate"]
                    ),
                )
            )
        consumed = {
            tuple(row)
            for row in owner.db.execute(
                "SELECT partition,request FROM population_consumed"
            )
        }
        if (
            consumed != (expected_observations if accepted else set())
            or old.snapshot != old_snapshot
        ):
            raise ValueError(
                "adoption changed the pinned old request or consumed a different observation set"
            )
        active = models["candidate"] if accepted else source
        unused_after = set(
            owner._population.observations(p["cell_id"], source.identity, 0)
        )
        status = owner.status(part)
        current = owner.db.execute(
            "SELECT identity,epoch FROM population_current WHERE cell_id=?",
            (p["cell_id"],),
        ).fetchone()
        version_after = {
            "identity": digest(json.loads(current["identity"])),
            "logical_epoch": current["epoch"],
            "training_generation": status["epoch"],
        }
        if (
            unused_after != (set() if accepted else expected_observations)
            or digest(status["identity"]) != active.identity.digest
            or version_after
            != {
                "identity": active.identity.digest,
                "logical_epoch": int(accepted),
                "training_generation": int(accepted),
            }
        ):
            raise ValueError(
                "admission changed the wrong version or unused observation set"
            )
        new = sessions.open("after-admission", old.payload)
        if new.snapshot["bindings"][p["cell_id"]][
            "identity_digest"
        ] != active.identity.digest or new.snapshot["bindings"][p["cell_id"]][
            "logical_epoch"
        ] != int(accepted):
            raise ValueError("new request did not pin the admitted combination")
        warm = old.step(p["cell_id"], "warm", old.payload)
        if (
            warm["identity_digest"] != source.identity.digest
            or warm["state_applied"] is not True
        ):
            raise ValueError("old request failed to execute its original source")
        readout_mac += 2 * len(old.payload["inputs"])
        before, costs = state_image(owner), factory.costs
        warm_retry = old.step(p["cell_id"], "warm", old.payload)
        after = state_image(owner)
        replay = {
            "receipt": warm_retry,
            "source_costs_before": costs,
            "source_costs_after": factory.costs,
            "before_state_digest": digest(before),
            "after_state_digest": digest(after),
        }
        if warm_retry != warm or after != before or factory.costs != costs:
            raise ValueError("completed request replay executed or changed state")
        changed_payload = {"inputs": old.payload["inputs"][:1]}
        rejected.append(
            reject(
                output,
                owner,
                factory,
                "same-step-different-input",
                lambda: old.step(p["cell_id"], "warm", changed_payload),
                RequestConflict,
            )
        )
        exact_loader = loader(p, models)
        wrong = PopulationSessions(
            owner,
            lambda part, binding: (
                models["candidate"]
                if part.cell_id == p["cell_id"]
                else exact_loader(part, binding)
            ),
        )
        rejected.append(
            reject(
                output,
                owner,
                factory,
                "loader-substitutes-candidate-for-old",
                lambda: wrong.resume("before-adoption").step(
                    p["cell_id"], "wrong-loader", old.payload
                ),
            )
        )
        if old.snapshot != old_snapshot or sources() != read(output / "SOURCE.json"):
            raise ValueError("old binding or implementation changed during admission")
        record = {
            "schema": "hepta.calibrated-owner-admission-result.v1",
            "index_sha256": index_pin,
            "evaluation_sha256": evaluation_pin,
            "status": "ADOPTED" if accepted else "HOLD",
            "accepted": accepted,
            "qualification": asdict(qualifications["candidate"]),
            "transition_checkpoint": transition,
            "version_before": version_before,
            "version_after": version_after,
            "consumed_observations": len(consumed),
            "consumed_observation_keys": [list(row) for row in sorted(consumed)],
            "unused_source_observations_before": [list(row) for row in sorted(unused)],
            "unused_source_observations_after_transition": [
                list(row) for row in sorted(unused_after)
            ],
            "old_request": old.snapshot,
            "new_request": new.snapshot,
            "warm_receipt": warm,
            "warm_replay": replay,
            "rejections": rejected,
            "source_forward_costs": factory.costs,
            "completed_readout_dense_mac": readout_mac,
            "raw_old_guard_inherited": False,
            "timing": elapsed(start),
        }
        write_json(output / "ADMISSION.json", record)
        return {
            "status": record["status"],
            "admission_sha256": sha(output / "ADMISSION.json"),
        }
    except Exception as error:
        write_json(
            output / "FAILED_admit.json",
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
