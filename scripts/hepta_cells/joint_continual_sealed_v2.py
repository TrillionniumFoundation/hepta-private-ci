"""Fit-only shards and cold confirmation after one complete external v2 seal.

No confirmation seed is scored by fit or seal. The confirmation command requires
both fixed 12-case shards and verifies all 24 fits/models before generating labels.
Development replay restores already fitted development artifacts without training.
"""

import argparse
from collections import defaultdict
import hashlib
import importlib
import importlib.util
import json
from pathlib import Path
import platform
import shutil
import sys
import time

import numpy as np


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def decode(raw):
    def unique(pairs):
        value = dict(pairs)
        if len(value) != len(pairs):
            raise ValueError("duplicate JSON key")
        return value

    return json.loads(raw, object_pairs_hook=unique)


def read(path):
    return decode(Path(path).read_bytes())


def write(path, value):
    with Path(path).open("x") as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")


def source_manifest(source):
    scripts = source / "scripts"
    return {
        str(f.relative_to(scripts)): sha(f)
        for package in ("hepta_cells", "hepta_pred1")
        for f in sorted((scripts / package).glob("*.py"))
    }


def prepare(source, manifest):
    path = Path(__file__).with_name("joint_continual_verify_v2.py")
    spec = importlib.util.spec_from_file_location("v2_sealed_replay", path)
    replay = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(replay)
    core = replay.load_core(source, manifest)
    study = importlib.import_module("hepta_cells.joint_continual_study_v2")
    protocol = (
        source / "research/seven_cell_audit_20261219/joint_continual_protocol_v2.json"
    )
    p = read(protocol)
    study.validate_protocol(p)
    return replay, core, study, p, sha(protocol)


def fit_only(source, output, shard, workers):
    if shard not in (0, 1) or workers not in (1, 2):
        raise ValueError("fixed shard index and one/two execution workers required")
    manifest = source_manifest(source)
    _, _, study, p, protocol_sha = prepare(source, manifest)
    output.mkdir(parents=True, exist_ok=False)
    seeds = p["confirmation_seeds"][4 * shard : 4 * shard + 4]
    metadata = dict(
        schema="hepta.joint-fit-shard.v2",
        protocol=p,
        protocol_sha256=protocol_sha,
        source_sha256=manifest,
        driver_sha256=sha(Path(__file__)),
        shard_index=shard,
        partition="confirmation",
        smoke=False,
        seeds=seeds,
        correlation_indices=[0, 1, 2],
        confirmation_generated=False,
        execution_workers=workers,
        python=platform.python_version(),
        numpy=np.__version__,
        clock_sources=study.clock_sources(),
        clock_scope="one fit-shard process; monotonic values are not comparable across providers or shards",
    )
    write(output / "PROTOCOL.json", metadata)
    started = study.clock()
    try:
        cases = study.fit_cases(p, seeds, [0, 1, 2], output, workers)
        if source_manifest(source) != manifest:
            raise ValueError("fit source changed")
        if (
            list(output.rglob("CONFIRMATION.json"))
            or list(output.rglob("confirmation-*.npz"))
            or list(output.rglob("postseal-panels"))
        ):
            raise ValueError("fit-only shard contains confirmation evidence")
        result = dict(
            schema="hepta.joint-fit-shard-seal.v2",
            status="FITTED_WITHOUT_CONFIRMATION",
            protocol_file_sha256=sha(output / "PROTOCOL.json"),
            shard_index=shard,
            cases=[
                dict(seed=c["seed"], rho=c["rho"], models=c["models"]) for c in cases
            ],
            fit_artifacts=[
                dict(seed=c["seed"], rho=c["rho"], sha256=c["fit_evidence_sha256"])
                for c in cases
            ],
            confirmation_generated=False,
            clocks=study.elapsed(started),
        )
        write(output / "FIT_SHARD.json", result)
        return dict(
            status=result["status"],
            shard_index=shard,
            cases=len(cases),
            fit_shard_sha256=sha(output / "FIT_SHARD.json"),
            clocks=result["clocks"],
        )
    except Exception as error:
        write(
            output / "FAILED.json",
            dict(
                error=f"{type(error).__name__}: {error}", clocks=study.elapsed(started)
            ),
        )
        raise


def model_names(p):
    rounds = len(p["phases"]) * p["batches_per_phase"] - p["feedback_delay_batches"]
    return (
        {"initial"}
        | {f"{arm}-phase-{j + 1}" for arm in p["arms"] for j in range(len(p["phases"]))}
        | {
            f"{arm}-{j}-{tag}"
            for arm in p["arms"][1:]
            for j in range(rounds)
            for tag in ("source", "candidate")
        }
    )


