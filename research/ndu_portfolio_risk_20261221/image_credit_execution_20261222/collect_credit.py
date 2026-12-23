"""One frozen conditional-credit qualification, with original owned wait and cleanup."""
import argparse
import datetime
import hashlib
import json
import os
from pathlib import Path
import sys
import time
import traceback

HERE = Path(__file__).resolve().parent
DRIVER, WAIT_SECONDS = "run_credit_qualification.py", 300
BOOTSTRAP = "import sys,runpy;sys.path.insert(0,sys.argv[1]);sys.argv=sys.argv[2:];import torch,numpy;assert str(torch.__version__)=='2.14.0+cpu' and numpy.__version__=='2.3.5';runpy.run_path(sys.argv[0],run_name='__main__')"


def require(value, message):
    if not value:
        raise ValueError(message)


def identity(path):
    require(path.is_file() and not path.is_symlink(), "Expected ordinary file: "+str(path))
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1048576), b""):
            h.update(chunk)
    return dict(bytes=path.stat().st_size, sha256=h.hexdigest())


def dump(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n"); stream.flush(); os.fsync(stream.fileno())


def snapshot(args):
    execution = json.loads((HERE / "SOURCE_FREEZE.json").read_text())
    require(identity(HERE / "SOURCE_FREEZE.json")["sha256"] == args.execution_freeze_sha256, "Execution freeze differs")
    for name, expected in execution["files"].items():
        require(Path(name).name == name and identity(HERE / name) == expected, "Execution source differs: "+name)
    require({p.name for p in HERE.glob("*.py")} == {n for n in execution["files"] if n.endswith(".py")}, "Outer Python closure differs")
    expected = execution["science"]
    require(expected["publication"] == args.publication and expected["freeze_sha256"] == args.source_freeze_sha256, "Publication/freeze binding differs")
    freeze_id = identity(args.source / "SOURCE_FREEZE.json")
    require(freeze_id["sha256"] == args.source_freeze_sha256, "Scientific freeze differs")
    freeze = json.loads((args.source / "SOURCE_FREEZE.json").read_text())
    require(freeze["schema"] == "hepta.ndu.image-credit.freeze.v1", "Scientific freeze schema differs")
    files = {**freeze["sources"], **freeze["inputs"]}
    require(set(freeze["inputs"]) == {"data.npz", "generator.npz", "actor.npz", "INITIAL_STATE.npz", "step600.npz"}, "Input inventory differs")
    observed = {}
    for name, expected_id in files.items():
        require(Path(name).name == name, "Nonlocal scientific filename")
        observed[name] = identity(args.source / name)
        require(observed[name] == expected_id, "Scientific source/input differs: "+name)
    require({p.name for p in args.source.iterdir()} == set(files)|{"SOURCE_FREEZE.json"}, "Scientific directory closure differs")
    runtime = json.loads((HERE / "RUNTIME.json").read_text())
    require(sys.flags.isolated == 1 and sys.flags.optimize == 0 and sys.version == runtime["python_version"], "Interpreter contract differs")
    require(sys.executable == runtime["executable"], "Interpreter entry differs")
    for link in runtime["link_chain"]:
        require(os.readlink(link["path"]) == link["target"], "Interpreter link changed")
    runtime_files = [runtime["python_binary"], runtime["venv_config"]]
    if "libpython" in runtime:
        runtime_files.append(runtime["libpython"])
    runtime_files += [item for package in runtime["packages"].values() for item in package["files"]]
    for item in runtime_files:
        for link in item["links"]:
            require(os.readlink(link["path"]) == link["target"], "Runtime library link changed")
        require(str(Path(item["path"]).resolve(strict=True)) == item["resolved"], "Runtime resolution changed")
        require(identity(Path(item["resolved"])) == {k: item[k] for k in ("bytes", "sha256")}, "Runtime bytes changed")
    return dict(science=observed, source_freeze=freeze_id, execution_freeze=identity(HERE / "SOURCE_FREEZE.json"), runtime=identity(HERE / "RUNTIME.json"), plan=freeze["plan"])


def validate_inner(inner, before, publication):
    result = json.loads((inner / "RESULT.json").read_text())
    require(result["publication"] == publication and result["identity_before"] == result["identity_after"],
            "Inner source identity mismatch")
    require(result["identity_before"]["files"] == before["science"]
            and result["identity_before"]["freeze"] == before["source_freeze"], "Inner bound different bytes")
    require(result["passed"] is True and result["exit_code"] == 0 and result["optimizer_updates"] == 0
            and result["heldout_inputs"] == 0 and result["finite_grid_bias_corrected"] is False
            and result["plan"] == before["plan"], "Scientific result or plan differs")
    fraction = json.loads((inner / "FRACTION.json").read_text())
    require(fraction["passed"] is True and len(fraction["records"]) == 52
            and len(fraction["checks"]) == 147 and all(x["passed"] for x in fraction["checks"]), "Fraction did not close")
    boundary = json.loads((inner / "BOUNDARIES.json").read_text())
    require(len(boundary["grid_cases"]) == 20 and len(boundary["rejected"]) == 8
            and len(boundary["training_pair_rejections"]) == 4
            and boundary["training_pair"] == ["iid_grid", "midpoint_q_integrand"], "Boundary scope differs")
    means = json.loads((inner / "MEANS.json").read_text())
    checks = [json.loads(line) for line in (inner / "gradient_checks.jsonl").read_text().splitlines()]
    require(means == result["means"] and len(means["cases"]) == 24
            and means["gradient_tensor_comparisons"] == len(checks) == 528
            and all(x["passed"] for x in checks), "Full-gradient scope differs")
    kernels = [json.loads(line) for line in (inner / "common_kernel_checks.jsonl").read_text().splitlines()]
    require(len(kernels) == before["plan"]["common_kernel_records"] == 24
            and all(x["exact_common_mass"] == {"numerator": 1, "denominator": 1}
                    and x["coherent_with_existing_law_tolerance"] and x["zero_leaf_renormalization"]
                    and x["kernel_nodes"] == 141 for x in kernels), "Common-prefix finite-tree reference differs")
    sampling = json.loads((inner / "SAMPLING.json").read_text())
    require(sampling == result["sampling"] and len(sampling) == 4
            and sum(x["selected_paths"] for x in sampling) == 64
            and all(x["rollout_fields_and_rows_equal"] for x in sampling), "Actual replay scope differs")
    names = {"FRACTION.json", "BOUNDARIES.json", "MEANS.json", "SAMPLING.json", "gradient_checks.jsonl", "common_kernel_checks.jsonl", "RESULT.json"}
    names |= {f"{s}_{i}_beta{b}_{p}.npz" for s in ("initial", "step600") for i in (357, 8)
              for b in (0, 1, 5) for p in ("ideal_p", "midpoint_q_integrand")}
    names |= {f"sampling_{s}_{p}.npz" for s in ("initial", "step600") for p in ("iid_grid", "lhs_grid")}
    require(len(names) == 35 and {p.name for p in inner.iterdir()} == names|{"MANIFEST.json"},
            "Scientific artifact/failure inventory differs")
    manifest = json.loads((inner / "MANIFEST.json").read_text())
    actual = {name: identity(inner/name) for name in sorted(names)}
    require(actual == manifest, "Scientific manifest closure differs")
    return dict(result=identity(inner / "RESULT.json"), manifest=identity(inner / "MANIFEST.json"), members=len(actual))


def main():
    parser = argparse.ArgumentParser()
    for name in ("source", "output"):
        parser.add_argument("--"+name, type=Path, required=True)
    for name in ("publication", "source-freeze-sha256", "execution-freeze-sha256"):
        parser.add_argument("--"+name, required=True)
    args = parser.parse_args()
    args.source, args.output = args.source.resolve(strict=True), args.output.resolve()
    require(args.output != args.source and args.source not in args.output.parents and HERE not in args.output.parents,
            "Output must be outside the frozen source/execution directories")
    args.output.mkdir(parents=True, exist_ok=False)
    start, owner, failed = time.monotonic(), None, False
    record = dict(mode="qualification", publication=args.publication, started_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                  automatic_retry=False, actual_outer_exit_requires_external_observation=True)
    events, log_errors = [], []
    journal = (args.output / "events.jsonl").open("x")
    def emit(event):
        try:
            row = dict(elapsed_seconds=time.monotonic()-start, **event)
            events.append(row); journal.write(json.dumps(row, sort_keys=True)+"\n"); journal.flush(); os.fsync(journal.fileno())
        except Exception:
            log_errors.append(traceback.format_exc())
    inner = args.output / "science"
    try:
        record["identity_before"] = snapshot(args)
        sys.path.insert(0, str(HERE))
        from ownership import Owner
        import ownership
        require(Path(ownership.__file__).resolve() == HERE / "ownership.py", "Owner import differs")
        owner = Owner(emit); owner.prepare()
        command = [sys.executable, "-I", "-B", "-c", BOOTSTRAP, str(args.source), str(args.source / DRIVER),
                   "--output", str(inner), "--publication", args.publication]
        record.update(command=command, scientific_wait_seconds=WAIT_SECONDS, leader_reap_grace_seconds=5, adopted_wait_grace_seconds=5)
        dump(args.output / "START.json", record)
        require(not log_errors, "Event log failed before child creation")
        with (args.output / "stdout.log").open("xb") as stdout, (args.output / "stderr.log").open("xb") as stderr:
            owner.launch(command, stdout, stderr)
            require(not log_errors, "Event log failed after child creation")
            record["timed_out"] = owner.wait_leader(WAIT_SECONDS)
    except BaseException:
        failed = True; record["failure"] = traceback.format_exc(); emit(dict(event="failure", detail=record["failure"]))
    if owner is not None and owner.process is not None:
        for key, action in (("group_termination", owner.terminate_group_once), ("child_returncode", owner.reap_leader),
                            ("descendant_cleanup", owner.drain_adopted)):
            try:
                record[key] = action()
            except BaseException:
                failed = True; record[key+"_failure"] = traceback.format_exc()
        cleanup = record.get("descendant_cleanup", {})
        record["output_complete"] = owner.reaped and cleanup.get("complete") is True and cleanup.get("observed") == []
        failed |= record.get("child_returncode") != 0 or record.get("timed_out") is not False or not record["output_complete"]
    else:
        record["output_complete"], failed = False, True
    try:
        if owner is not None and owner.reaped:
            dump(args.output / "DRIVER_WAIT.json", dict(returncode=record["child_returncode"], command=record["command"],
                 source="ownership.Owner.reap_leader / actual subprocess.Popen.wait", driver_waited=True))
        record["identity_after"] = snapshot(args)
        require(record["identity_before"] == record["identity_after"], "Source/runtime changed")
        if not failed:
            record["scientific_output"] = validate_inner(inner, record["identity_before"], args.publication)
    except BaseException:
        failed = True; record["closure_failure"] = traceback.format_exc()
    emit(dict(event="close_attempt", provisional_passed=not failed, finality_requires_real_outer_exit=True))
    try:
        journal.close()
    except Exception:
        log_errors.append(traceback.format_exc())
    failed |= bool(log_errors)
    record.update(passed=not failed, exit_code=int(failed), journal_failures=log_errors, events=events,
                  elapsed_before_seal=time.monotonic()-start, ended_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
    dump(args.output / "RESULT.json", record)
    dump(args.output / "MANIFEST.json", {str(p.relative_to(args.output)): identity(p)
                                        for p in sorted(args.output.rglob("*")) if p.is_file()})
    print(json.dumps(dict(mode="qualification", passed=not failed, child_returncode=record.get("child_returncode"))), flush=True)
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
