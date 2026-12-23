"""Create source/execution byte freezes without importing qualification modules."""
import argparse
import hashlib
import json
import os
from pathlib import Path

REMOTE = Path("/home/qian-qi/.cache/ndu-joint-step-qualification-282018167c22-v1")
SCIENCE = {"step_math.py", "step_case.py", "primitive_checks.py", "envelope_checks.py",
           "gate.py", "qualify.py", "WORK_PLAN.json", "PROTOCOL_ZH.md", "SOURCE_BINDINGS.json"}
REFERENCES = {"finite_ndu.py", "interval_math.py", "joint_interval_primitives.py",
              "joint_global_bounds.py", "joint_history_graph.py"}
EXECUTION = {"collect_once.py", "ownership.py", "EXECUTION_PROTOCOL_ZH.md"}


def need(ok, label):
    if not ok:
        raise ValueError(label)


def info(path, target=None):
    path = Path(path)
    need(path.is_file() and not path.is_symlink(), "ordinary_local_source")
    data = path.read_bytes()
    row = dict(bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
    if target is not None:
        row.update(path=str(target), resolved_path=str(target))
    return row


def save(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, sort_keys=True, indent=2)
        stream.write("\n"); stream.flush(); os.fsync(stream.fileno())


def checked_publication(path, expected_schema, freeze_hash):
    data = json.loads(path.read_text())
    need(data["schema"] == expected_schema and data["source_freeze_sha256"] == freeze_hash
         and data["all_source_readbacks_equal"] is True and data["git_ref_exit_code"] == 0
         and data["git_ref_matches_commit"] is True, "actual_science_publication")
    return data


def source_freeze(root):
    source = root / "source"
    need({p.name for p in source.iterdir()} == SCIENCE | {"references"}, "exact_local_science")
    refs = source / "references"
    need({p.name for p in refs.iterdir()} == REFERENCES, "exact_local_references")
    bindings = json.loads((source / "SOURCE_BINDINGS.json").read_text())
    reference_ids = {}
    for name in sorted(REFERENCES):
        row = info(refs / name, REMOTE / "source_v1/references" / name)
        need(all(row[k] == bindings["references"][name][k] for k in ("bytes", "sha256")), "unchanged_reference")
        reference_ids[name] = row
    base = json.loads((root / "runtime/RUNTIME_BASE.json").read_text())
    extra = json.loads((root / "runtime/RUNTIME_EXTRA.json").read_text())
    numpy = json.loads((root / "runtime/NUMPY_FILES.json").read_text())
    actual = json.loads((root / "runtime/NUMPY_METADATA_ACTUAL.json").read_text())
    need(len(extra["files"]) == 703 and len(numpy["files"]) == 903
         and numpy["before_after_equal"] is True and numpy["numerical_imports"] == 0, "actual_runtime_inventory")
    need(actual["exit_code"] == 0 and actual["state"] == "succeeded" and actual["timed_out"] is False
         and all(actual[k] for k in ("output_complete", "output_durable", "terminal_publication_confirmed",
                                      "stdout_eof", "stderr_eof"))
         and actual["numpy_files_sha256"] == info(root / "runtime/NUMPY_FILES.json")["sha256"],
         "actual_numpy_metadata_receipt")
    runtime = {}
    for key, name in (("base", "RUNTIME_BASE.json"), ("extra", "RUNTIME_EXTRA.json"),
                      ("numpy", "NUMPY_FILES.json"), ("metadata_actual", "NUMPY_METADATA_ACTUAL.json")):
        runtime[key] = info(root / "runtime" / name, REMOTE / "runtime_v1" / name)
    python = dict(base["python_binary"])
    python["resolved_path"] = python.pop("resolved")
    need(python["path"] == base["executable"], "retained_python_entry")
    return dict(schema="hepta.joint-step.source-freeze.v1",
                sources={name: info(source / name) for name in sorted(SCIENCE)},
                references=reference_ids, reference_root=str(REMOTE / "source_v1/references"),
                runtime_manifests=runtime, python=python, python_version=base["python_version"],
                numpy_site="/home/qian-qi/hepta-ndu-coupled-282018167c22/runtime_v2/venv/lib/python3.14/site-packages",
                source_only_at_freeze=True, numerical_execution=0,
                runtime_scope="declared stdlib .py/.so and NumPy non-cache files; not every OS shared library")


def execution_freeze(root, publication):
    source = root / "source/SOURCE_FREEZE.json"
    science = json.loads(source.read_text())
    checked_publication(publication, "hepta.joint-step.science-publication.v1", info(source)["sha256"])
    directory = root / "execution"
    need({p.name for p in directory.iterdir()} == EXECUTION, "exact_local_execution")
    sources = {name: info(directory / name) for name in sorted(EXECUTION)}
    need(sources["ownership.py"]["sha256"] ==
         "a242cbb4618a7db9f4fbad0cfe928137ec27b2637024e3e87c1710e8bd7bb372", "unchanged_owner")
    return dict(schema="hepta.joint-step.execution-freeze.v1", sources=sources,
                science_freeze=info(source, REMOTE / "source_v1/SOURCE_FREEZE.json"),
                science_publication=info(publication, REMOTE / "receipts_v1/SCIENCE_PUBLICATION.json"),
                locations=dict(science=str(REMOTE / "source_v1"), execution=str(REMOTE / "execution_v1"),
                               output=str(REMOTE / "run_v1"), outer_cache=str(REMOTE / "outer_cache_v1"),
                               child_cache=str(REMOTE / "child_cache_v1")),
                python=science["python"], scientific_imports=0)


def request_template(root):
    frozen_path = root / "execution/EXECUTION_FREEZE.json"
    frozen = json.loads(frozen_path.read_text())
    loc = frozen["locations"]
    return dict(host="rog", executable=frozen["python"]["path"],
                args=["-I", "-S", "-B", "-X", "pycache_prefix=" + loc["outer_cache"],
                      loc["execution"] + "/collect_once.py", "--output", loc["output"],
                      "--execution-freeze-sha256", info(frozen_path)["sha256"],
                      "--execution-publication", "ACTUAL_EXECUTION_PUBLICATION_PATH",
                      "--execution-publication-sha256", "ACTUAL_EXECUTION_PUBLICATION_SHA256"],
                cwd="/home/qian-qi", idempotency_key="ndu-joint-step-282018167c22-qualification-v1",
                timeout_seconds=180, memory_max_bytes=536870912, cpu_quota_percent=100, nice=10)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=("source", "execution"))
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--science-publication", type=Path)
    args = parser.parse_args()
    root = args.root.resolve(strict=True)
    if args.stage == "source":
        value = source_freeze(root)
        output = root / "source/SOURCE_FREEZE.json"
    else:
        need(args.science_publication is not None, "actual_publication_required")
        value = execution_freeze(root, args.science_publication)
        output = root / "execution/EXECUTION_FREEZE.json"
    save(output, value)
    if args.stage == "execution":
        save(root / "preparation/REQUEST.template.json", request_template(root))
    print(json.dumps(dict(path=str(output), **info(output), scientific_imports=0)), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