def verify_case_files(replay, core, directory, row, fit_sha, p):
    replay.fit_seal(core, directory, fit_sha)
    names = model_names(p)
    core.require(
        len(row["models"]) == len(names)
        and {r["name"] for r in row["models"]} == names,
        "sealed model set incomplete",
    )
    core.require(
        {f.name for f in (directory / "models").iterdir()}
        == {n + "-" + kind + ".npz" for n in names for kind in ("mem", "pred")},
        "model files incomplete",
    )
    for model in row["models"]:
        for kind, key in (
            ("mem", "mem_checkpoint_sha256"),
            ("pred", "pred_checkpoint_sha256"),
        ):
            core.require(
                sha(directory / "models" / (model["name"] + "-" + kind + ".npz"))
                == model[key],
                "sealed model bytes differ",
            )
    trace = read(directory / "TRAINING_TRACE.json")
    core.require(
        trace["seed"] == row["seed"]
        and trace["correlation"] == p["correlations"][row["rho"]]
        and set(trace["arms"]) == set(p["arms"]),
        "fit case identity differs",
    )


def gather_shards(source, shards):
    if len(shards) != 2 or len(set(shards)) != 2:
        raise ValueError("exactly two distinct fixed fit shards required")
    metadata = [read(root / "PROTOCOL.json") for root in shards]
    manifest = metadata[0]["source_sha256"]
    replay, core, study, p, protocol_sha = prepare(source, manifest)
    cases, fits, locations, references, indices = [], [], {}, [], set()
    driver = metadata[0]["driver_sha256"]
    for root, meta in zip(shards, metadata):
        record = read(root / "FIT_SHARD.json")
        index = meta["shard_index"]
        core.require(
            type(index) is int and index in (0, 1) and index not in indices,
            "fit shard index duplicated or invalid",
        )
        indices.add(index)
        seeds = p["confirmation_seeds"][4 * index : 4 * index + 4]
        wanted = {(s, rho) for s in seeds for rho in (0, 1, 2)}
        core.require(
            meta["schema"] == "hepta.joint-fit-shard.v2"
            and meta["protocol"] == p
            and meta["protocol_sha256"] == protocol_sha
            and meta["source_sha256"] == manifest
            and meta["driver_sha256"] == driver
            and meta["partition"] == "confirmation"
            and meta["smoke"] is False
            and meta["seeds"] == seeds
            and meta["correlation_indices"] == [0, 1, 2]
            and meta["confirmation_generated"] is False,
            "fit protocol/source differs",
        )
        core.require(
            record["schema"] == "hepta.joint-fit-shard-seal.v2"
            and record["status"] == "FITTED_WITHOUT_CONFIRMATION"
            and record["shard_index"] == index
            and record["protocol_file_sha256"] == sha(root / "PROTOCOL.json")
            and record["confirmation_generated"] is False
            and not (root / "FAILED.json").exists(),
            "fit shard seal differs",
        )
        core.require(
            len(record["cases"]) == len(record["fit_artifacts"]) == 12
            and {(c["seed"], c["rho"]) for c in record["cases"]}
            == {(c["seed"], c["rho"]) for c in record["fit_artifacts"]}
            == wanted,
            "fit shard case set incomplete",
        )
        core.require(
            {f.name for f in root.iterdir() if f.is_dir()}
            == {f"{s}-{r}" for s, r in wanted}
            and not list(root.rglob("CONFIRMATION.json"))
            and not list(root.rglob("confirmation-*.npz"))
            and not list(root.rglob("postseal-panels")),
            "fit shard has unexpected cases or confirmation data",
        )
        digests = {(c["seed"], c["rho"]): c["sha256"] for c in record["fit_artifacts"]}
        for row in record["cases"]:
            key = row["seed"], row["rho"]
            directory = root / f"{key[0]}-{key[1]}"
            verify_case_files(replay, core, directory, row, digests[key], p)
            locations[key] = directory
        cases.extend(record["cases"])
        fits.extend(record["fit_artifacts"])
        references.append(
            dict(
                shard_index=index,
                protocol_file_sha256=sha(root / "PROTOCOL.json"),
                fit_shard_sha256=sha(root / "FIT_SHARD.json"),
                clocks=record["clocks"],
            )
        )
    expected = {(s, r) for s in p["confirmation_seeds"] for r in (0, 1, 2)}
    core.require(
        set(locations) == expected
        and len(cases) == len(fits) == 24
        and source_manifest(source) == manifest,
        "full 24-case source/seal requirement failed",
    )
    value = dict(
        schema="hepta.joint-global-fit-seal.v2",
        protocol_sha256=protocol_sha,
        protocol_digest=core.C.digest(p),
        source_sha256=manifest,
        fit_driver_sha256=driver,
        cases=sorted(cases, key=lambda r: (r["seed"], r["rho"])),
        fit_artifacts=sorted(fits, key=lambda r: (r["seed"], r["rho"])),
        fit_shards=sorted(references, key=lambda r: r["shard_index"]),
        confirmation_generated=False,
    )
    return replay, core, study, p, value, locations


