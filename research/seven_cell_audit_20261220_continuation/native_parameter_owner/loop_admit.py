"""Use independent native-rollout evidence in the original owner admission."""

import shutil
import struct

from hepta_cells.component_types import CellError, Qualification, digest
from hepta_cells.lifecycle import CellOwner
from hepta_cells.native_parameter_observations import (
    NativeObservationManifest,
    NativeParameterCandidate,
)
from hepta_cells.population_session import PopulationSessions
from hepta_cells.stem_contract import TimeContract
from loop_artifacts import (
    clock,
    elapsed,
    file_row,
    load_index,
    pinned,
    read,
    verify_files,
    write,
)
from loop_data import decision, events, require, score
from loop_evaluate import parameters
from loop_owner import (
    Loader,
    check_manifest,
    partition,
    receipt_record,
    retained_training,
    runtime,
    version,
)
from loop_prepare import logical_sha
from loop_process import read_process_identity


def checked_evaluation(root, protocol, index, evaluation, case, models):
    result = evaluation["cases"][case]
    truth, predictions = [], {name: [] for name in models}
    for episode in range(8):
        trajectory = read(root / case / "evaluation" / f"TARGETS_{episode:02d}.json")
        truth.extend(row["Z"] for row in trajectory["rows"])
        for name, model in models.items():
            output = read(
                root / case / "evaluation" / f"{name.upper()}_{episode:02d}.json"
            )
            require(
                output["model_identity"] == model.component_identity.digest
                and output["actual_native_calls"] == 16,
                "evaluation model or native call identity",
            )
            predictions[name].extend(output["predictions_q24"])
    scores = {
        name: score(prediction, truth) for name, prediction in predictions.items()
    }
    scores["zero"] = score([[0, 0] for _ in truth], truth)
    chosen = decision(scores["source"], scores.get("candidate"), scores["zero"])
    require(
        len(truth) == 128
        and scores == result["scores"]
        and chosen == result["decision"],
        "sealed gate disagrees with its retained outputs",
    )
    require(
        result["source_identity"] == models["source"].component_identity.digest
        and result["candidate_identity"]
        == (
            models["candidate"].component_identity.digest
            if "candidate" in models
            else None
        ),
        "evaluation candidate combination",
    )
    require(
        result["dataset_digest"] == index["cases"][case]["dataset_digest"]
        and result["observation_manifest_digest"]
        == index["cases"][case]["observation_manifest_digest"]
        and evaluation["evaluation_profile"] == protocol["evaluation"],
        "evaluation profile or training lineage",
    )
    return chosen


def reject(target, owner, native, name, operation):
    before, calls = logical_sha(owner), native.calls
    try:
        operation()
    except CellError as error:
        after = logical_sha(owner)
        result = {
            "name": name,
            "exception": f"{type(error).__name__}: {error}",
            "state_before": before,
            "state_after": after,
            "native_calls_before": calls,
            "native_calls_after": native.calls,
        }
        write(target / (name + ".json"), result)
        require(
            before == after and calls == native.calls,
            "rejected admission changed owner state or called native",
        )
        return result
    raise ValueError("required admission rejection unexpectedly succeeded: " + name)


