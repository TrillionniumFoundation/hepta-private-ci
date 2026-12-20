"""Commit external observations through the real owner, then fit with HIA."""

import hashlib
import json
import shutil
import struct

from hepta_cells.component_types import digest
from hepta_cells.lifecycle import CellOwner
from hepta_cells.native_parameter_observations import capture_native_observations
from hepta_cells.population_session import PopulationSessions
from loop_artifacts import (
    HERE,
    clock,
    elapsed,
    file_row,
    native_ls,
    pinned,
    read,
    sha,
    sources,
    write,
)
from loop_data import events, inputs, require, rows
from loop_owner import (
    BUDGET,
    check_manifest,
    image,
    initial,
    partition,
    retained_training,
    rule_profile,
    runtime,
)


def logical_sha(owner):
    raw = json.dumps(
        image(owner), sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode()
    return hashlib.sha256(raw).hexdigest()


def save_parameters(path, parameters):
    with path.open("xb") as stream:
        stream.write(parameters.encode())
    require(sha(path) == parameters.digest(), "parameter artifact bytes")
    return {
        "path": path.name,
        "sha256": sha(path),
        "identity": parameters.component_identity.digest,
        "coefficients_q8": [parameters.lambda_q8, parameters.omega_q8],
    }


def libraries(root, protocol, forward_library, estimator_build, estimator_pin):
    require(
        estimator_pin == protocol["native_fit"]["build_result_sha256"],
        "published estimator build pin",
    )
    build = pinned(estimator_build / "BUILD_RESULT.json", estimator_pin)
    require(
        build["status"] == "PASS"
        and build["source_unchanged"] is True
        and build["library"] == protocol["native_fit"]["library_name"],
        "fixed successful estimator build required",
    )
    require(
        sha(forward_library) == protocol["forward"]["library_sha256"],
        "fixed forward library required",
    )
    pinned(estimator_build / "SOURCE_MANIFEST.json", build["source_pin"])
    target = root / "libraries"
    target.mkdir()
    for source, name in (
        (forward_library, "temporal_forward.so"),
        (estimator_build / build["library"], build["library"]),
        (estimator_build / "BUILD_RESULT.json", "BUILD_RESULT.json"),
        (estimator_build / "SOURCE_MANIFEST.json", "LS_SOURCE_MANIFEST.json"),
    ):
        require(not (target / name).exists(), "new immutable library destination")
        shutil.copyfile(source, target / name)
        require(sha(source) == sha(target / name), "copied native build changed")
    require(
        sha(target / build["library"]) == build["library_sha256"],
        "estimator library build pin",
    )
    write(
        root / "LIBRARIES.json",
        {
            "forward_original": str(forward_library),
            "forward_sha256": sha(forward_library),
            "ls_build_original": str(estimator_build),
            "ls_build_sha256": estimator_pin,
            "ls_source_pin": build["source_pin"],
            "ls_library_sha256": build["library_sha256"],
        },
    )


def prepare_case(root, protocol, case, estimator):
    start = clock()
    target = root / case
    target.mkdir()
    native = runtime(root, protocol)
    source, models, plan, load = initial(protocol, case, native)
    owner = CellOwner(target / "owner.sqlite", population=plan)
    fit_before, fit_ns = estimator.calls, estimator.native_ns
    generated_training_targets = 0
    try:
        for name, model in models.items():
            owner.create(
                partition(case, name), model, budget=BUDGET, total_work_units=10000
            )
        sessions = PopulationSessions(owner, load)
        serve = {
            "schema": "hepta.native-parameter-serving-input.v1",
            "case": case,
            "inputs": inputs(protocol, case, "serve"),
        }
        old = sessions.open("before-admission", serve)
        write(target / "OLD_REQUEST.json", old.snapshot)
        training = rows(protocol, case, "train")
        generated_training_targets = len(training["rows"])
        observed = sessions.open(
            "training-observations",
            {
                "schema": "hepta.native-external-state-observations.v1",
                "case": case,
                "protocol_digest": digest(protocol),
                "external_observations": training,
            },
        )
        binding = observed.snapshot["bindings"]["pred"]["execution_binding"]
        receipts = []
        for index, payload in enumerate(events(training, binding)):
            receipt = observed.step("pred", f"observation:{index:03d}", payload)
            require(
                receipt["status"] == "committed" and receipt["state_applied"] is True,
                "actual source observation did not settle",
            )
            receipts.append(receipt)
        require(native.calls == 64, "exact source observation forward count")
        dataset = retained_training(owner, load, source, case)
        manifest = capture_native_observations(owner, partition(case), digest(dataset))
        check_manifest(dataset, manifest)
        write(target / "TRAINING_DATASET.json", dataset)
        write(target / "OBSERVATION_MANIFEST.json", manifest.record())
        write(target / "TRAINING_RECEIPTS.json", receipts)
        actual = dataset["external_observations"]["rows"]
        source_bytes = b"".join(
            struct.pack("<iiiiHhh", *row["H"], *row["Z"], row["T"], *row["U"])
            for row in actual
        )
        workspace = struct.pack(
            "<QHhI", len(actual), source.lambda_q8, source.omega_q8, 1
        )
        fit = estimator.call(source_bytes, workspace, label=case)
        write(target / "NATIVE_FIT.json", fit)
        require(
            fit["status"] in (0, 80),
            "native rejected the admitted training observations",
        )
        source_record = save_parameters(target / "source.parameters.json", source)
        candidate, no_update = None, None
        if fit["status"] == 0:
            no_update = "native zero-information status"
        elif fit["candidate"]["coefficients"] == [source.lambda_q8, source.omega_q8]:
            no_update = "native positive-D candidate has unchanged coefficients"
        else:
            rule, profile = rule_profile(protocol)
            proposed = source.successor(
                "parameters:" + case + ":candidate",
                *fit["candidate"]["coefficients"],
                dataset=manifest.dataset,
                observations=manifest.digest(),
                update_rule=rule,
                evaluation_profile=profile,
            )
            candidate = save_parameters(target / "candidate.parameters.json", proposed)
        require(
            not owner.db.execute("SELECT 1 FROM population_consumed").fetchone(),
            "fitting must not consume observations",
        )
        prepared_state = logical_sha(owner)
        write(
            target / "FIT_RESULT.json",
            {
                "source": source_record,
                "candidate": candidate,
                "no_update": no_update,
                "dataset_digest": manifest.dataset,
                "observation_manifest_digest": manifest.digest(),
                "native_status": fit["status"],
                "native_calls": estimator.calls - fit_before,
                "native_ns": estimator.native_ns - fit_ns,
                "forward_native_calls": native.calls,
                "forward_native_ns": native.native_ns,
                "training_state_targets": 64,
                "evaluation_state_targets": 0,
                "prepared_state_sha256": prepared_state,
                "timing": elapsed(start),
            },
        )
        return {
            "source": source_record,
            "candidate": candidate,
            "no_update": no_update,
            "dataset_digest": manifest.dataset,
            "observation_manifest_digest": manifest.digest(),
            "prepared_state_sha256": prepared_state,
            "population": plan.record(),
        }
    finally:
        write(
            target / "PREPARE_COST.json",
            {
                "forward_native_calls": native.calls,
                "forward_native_ns": native.native_ns,
                "estimator_native_calls": estimator.calls - fit_before,
                "estimator_native_ns": estimator.native_ns - fit_ns,
                "generated_training_state_targets": generated_training_targets,
                "timing": elapsed(start),
            },
        )
        owner.close()
        shutil.copyfile(target / "owner.sqlite", target / "PREPARED_OWNER.sqlite")


def prepare(root, forward_library, estimator_build, estimator_pin):
    start = clock()
    protocol, source_map = read(HERE / "loop_protocol.json"), sources()
    write(root / "SOURCE.json", source_map)
    write(root / "PROTOCOL.json", protocol)
    libraries(root, protocol, forward_library, estimator_build, estimator_pin)
    estimator = native_ls(root, protocol, root / "NATIVE_FIT_TRACE.jsonl")
    cases = {}
    try:
        for case in protocol["cases"]:
            cases[case] = prepare_case(root, protocol, case, estimator)
    finally:
        estimator.close()
        write(
            root / "FIT_COST.json",
            {
                "actual_estimator_native_calls": estimator.calls,
                "actual_estimator_native_ns": estimator.native_ns,
                "completed_cases": list(cases),
                "timing": elapsed(start),
            },
        )
    require(source_map == sources(), "source changed during preparation")
    files = [
        file_row(root, path)
        for path in sorted(root.rglob("*"))
        if path.is_file()
        and path.name not in ("owner.sqlite", "PREPARE_ATTEMPT.json")
        and not path.name.startswith("owner.sqlite-")
    ]
    write(
        root / "INDEX.json",
        {
            "schema": "hepta.native-parameter-owner-index.v1",
            "source_sha256": sha(root / "SOURCE.json"),
            "protocol_sha256": sha(root / "PROTOCOL.json"),
            "cases": cases,
            "files": files,
            "training_state_targets": 192,
            "evaluation_state_targets": 0,
            "actual_estimator_native_calls": estimator.calls,
            "native_forward_calls": sum(
                read(root / case / "PREPARE_COST.json")["forward_native_calls"]
                for case in cases
            ),
            "timing": elapsed(start),
            "scope": protocol["scope"],
        },
    )