def create_global_seal(source, shards, output):
    if any(output.is_relative_to(root) for root in shards):
        raise ValueError("global seal must be new and outside original fit shards")
    _, _, study, _, value, _ = gather_shards(source, shards)
    write(
        output,
        dict(
            value,
            clocks=study.clock(),
            clock_scope="global seal process only; fit clocks remain in separate domains",
        ),
    )
    return dict(
        status="SEALED_ALL_24_FITS",
        global_seal_sha256=sha(output),
        confirmation_generated=False,
    )


def restore_case(core, study, directory, row, fit_sha, p):
    def pair(record):
        restored = core.restore(directory / "models", record, p, row["seed"])
        cell, binding = restored["cell"], restored["cell"].binding
        pool = core.S.SharedSemanticPool()
        pool.register_backend(
            core.S.CallableFeatureBackend(
                binding, 11, lambda rows: np.asarray(rows), lambda: binding.base
            )
        )
        mem = core.SC.SemanticComponent(pool, cell, restored["bundles"][0])
        pred = core.TC.TemporalComponent(
            restored["kernel"], restored["bundles"][1], "sealed"
        )
        return mem, pred

    models = {record["name"]: pair(record) for record in row["models"]}
    trace = read(directory / "TRAINING_TRACE.json")
    batches = len(p["phases"]) * p["batches_per_phase"]
    stream = [task for task in p["phases"] for _ in range(p["batches_per_phase"])]
    arms = {}
    for arm in p["arms"]:
        tr = trace["arms"][arm]
        count = 0 if arm == "frozen" else batches - p["feedback_delay_batches"]
        core.require(
            len(tr["events"]) == count and len(tr["pre_feedback_margins"]) == batches,
            "cold trajectory length differs",
        )
        current = [c.identity.digest for c in models["initial"]]
        for batch, event in enumerate(tr["events"]):
            source, candidate = (
                models[f"{arm}-{batch}-source"],
                models[f"{arm}-{batch}-candidate"],
            )
            e = event["evaluation"]
            choice = study.decide(
                e["gate"], e["old"]["nll"], e["anchor"], arm, e["order"], p
            )
            core.require(
                [c.identity.digest for c in source] == current == e["source_identities"]
                and [c.identity.digest for c in candidate] == e["candidate_identities"]
                and e["selection"] == choice
                and event["adoption"]["mode"] == choice["adoption_mode"],
                "cold trajectory source or mode differs",
            )
            for i in choice["selected"]:
                current[i] = candidate[i].identity.digest
        arms[arm] = dict(
            history=[models[f"{arm}-phase-{j + 1}"] for j in range(len(p["phases"]))],
            rounds=[
                (stream[b], models[f"{arm}-{b}-source"], models[f"{arm}-{b}-candidate"])
                for b in range(count)
            ],
            online=tr["pre_feedback_margins"],
            meter=defaultdict(int, tr["costs"]),
        )
    return dict(
        seed=row["seed"],
        rho=row["rho"],
        models=row["models"],
        root=directory,
        fit_evidence_sha256=fit_sha,
        initial=models["initial"],
        arms=arms,
    )


def copy_fit(core, source, destination):
    destination.mkdir()
    for row in core.read(source / "FIT_EVIDENCE.json")["files"]:
        relative = Path(row["path"])
        target = destination / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source / relative, target)
        core.require(sha(target) == row["sha256"], "fit artifact copy differs")
    shutil.copyfile(source / "FIT_EVIDENCE.json", destination / "FIT_EVIDENCE.json")


