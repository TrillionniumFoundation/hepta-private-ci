"""Freeze data/source only. Never instantiate a backend, execute a candidate or fit.

This creates a new bounded DEV mechanism workload, not a scientific holdout.
The source package carries implementation, not any old learned checkpoint.
"""
import hashlib
import importlib
import io
import json
from pathlib import Path
import random
import subprocess
import sys
import tarfile

SOURCE_COMMIT = "19ad98a7c63f28955386edde594dc1eab06350e9"
REMOTE = Path("/home/qian-qi/hepta-cell-normal-fresh-readout-ca1a-20261208-v1")
OUTPUT = Path("/home/qian-qi/hepta-cell-normal-fresh-readout-ca1a-20261208-v1-execution")
PYTHON = "/home/qian-qi/hepta-cell-closure-ca1a-runtime-20261207-py313/bin/python"
ASSETS = "/home/qian-qi/hepta-cell-closure-ca1a-runtime-20261207-assets/verified-models-v1-manifest.json"
ASSETS_SHA = "9207bf7dc8fe830f7855211ba0f14e4d327ca3285e0891c619a6ba3f89ddfcc6"
CHECKPOINT_SHA = "fb3c274b5483d8a39db53cae2a701a1aef97390eeffb26c03a0700a5ef8f9747"
SOURCE_NAMES = ("__init__.py", "software_feature_service.py", "software_action.py", "software_tasks.py",
                "software_service.py", "software_backend.py", "torch_backend.py", "software_readouts.py",
                "model_heads.py", "model_protocol.py", "model_backend.py")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode()