def admit_case(root, protocol, index, evaluation, evaluation_pin, case):
    start = clock()
    process_identity = read_process_identity()
    target = root / case / "admission"
    target.mkdir()
    models = parameters(root, index, case)
    native, owner = runtime(root, protocol), None
    try:
        chosen = checked_evaluation(root, protocol, index, evaluation, case, models)
        owner = CellOwner(root / case / "owner.sqlite")
        require(
            owner.population_plan.record() == index["cases"][case]["population"]
            and logical_sha(owner) == index["cases"][case]["prepared_state_sha256"],
            "prepared owner frontier changed",
        )
        load = Loader(native, protocol, case)
        sessions = PopulationSessions(owner, load)
        old = sessions.resume("before-admission")
        require(
            old.snapshot == read(root / case / "OLD_REQUEST.json"),
            "old pinned request changed",
        )
        dataset = retained_training(owner, load, models["source"], case)
        require(
            dataset == read(root / case / "TRAINING_DATASET.json"),
            "owner-retained external observations changed",
        )
        manifest = NativeObservationManifest.from_record(
            read(root / case / "OBSERVATION_MANIFEST.json")
        )
        check_manifest(dataset, manifest)
        fit = read(root / case / "NATIVE_FIT.json")
        actual = dataset["external_observations"]["rows"]
        expected_bytes = b"".join(
            struct.pack("<iiiiHhh", *row["H"], *row["Z"], row["T"], *row["U"])
            for row in actual
        )
        source = models["source"]
        workspace = struct.pack("<QHhI", 64, source.lambda_q8, source.omega_q8, 1)
        require(
            fit["before"]["buffers_hex"][0] == expected_bytes.hex()
            and fit["before"]["buffers_hex"][2] == workspace.hex(),
            "native fit did not use actual owner observations",
        )
        before = version(owner, case)
        require(
            before["logical_epoch"] == before["generation"] == 0
            and before["identity"] == source.component_identity.digest
            and not before["consumed"],
            "original owner version",
        )
        rejected, transition = [], None
        if "candidate" in models:
            candidate = models["candidate"]
            require(
                fit["status"] == 80
                and fit["candidate"]["count"] == 64
                and fit["candidate"]["coefficients"]
                == [candidate.lambda_q8, candidate.omega_q8],
                "parameter artifact was not the native fit output",
            )
            binding = before["state"]["execution_binding"]
            component = NativeParameterCandidate(
                native,
                "pred",
                candidate,
                partition(case).run_id,
                TimeContract(**binding["contract"]),
                binding["start_us"],
                observation_manifest=manifest,
            )
            qualification = Qualification(
                source.component_identity.digest,
                candidate.component_identity.digest,
                evaluation_pin,
            )
            rejected.append(
                reject(
                    target,
                    owner,
                    native,
                    "missing-independent-admission",
                    lambda: owner.adopt(partition(case), component, qualification),
                )
            )
            admitted = {qualification: chosen["accepted"]}
            owner.qualify = lambda checked: admitted.get(checked, False)
            wrong = Qualification(
                qualification.source_identity,
                qualification.candidate_identity,
                digest(["unrelated-evaluation", evaluation_pin]),
            )
            rejected.append(
                reject(
                    target,
                    owner,
                    native,
                    "unrelated-evaluation-pin",
                    lambda: owner.adopt(partition(case), component, wrong),
                )
            )
            if chosen["accepted"]:
                transition = owner.adopt(partition(case), component, qualification)
                branch = "ADOPT"
            else:
                rejected.append(
                    reject(
                        target,
                        owner,
                        native,
                        "actual-candidate-held",
                        lambda: owner.adopt(partition(case), component, qualification),
                    )
                )
                branch = "HOLD"
        else:
            require(
                fit["status"] == 0
                or fit["candidate"]["coefficients"]
                == [source.lambda_q8, source.omega_q8],
                "NoUpdate needs the actual native no-change result",
            )
            branch = "NoUpdate"
        accepted = branch == "ADOPT"
        active = models["candidate"] if accepted else source
        after = version(owner, case)
        exact = sorted([[row.partition, row.request] for row in manifest.rows])
        unused = sorted(
            [
                list(row)
                for row in owner._population.observations(
                    "pred", source.component_identity, 0
                )
            ]
        )
        require(
            after["identity"] == active.component_identity.digest
            and after["logical_epoch"] == after["generation"] == int(accepted),
            "owner deployed the wrong version",
        )
        require(
            after["consumed"] == (exact if accepted else [])
            and unused == ([] if accepted else exact),
            "owner consumed a different observation set",
        )
        if not accepted:
            require(
                after == before, "HOLD or NoUpdate changed retained owner version/state"
            )
        require(
            old.snapshot == read(root / case / "OLD_REQUEST.json"),
            "admission changed old request binding",
        )
        new = sessions.open("after-admission", old.payload)
        require(
            new.snapshot["bindings"]["pred"]["identity_digest"]
            == active.component_identity.digest
            and new.snapshot["bindings"]["pred"]["logical_epoch"] == int(accepted),
            "new request did not load actual admitted version",
        )
        warm = {}
        for name, session, model in (("old", old, source), ("new", new, active)):
            payloads = events(
                session.payload["inputs"],
                session.snapshot["bindings"]["pred"]["execution_binding"],
            )
            calls = native.calls
            receipt = session.step("pred", "serve:0", payloads[0])
            require(
                receipt["status"] == "committed"
                and receipt["identity_digest"] == model.component_identity.digest
                and native.calls == calls + 1,
                "warm request did not execute pinned native parameters",
            )
            warm[name] = {
                "session": session.snapshot,
                "payloads": payloads,
                **receipt_record(receipt, native, calls),
            }
        write(target / "WARM_REQUESTS.json", warm)
        result = {
            "case": case,
            "branch": branch,
            "intended_branch": protocol["cases"][case]["intended_branch"],
            "matches_intended_branch": branch
            == protocol["cases"][case]["intended_branch"],
            "decision": chosen,
            "evaluation_sha256": evaluation_pin,
            "before": before,
            "after_transition": after,
            "transition_checkpoint": transition,
            "exact_training_set": exact,
            "rejections": rejected,
            "active_identity": active.component_identity.digest,
            "native_forward_calls": native.calls,
            "native_forward_ns": native.native_ns,
            "state_after_warm_sha256": logical_sha(owner),
            "process_id": process_identity["pid"],
            "process_identity": process_identity,
            "timing": elapsed(start),
        }
        require(
            read_process_identity() == process_identity,
            "admission process identity changed",
        )
        write(target / "RESULT.json", result)
        return result
    finally:
        write(
            target / "COST.json",
            {
                "process_identity": process_identity,
                "actual_native_calls": native.calls,
                "actual_native_ns": native.native_ns,
                "timing": elapsed(start),
            },
        )
        if owner is not None:
            owner.close()
            shutil.copyfile(
                root / case / "owner.sqlite", target / "ADMITTED_OWNER.sqlite"
            )