def confirm_copied(
    source,
    output,
    core,
    study,
    p,
    metadata,
    global_bytes,
    expected_global_sha,
    locations,
    fit_clocks,
    replay_of=None,
):
    core.require(
        hashlib.sha256(global_bytes).hexdigest() == expected_global_sha,
        "pinned global seal bytes differ",
    )
    seal = decode(global_bytes)
    seeds = (
        p["confirmation_seeds"]
        if metadata["partition"] == "confirmation"
        else [2026121931]
    )
    rhos = [0, 1, 2] if metadata["partition"] == "confirmation" else [1]
    expected_keys = {(seed, rho) for seed in seeds for rho in rhos}
    core.require(
        metadata["partition"] in ("development", "confirmation")
        and metadata["smoke"] is (metadata["partition"] == "development")
        and metadata["seeds"] == seeds
        and metadata["correlation_indices"] == rhos,
        "cold confirmation sample differs from the frozen partition",
    )
    core.require(
        len(seal["cases"]) == len(seal["fit_artifacts"]) == len(expected_keys)
        and {(row["seed"], row["rho"]) for row in seal["cases"]}
        == {(row["seed"], row["rho"]) for row in seal["fit_artifacts"]}
        == set(locations)
        == expected_keys,
        "complete pinned case set required before confirmation",
    )
    if output.is_relative_to(source) or any(
        output.is_relative_to(root) for root in locations.values()
    ):
        raise ValueError("confirmation output must be outside immutable inputs/source")
    output.mkdir(parents=True, exist_ok=False)
    write(output / "PROTOCOL.json", metadata)
    seal_path = output / "SEALED_MODELS.json"
    with seal_path.open("xb") as stream:
        stream.write(global_bytes)
    fits = {(r["seed"], r["rho"]): r["sha256"] for r in seal["fit_artifacts"]}
    started = study.clock()
    try:
        cases = []
        for row in seal["cases"]:
            key = row["seed"], row["rho"]
            target = output / f"{key[0]}-{key[1]}"
            copy_fit(core, locations[key], target)
            cases.append(restore_case(core, study, target, row, fits[key], p))
        # All cases, including every MEM and full PRED/Adam checkpoint, are now
        # restored. Nothing below runs until the complete global set passed.
        for case in cases:
            study.verify_fit(case)
        core.require(
            len(cases) == len(expected_keys)
            and {(case["seed"], case["rho"]) for case in cases} == expected_keys,
            "restored case set differs before any confirmation call",
        )
        core.require(
            source_manifest(source) == metadata["source_sha256"]
            and sha(seal_path) == expected_global_sha,
            "frozen source/global seal changed",
        )
        write(
            output / "RESTORE.json",
            dict(
                status="ALL_MODELS_COLD_RESTORED",
                cases=len(cases),
                model_pairs=sum(len(c["models"]) for c in cases),
                fit_performed=False,
                global_seal_sha256=sha(seal_path),
                python_executable=sys.executable,
                python=platform.python_version(),
                numpy=np.__version__,
                clocks=study.elapsed(started),
            ),
        )
        reports = []
        for case in cases:
            core.require(
                sha(seal_path) == expected_global_sha,
                "pinned seal copy changed before confirmation",
            )
            reports.append(study.confirm_retained(case, p, seal_path))
        summary = study.aggregate(
            reports, metadata["seeds"], metadata["correlation_indices"], p
        )
        core.require(
            source_manifest(source) == metadata["source_sha256"],
            "source changed during cold confirmation",
        )
        timing = study.elapsed(started)
        result = dict(
            schema="hepta.joint-continual-result.v2",
            status="COMPLETED_DESCRIPTIVE",
            partition=metadata["partition"],
            smoke=metadata["smoke"],
            total_cases=len(cases),
            seed_groups=len(summary),
            primary_comparison=p["primary_comparison"],
            seed_aggregates=summary,
            primary_mean_delta=float(
                np.mean([r["joint_minus_enumeration"] for r in summary])
            ),
            denominators=dict(
                sampling_unit="seed",
                correlation_count=len(metadata["correlation_indices"]),
                phase_count=len(p["phases"]),
                introduced_task_counts=[
                    len(set(p["phases"][: j + 1])) for j in range(len(p["phases"]))
                ],
                family_count=len(p["confirmation_families"]),
                arm_count=len(p["arms"]),
            ),
            inferential_claims=False,
            rsi_claim=False,
            native_adoption=False,
            fit_performed=False,
            wall_seconds=timing["wall_seconds"],
            parent_cpu_seconds=timing["process_cpu_seconds"],
            thread_cpu_seconds=timing["thread_cpu_seconds"],
            clocks=timing,
            wall_seconds_scope="cold copy/restore/confirmation stage only; fit clocks are separate and potentially overlapping",
            fit_shard_clocks=fit_clocks,
            execution_workers=1,
            cpu_accounting=study.clock_sources()["cpu_scope"],
            cost_scope=p["cost_scope"],
            scope=p["scope"],
            development_replay_of=replay_of,
            driver_sha256=sha(Path(__file__)),
        )
        write(output / "RESULT.json", result)
        return result
    except Exception as error:
        write(
            output / "FAILED.json",
            dict(
                error=f"{type(error).__name__}: {error}", clocks=study.elapsed(started)
            ),
        )
        raise


