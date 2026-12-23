"""One frozen shared-image training run, with unchanged owned wait and cleanup."""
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
DRIVER, WAIT_SECONDS = "train_shared_credit.py", 300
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
    require(freeze["schema"] == "hepta.ndu.credit-training.freeze.v1", "Scientific freeze schema differs")
    files = {**freeze["sources"], **freeze["inputs"]}
    expected_inputs = {"data.npz", "generator.npz", "actor.npz"}
    expected_inputs |= {f"baselines/{seed}/{name}" for seed in (7103, 8207, 9301)
                        for name in ("RESULT.json", "MANIFEST.json", "INITIAL_STATE.npz", "updates.jsonl", "timings.jsonl")}
    expected_inputs |= {f"unshared_baselines/{seed}/{name}" for seed in (7103, 8207, 9301)
                        for name in ("RESULT.json", "MANIFEST.json")}
    require(set(freeze["inputs"]) == expected_inputs and len(freeze["sources"]) == 19
            and freeze["plan"]["implementation"] == "batch_local_correct_image_union", "Input/source inventory differs")
    observed = {}
    for name, expected_id in files.items():
        require(not Path(name).is_absolute() and ".." not in Path(name).parts, "Nonlocal scientific filename")
        observed[name] = identity(args.source / name)
        require(observed[name] == expected_id, "Scientific source/input differs: "+name)
    require({str(p.relative_to(args.source)) for p in args.source.rglob("*") if p.is_file()} == set(files)|{"SOURCE_FREEZE.json"}
            and not any(p.is_symlink() for p in args.source.rglob("*")), "Scientific directory closure differs")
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
    evidence = {"outer_result": args.qualification/"RESULT.json", "outer_manifest": args.qualification/"MANIFEST.json",
                "driver_wait": args.qualification/"DRIVER_WAIT.json", "inner_result": args.qualification/"science"/"RESULT.json",
                "inner_manifest": args.qualification/"science"/"MANIFEST.json", "tool_terminal": args.qualification_terminal}
    for name, path in evidence.items():
        require(identity(path) == freeze["qualification"][name], "Qualification evidence changed: "+name)
    terminal = json.loads(json.loads(args.qualification_terminal.read_text())["content"][0]["text"])
    require(terminal["job_id"] == freeze["qualification"]["job_id"] and terminal["state"] == "succeeded"
            and terminal["exit_code"] == 0 and terminal["timed_out"] is False
            and all(terminal[k] for k in ("output_complete", "output_durable", "terminal_publication_confirmed")),
            "Actual qualification exit differs")
    return dict(science=observed, source_freeze=freeze_id, execution_freeze=identity(HERE/"SOURCE_FREEZE.json"),
                runtime=identity(HERE/"RUNTIME.json"), qualification={n: identity(p) for n, p in evidence.items()}, plan=freeze["plan"])