def admit(root, index_pin, evaluation_pin):
    start = clock()
    process_identity = read_process_identity()
    protocol, index = load_index(root, index_pin)
    evaluation = pinned(root / "EVALUATION.json", evaluation_pin)
    require(
        evaluation["index_sha256"] == index_pin
        and set(evaluation["cases"]) == set(protocol["cases"]),
        "independent evaluation must cover the sealed three cases",
    )
    verify_files(root, evaluation["files"])
    results = {
        case: admit_case(root, protocol, index, evaluation, evaluation_pin, case)
        for case in protocol["cases"]
    }
    files = [
        file_row(root, path)
        for case in protocol["cases"]
        for path in sorted((root / case / "admission").glob("*"))
        if path.is_file()
    ]
    load_index(root, index_pin)
    pinned(root / "EVALUATION.json", evaluation_pin)
    verify_files(root, evaluation["files"])
    require(
        read_process_identity() == process_identity
        and all(
            value["process_identity"] == process_identity for value in results.values()
        ),
        "admission cases did not retain the actual stage process identity",
    )
    write(
        root / "ADMISSION.json",
        {
            "schema": "hepta.native-parameter-owner-admission.v2",
            "status": "COMPLETED",
            "matches_intended_branches": all(
                value["matches_intended_branch"] for value in results.values()
            ),
            "index_sha256": index_pin,
            "evaluation_sha256": evaluation_pin,
            "cases": results,
            "files": files,
            "actual_native_forward_calls": sum(
                value["native_forward_calls"] for value in results.values()
            ),
            "new_state_targets": 0,
            "process_id": process_identity["pid"],
            "process_identity": process_identity,
            "timing": elapsed(start),
        },
    )