def main(repository, originals, directory):
    repository, originals, directory = map(Path, (repository, originals, directory))
    directory.mkdir(mode=0o700)
    files, pins = {}, {}
    for name in SOURCE_NAMES:
        relative = "experiments/verification_cell_verify1/"+name
        raw = subprocess.check_output(["git", "show", SOURCE_COMMIT+":"+relative], cwd=repository)
        files["source/"+relative], pins[relative] = raw, sha(raw)
    files["source/experiments/__init__.py"] = b'"""Frozen source namespace for this actual research preparation."""\n'
    source = directory / "source"
    for name, raw in files.items():
        path = directory / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(raw)
    # These two modules import only the standard library. Only pure builders
    # are called; no software_tasks.execute/reference, actor, torch or backend.
    sys.path.insert(0, str(source))
    tasks = importlib.import_module("experiments.verification_cell_verify1.software_tasks")
    checkpoint = (originals / "checkpoint.json").read_bytes()
    assets = (originals / "assets.json").read_bytes()
    if sha(checkpoint) != CHECKPOINT_SHA or sha(assets) != ASSETS_SHA:
        raise ValueError("the retained original external dependency metadata changed")
    old = json.loads(checkpoint)
    basis = dict(schema="hepta.frozen-software-feature-basis.v1", encoder_identity=old["encoder_identity"],
                 base_sha256=old["base_sha256"], feature_width=1024,
                 feature_semantics="complete final prompt token hidden state, signed FP32, no readout or calibration")
    files["basis.json"] = canonical(basis)
    files["original-assets-manifest.json"] = assets
    files["original-runtime-identity.json"] = (originals / "source-journal/runtime_identity.json").read_bytes()
    rng = random.Random(2026120801)
    workload_pins = []
    for index, (name, family, slot) in enumerate((("train", "affine_clip", 208), ("next", "interval_count", 209))):
        task = tasks.BUILDERS[family](rng, slot)
        sources = task["sources"][:2]
        rng.shuffle(sources)
        episode_id = f"fresh-readout-chain-v1/{name}"
        candidates, private = [], {}
        for candidate_id, raw_source in zip(("program.left", "program.right"), sources):
            view = dict(schema="hepta.software-view.v1", context=tasks.CONTEXTS[family], specification=task["spec"], source=raw_source)
            candidates.append(dict(candidate_id=candidate_id, view=view))
            private[candidate_id] = dict(task_id=sha(canonical(view)), public=view, family=family,
                                         parameters=task["parameters"], inputs=task["inputs"])
        request = dict(schema="hepta.software-inference-request.v1", request_id=episode_id, candidates=candidates)
        workload = dict(schema="hepta.registered-software-workload.v1", generator_seed=2026120801, slot_base=slot,
                        episodes=[dict(episode_id=episode_id, public_request=request, private_cases=private)],
                        source_sha256={n:pins["experiments/verification_cell_verify1/"+n] for n in ("software_action.py", "software_tasks.py")},
                        scope="one predeclared fresh DEV mechanism task; 0 independent scientific samples; no observed outcomes in preparation")
        files[f"workload-{name}.json"] = canonical(workload)+b"\n"
        workload_pins.append((name, episode_id, sha(files[f"workload-{name}.json"]), len(task["inputs"])))
    objective = sha(b"hepta.fresh-readout.normal-software-finite-suite.dev-mechanism.v1")
    process = dict(python=PYTHON, project_root=str(REMOTE / "source"), assets=ASSETS, assets_sha256=ASSETS_SHA,
                   basis=str(REMOTE / "basis.json"), basis_sha256=sha(files["basis.json"]), source_pins=pins,
                   device="cpu", maximum_elapsed_ms=60000)
    programs = []
    for name, episode_id, digest, _ in workload_pins:
        programs.append(dict(python=PYTHON, project_root=str(REMOTE / "source"), workload=str(REMOTE / f"workload-{name}.json"),
                             workload_sha256=digest, directory=str(OUTPUT / ("software-task" if name=="train" else "software-next-task")),
                             run_id=f"fresh-readout-chain-v1-{name}", episode_id=episode_id, objective_sha256=objective,
                             maximum_actor_elapsed_ms=30000, memory=dict(mode="initialize", lifetime_ms=900000) if name=="train" else dict(mode="existing")))
    # Dynamic root/reception pins are deliberately absent here; the unique
    # normal harness fills only its own actual original receipts, never labels.
    training = dict(directory=str(OUTPUT / "gradient"), snapshot_id="fresh-readout-chain-v1-dataset",
                    attempt_id="fresh-readout-chain-v1-fit", model_lease_id="fresh-readout-chain-v1-model-update",
                    steps=4, requested_learning_rate=0.25, l2=0.01, maximum_numerical_elapsed_micros=5000000,
                    model_lease_lifetime_ms=60000, maximum_source_bytes=1048576, maximum_source_elapsed_micros=30000000)
    config = dict(schema="hepta.actual-normal-fresh-readout-artifact-next-task-experiment.v1", output=str(OUTPUT),
                  namespace="ca1a-normal-fresh-readout-20261208-v1", process=process, program=programs[0], training=training, next_program=programs[1])
    files["CONFIG.json"] = canonical(config)+b"\n"
    files["PREPARATION.json"] = canonical(dict(schema="hepta.normal-fresh-readout-frozen-preparation.v1", status="PREPARED_NOT_EXECUTED",
        python_source_git_commit=SOURCE_COMMIT, source_files=11, config_sha256=sha(files["CONFIG.json"]),
        metadata_origin=dict(checkpoint_sha256=CHECKPOINT_SHA, selected_fields=["encoder_identity", "base_sha256"],
                             old_heads_included=False, old_normalization_included=False, old_calibration_included=False),
        workloads=[dict(name=name, episode_id=episode, sha256=digest, checked_inputs_if_executed=count) for name, episode, digest, count in workload_pins],
        planned_normal_commands=5, planned_qwen_forwards=4, planned_actual_programs=2, planned_readout_steps=4,
        actual_forwards=0, actual_programs=0, actual_training_steps=0, independent_science_n=0, adoption="NO_ADOPTION",
        runtime_scope="expected prior dependency versions/model implementation identity; Python/Torch core binaries and all dynamic libraries are not fully pinned"))+b"\n"
    files["MANIFEST.json"] = canonical({name:dict(bytes=len(raw),sha256=sha(raw)) for name,raw in sorted(files.items())})+b"\n"
    for name, raw in files.items():
        path=directory/name
        if path.exists():
            if path.read_bytes()!=raw:
                raise ValueError("prepared source bytes changed")
        else:
            with path.open("xb") as stream:
                stream.write(raw)
    archive=directory.parent/"source-config.tar.gz"
    with archive.open("xb") as stream:
        import gzip
        with gzip.GzipFile(filename="",mode="wb",fileobj=stream,mtime=0) as compressed:
            with tarfile.open(fileobj=compressed,mode="w",format=tarfile.USTAR_FORMAT) as tar:
                for name,raw in sorted(files.items()):
                    item=tarfile.TarInfo(name);item.size=len(raw);item.mode=0o600;item.mtime=0
                    tar.addfile(item,io.BytesIO(raw))
    print(json.dumps(dict(config_sha256=sha(files["CONFIG.json"]),archive_sha256=sha(archive.read_bytes()),archive_bytes=archive.stat().st_size,
                         entries=len(files), remote_root=str(REMOTE), output=str(OUTPUT), status="PREPARED_NOT_EXECUTED"),sort_keys=True))


if __name__ == "__main__":
    if len(sys.argv)!=4:
        raise SystemExit("usage: prepare.py ABS_REPOSITORY ABS_ORIGINAL_PERCEPTION ABS_NEW_DIRECTORY")
    main(*sys.argv[1:])
