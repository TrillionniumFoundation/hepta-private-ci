"""Separate-process restoration of old and new native parameter requests."""

import shutil

from hepta_cells.lifecycle import CellOwner
from hepta_cells.population_session import PopulationSessions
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
from loop_data import events, require
from loop_evaluate import parameters
from loop_owner import Loader, receipt_record, runtime, version
from loop_prepare import logical_sha
from loop_process import (
    read_process_identity,
    require_distinct_process,
    validate_process_identity,
)


def cold_case(root, protocol, index, admission, case):
    start = clock()
    prior = admission["cases"][case]
    process_identity = require_distinct_process(prior.get("process_identity"))
    target = root / case / "cold"
    target.mkdir()
    native, owner = runtime(root, protocol), None
    try:
        models = parameters(root, index, case)
        owner = CellOwner(root / case / "owner.sqlite")
        require(
            logical_sha(owner) == prior["state_after_warm_sha256"],
            "retained state changed before cold start",
        )
        sessions = PopulationSessions(owner, Loader(native, protocol, case))
        saved = read(root / case / "admission/WARM_REQUESTS.json")
        accepted = prior["branch"] == "ADOPT"
        source_expected = (
            set() if accepted else {tuple(row) for row in prior["exact_training_set"]}
        )
        candidate_expected, records = set(), {}
        for name, request in (("old", "before-admission"), ("new", "after-admission")):
            session = sessions.resume(request)
            require(
                session.snapshot == saved[name]["session"],
                "cold request lost its original identity or clock",
            )
            payloads = events(
                session.payload["inputs"],
                session.snapshot["bindings"]["pred"]["execution_binding"],
            )
            require(payloads == saved[name]["payloads"], "cold inputs changed")
            parameter = (
                models["candidate"] if name == "new" and accepted else models["source"]
            )
            before = native.calls
            replay = session.step("pred", "serve:0", payloads[0])
            warm_replay = receipt_record(replay, native, before)
            require(
                replay == saved[name]["receipt"] and native.calls == before,
                "warm replay changed full receipt or invoked native",
            )
            before = native.calls
            actual = session.step("pred", "serve:1", payloads[1])
            actual_record = receipt_record(actual, native, before)
            require(
                actual["identity_digest"] == parameter.component_identity.digest
                and actual["status"] == "committed"
                and actual["state_applied"] is True
                and native.calls == before + 1,
                "cold next request did not execute pinned parameters",
            )
            before = native.calls
            replay_next = session.step("pred", "serve:1", payloads[1])
            next_replay = receipt_record(replay_next, native, before)
            require(
                replay_next == actual and native.calls == before,
                "cold next retry changed full receipt or invoked native",
            )
            records[name] = {
                "snapshot": session.snapshot,
                "warm_replay": warm_replay,
                "cold_next": actual_record,
                "cold_next_replay": next_replay,
            }
            expected = (
                candidate_expected if name == "new" and accepted else source_expected
            )
            expected.update(
                (session.partition("pred").digest, step)
                for step in ("serve:0", "serve:1")
            )
        source_unused = set(
            owner._population.observations(
                "pred", models["source"].component_identity, 0
            )
        )
        require(
            source_unused == source_expected, "source unused observation set changed"
        )
        candidate_unused = set()
        if accepted:
            candidate_unused = set(
                owner._population.observations(
                    "pred", models["candidate"].component_identity, 1
                )
            )
            require(
                candidate_unused == candidate_expected,
                "candidate unused observation set changed",
            )
        require(
            version(owner, case) == prior["after_transition"] and native.calls == 2,
            "cold serving changed the admission frontier or call count",
        )
        if not accepted and "candidate" in models:
            deployed = owner.db.execute(
                "SELECT 1 FROM history WHERE identity=?",
                (models["candidate"].component_identity.digest,),
            ).fetchone()
            require(deployed is None, "held candidate appeared in owner history")
        result = {
            "case": case,
            "branch": prior["branch"],
            "matches_intended_branch": prior["matches_intended_branch"],
            "requests": records,
            "full_replay_count": 4,
            "native_forward_calls": native.calls,
            "native_forward_ns": native.native_ns,
            "unused_source": sorted(map(list, source_unused)),
            "unused_candidate": sorted(map(list, candidate_unused)),
            "final_version": version(owner, case),
            "final_owner_state_sha256": logical_sha(owner),
            "admission_process_id": prior["process_id"],
            "cold_process_id": process_identity["pid"],
            "admission_process_identity": prior["process_identity"],
            "cold_process_identity": process_identity,
            "new_state_targets": 0,
            "timing": elapsed(start),
        }
        require(
            read_process_identity() == process_identity,
            "cold process identity changed",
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
            shutil.copyfile(root / case / "owner.sqlite", target / "COLD_OWNER.sqlite")


def cold(root, index_pin, evaluation_pin, admission_pin):
    start = clock()
    protocol, index = load_index(root, index_pin)
    evaluation = pinned(root / "EVALUATION.json", evaluation_pin)
    admission = pinned(root / "ADMISSION.json", admission_pin)
    require(
        admission["index_sha256"] == index_pin
        and admission["evaluation_sha256"] == evaluation_pin
        and evaluation["index_sha256"] == index_pin
        and set(admission["cases"]) == set(protocol["cases"]),
        "cold restore must bind all sealed stages and cases",
    )
    verify_files(root, evaluation["files"])
    verify_files(root, admission["files"])
    previous = validate_process_identity(admission.get("process_identity"))
    require(
        admission["schema"] == "hepta.native-parameter-owner-admission.v2"
        and admission["process_id"] == previous["pid"]
        and all(
            row.get("process_identity") == previous
            and row["process_id"] == previous["pid"]
            for row in admission["cases"].values()
        ),
        "sealed admission cases must bind the complete actual process identity",
    )
    process_identity = require_distinct_process(previous)
    results = {
        case: cold_case(root, protocol, index, admission, case)
        for case in protocol["cases"]
    }
    load_index(root, index_pin)
    pinned(root / "EVALUATION.json", evaluation_pin)
    pinned(root / "ADMISSION.json", admission_pin)
    verify_files(root, evaluation["files"])
    verify_files(root, admission["files"])
    require(
        read_process_identity() == process_identity
        and all(
            row["cold_process_identity"] == process_identity for row in results.values()
        ),
        "cold cases did not retain the actual stage process identity",
    )
    files = [
        file_row(root, path)
        for case in protocol["cases"]
        for path in sorted((root / case / "cold").glob("*"))
        if path.is_file()
    ]
    result = {
        "schema": "hepta.native-parameter-owner-cold.v2",
        "status": "PASS"
        if all(row["matches_intended_branch"] for row in results.values())
        else "BRANCH_MISMATCH",
        "index_sha256": index_pin,
        "evaluation_sha256": evaluation_pin,
        "admission_sha256": admission_pin,
        "admission_process_identity": previous,
        "cold_process_identity": process_identity,
        "cases": results,
        "files": files,
        "actual_native_forward_calls": sum(
            value["native_forward_calls"] for value in results.values()
        ),
        "full_replay_count": sum(
            value["full_replay_count"] for value in results.values()
        ),
        "new_state_targets": 0,
        "timing": elapsed(start),
        "scope": protocol["scope"],
    }
    write(root / "COLD.json", result)
    require(
        result["status"] == "PASS",
        "predeclared functional branch mismatch retained; do not tune and rerun",
    )