def confirm_global(source, shards, global_path, expected_sha, output):
    global_bytes = global_path.read_bytes()
    if hashlib.sha256(global_bytes).hexdigest() != expected_sha:
        raise ValueError("external global seal SHA differs")
    _, core, study, p, expected, locations = gather_shards(source, shards)
    actual = decode(global_bytes)
    core.require(
        all(actual.get(k) == v for k, v in expected.items()),
        "external global seal does not cover the exact complete fits",
    )
    core.require(
        sha(global_path) == expected_sha,
        "external global seal changed after validation",
    )
    metadata = dict(
        protocol=p,
        protocol_sha256=expected["protocol_sha256"],
        source_sha256=expected["source_sha256"],
        partition="confirmation",
        smoke=False,
        confirmation_generated=False,
        seeds=p["confirmation_seeds"],
        correlation_indices=[0, 1, 2],
        execution_workers=1,
        python=platform.python_version(),
        numpy=np.__version__,
        clock_sources=study.clock_sources(),
        global_seal_sha256=expected_sha,
        driver_sha256=sha(Path(__file__)),
    )
    return confirm_copied(
        source,
        output,
        core,
        study,
        p,
        metadata,
        global_bytes,
        expected_sha,
        locations,
        expected["fit_shards"],
    )


def replay_development(source, original, output):
    metadata = read(original / "PROTOCOL.json")
    replay, core, study, p, protocol_sha = prepare(source, metadata["source_sha256"])
    core.require(
        metadata["protocol"] == p
        and metadata["protocol_sha256"] == protocol_sha
        and metadata["partition"] == "development"
        and metadata["smoke"] is True
        and metadata["seeds"] == [2026121931]
        and metadata["correlation_indices"] == [1],
        "cold replay is limited to the predeclared development smoke",
    )
    global_path = original / "SEALED_MODELS.json"
    global_bytes = global_path.read_bytes()
    expected_global_sha = hashlib.sha256(global_bytes).hexdigest()
    seal = decode(global_bytes)
    core.require(
        seal["protocol_sha256"] == protocol_sha
        and seal["protocol_digest"] == core.C.digest(p)
        and len(seal["cases"]) == len(seal["fit_artifacts"]) == 1
        and (seal["cases"][0]["seed"], seal["cases"][0]["rho"]) == (2026121931, 1)
        and (seal["fit_artifacts"][0]["seed"], seal["fit_artifacts"][0]["rho"])
        == (2026121931, 1),
        "development model seal differs",
    )
    directory = original / "2026121931-1"
    verify_case_files(
        replay, core, directory, seal["cases"][0], seal["fit_artifacts"][0]["sha256"], p
    )
    core.require(
        sha(global_path) == expected_global_sha,
        "external development seal changed after validation",
    )
    return confirm_copied(
        source,
        output,
        core,
        study,
        p,
        dict(metadata, execution_workers=1, driver_sha256=sha(Path(__file__))),
        global_bytes,
        expected_global_sha,
        {(2026121931, 1): directory},
        [],
        replay_of=sha(original / "RESULT.json"),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "action", choices=("fit", "seal", "confirm", "replay-development")
    )
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--shard", type=int, choices=(0, 1))
    parser.add_argument("--workers", type=int, choices=(1, 2), default=2)
    parser.add_argument("--fit-shards", type=Path, nargs=2)
    parser.add_argument("--global-seal", type=Path)
    parser.add_argument("--seal-sha256")
    parser.add_argument("--development-run", type=Path)
    args = parser.parse_args()
    source, output = args.source.resolve(), args.output.resolve()
    if args.action == "fit":
        result = fit_only(source, output, args.shard, args.workers)
    elif args.action == "replay-development":
        if args.development_run is None:
            parser.error("development replay requires --development-run")
        result = replay_development(source, args.development_run.resolve(), output)
    else:
        if args.fit_shards is None:
            parser.error("seal/confirmation require the two complete --fit-shards")
        shards = [p.resolve() for p in args.fit_shards]
        if args.action == "seal":
            result = create_global_seal(source, shards, output)
        else:
            if args.global_seal is None or args.seal_sha256 is None:
                parser.error(
                    "confirmation requires --global-seal and its --seal-sha256"
                )
            result = confirm_global(
                source, shards, args.global_seal.resolve(), args.seal_sha256, output
            )
    print(json.dumps(result, allow_nan=False))


if __name__ == "__main__":
    main()