def validate_inner(inner, before, publication):
    result = json.loads((inner/"RESULT.json").read_text())
    require(result["publication"] == publication and result["identity_before"] == result["identity_after"],
            "Training source identity mismatch")
    require(result["identity_before"]["files"] == before["science"]
            and result["identity_before"]["freeze"] == before["source_freeze"]
            and result["qualification"]["artifacts"] == before["qualification"], "Bound different input bytes")
    require(result["completed"] is True and result["plan"] == before["plan"] and result["updates"] == 1800
            and result["selected_paths"] == 230400 and result["finite_grid_bias_corrected"] is False
            and [x["seed"] for x in result["fits"]] == [7103, 8207, 9301], "Training scope differs")
    for fit in result["fits"]:
        seed = fit["seed"]; folder = inner/str(seed)
        require(json.loads((folder/"RESULT.json").read_text()) == fit and fit["completed"] is True
                and fit["arm"] == "iid_credit_shared" and fit["updates"] == 600 and fit["selected_paths"] == 76800
                and fit["selected_update_full_tree_calls"] == 0, "Closed fit differs")
        rows = [json.loads(line) for line in (folder/"updates.jsonl").read_text().splitlines()]
        require(len(rows) == 600, "Update count differs")
        cumulative, totals = 0, []
        for step, row in enumerate(rows, 1):
            require(row["seed"] == seed and row["step"] == step and row["arm"] == "iid_credit_shared"
                    and row["full_tree_calls"] == 0 and len(row["adam_clocks"]) == 22
                    and all(x == step for x in row["adam_clocks"].values()), "Adam/update sequence differs")
            require(row["generator_actor_forward_macs"] == row["sampled_forward_macs"]+row["credit_forward_macs"]
                    and 0 <= row["unique_t_rows"] <= min(row["t_prefixes"], 32)
                    and row["credit_forward_macs"] == row["t_prefixes"]*288+row["unique_t_rows"]*4928
                    and row["credit_actor_forward_macs"] == row["t_prefixes"]*288
                    and row["credit_image_forward_macs"] == row["unique_t_rows"]*4928
                    and row["removed_image_rows"] == row["t_prefixes"]-row["unique_t_rows"]
                    and row["avoided_duplicate_image_macs"] == row["removed_image_rows"]*4928
                    and row["unshared_reference_credit_macs"] == row["t_prefixes"]*5216
                    and row["critic_forward_macs"] == 32*4128 and sum(row["route_counts"]) == 128,
                    "Paid work inventory differs")
            cumulative += row["generator_actor_forward_macs"]+row["critic_forward_macs"]
            require(cumulative == row["cumulative_forward_macs"], "Cumulative MAC differs")
            totals.append(cumulative)
        budget = before["plan"]["baseline_forward_budgets"][str(seed)]
        selected = max([0]+[i for i, cost in enumerate(totals, 1) if cost <= budget])
        matched = fit["matched"]
        require(matched["step"] == selected and matched["budget"] == budget
                and matched["closed_forward_macs"] == (totals[selected-1] if selected else 0),
                "Matched checkpoint did not select the fixed cost prefix")
        if selected < 600:
            require(matched["first_excluded_step"] == selected+1
                    and matched["first_excluded_forward_cost"] == totals[selected]-matched["closed_forward_macs"]
                    and matched["already_paid_forward_macs_at_save"] == totals[selected], "Crossing cost was omitted")
        require(all(row["within_fixed_baseline_budget"] == (cost <= budget) for row, cost in zip(rows, totals)),
                "Budget flags differ")
        require(cumulative == fit["totals"]["generator_actor_forward_macs"]+fit["totals"]["critic_forward_macs"]
                and sum(fit["route_counts"]) == 76800 and 1 <= fit["actual_new_diagnostic_endpoints"] <= 2,
                "Fit cost/path/diagnostic totals differ")
        require(json.loads((folder/"FINAL_DIAGNOSTIC.json").read_text())["metrics"] == fit["final"]
                and json.loads((folder/"MATCHED_DIAGNOSTIC.json").read_text())["metrics"] == fit["matched_metrics"],
                "Endpoint metrics differ")
        closed = json.loads((folder/"MANIFEST.json").read_text())
        require({p.name for p in folder.iterdir()} == set(closed)|{"MANIFEST.json"}
                and not any("FAILED" in name for name in closed), "Incomplete fit inventory")
        require(all(Path(name).name == name and identity(folder/name) == expected for name, expected in closed.items()),
                "Fit manifest bytes differ")
    require(sum(fit["totals"]["generator_actor_forward_macs"]+fit["totals"]["critic_forward_macs"]
                for fit in result["fits"]) <= before["plan"]["maximum_training_forward_macs"],
            "Training forward exceeded the declared bound")
    manifest = json.loads((inner/"MANIFEST.json").read_text())
    actual = {str(p.relative_to(inner)): identity(p) for p in sorted(inner.rglob("*"))
              if p.is_file() and p != inner/"MANIFEST.json"}
    require(actual == manifest and not any("FAILED" in name for name in actual), "Training manifest closure differs")
    require(not any(p.is_symlink() for p in inner.rglob("*")), "Training output link found")
    return dict(result=identity(inner/"RESULT.json"), manifest=identity(inner/"MANIFEST.json"), members=len(actual))


def main():
    parser = argparse.ArgumentParser()
    for name in ("source", "output", "qualification", "qualification-terminal"):
        parser.add_argument("--"+name, type=Path, required=True)
    for name in ("publication", "source-freeze-sha256", "execution-freeze-sha256"):
        parser.add_argument("--"+name, required=True)
    args = parser.parse_args()
    args.source, args.output = args.source.resolve(strict=True), args.output.resolve()
    args.qualification, args.qualification_terminal = args.qualification.resolve(strict=True), args.qualification_terminal.resolve(strict=True)
    require(args.output != args.source and args.source not in args.output.parents and HERE not in args.output.parents,
            "Output must be outside the frozen source/execution directories")
    require(args.output != args.qualification and args.qualification not in args.output.parents
            and args.qualification_terminal.parent not in args.output.parents, "Output overlaps saved qualification")
    args.output.mkdir(parents=True, exist_ok=False)
    start, owner, failed = time.monotonic(), None, False
    record = dict(mode="training", publication=args.publication, started_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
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
                   "--output", str(inner), "--publication", args.publication,
                   "--qualification", str(args.qualification), "--qualification-terminal", str(args.qualification_terminal)]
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
    print(json.dumps(dict(mode="training", passed=not failed, child_returncode=record.get("child_returncode"))), flush=True)
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
