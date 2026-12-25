"""Own one frozen finite CVaR ambiguity child; the caller must retain the real outer exit."""
import argparse, ast, copy, ctypes, decimal, errno, fractions, hashlib, importlib.util
import itertools, json, os, platform, re, shutil, signal, stat, subprocess, sys, time, traceback, unicodedata
from pathlib import Path

HERE = Path(__file__).resolve().parent
NAMES = ("collect.py", "EXECUTION_PROTOCOL.md")
SCIENCE = ("PROTOCOL.md", "finite_ambiguity.py", "check_ambiguity.py")
SCIENCE_IDENTITIES = {'PROTOCOL.md': {'bytes': 6414, 'sha256': '6c2981d756ed451f5d1f2289fe3f56f350e91172107144d2955ae77306170f52'}, 'finite_ambiguity.py': {'bytes': 2287, 'sha256': 'e5b8ecc884d8086bc7cafd9ec1f675836871db42dd012f5c1fa371681c7944b3'}, 'check_ambiguity.py': {'bytes': 15041, 'sha256': 'b0f531879b2945fade6300083b5b821ed085145fae78ec511566c5bd4afc0278'}}
OWNER_SHA = "a242cbb4618a7db9f4fbad0cfe928137ec27b2637024e3e87c1710e8bd7bb372"
LIMITS = {"science_wait_seconds": 60, "leader_wait_seconds": 5, "adopted_wait_seconds": 5,
          "external_term_after_seconds": 90, "external_kill_grace_seconds": 5}


def need(ok, why):
    if not ok:
        raise ValueError(why)


def identity(path):
    need(not path.is_symlink() and stat.S_ISREG(path.lstat().st_mode), "ordinary file: " + str(path))
    data = path.read_bytes()
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def put(path, value):
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n")
        stream.flush()
        os.fsync(stream.fileno())


def closed(root, names):
    need(root.absolute() == root.resolve() and {p.name for p in root.iterdir()} == set(names), "closed directory")
    return {name: identity(root / name) for name in sorted(names)}


def verify(args):
    own = closed(HERE, (*NAMES, "SOURCE_FREEZE.json"))
    need(own["SOURCE_FREEZE.json"]["sha256"] == args.execution_freeze_sha256, "outer freeze SHA")
    freeze = json.loads((HERE / "SOURCE_FREEZE.json").read_text())
    need(set(freeze) == {"schema", "sources", "science_freeze", "owner", "runtime", "plan", "limits"}
         and freeze["schema"] == "hepta.global-cvar-ambiguity.execution-freeze.v1", "outer freeze schema")
    need({n: own[n] for n in NAMES} == freeze["sources"] and freeze["limits"] == LIMITS, "outer source/limits")
    science = closed(args.science, (*SCIENCE, "SOURCE_FREEZE.json"))
    need({n: science[n] for n in SCIENCE} == SCIENCE_IDENTITIES, "reviewed ambiguity scientific source bytes")
    need(science["SOURCE_FREEZE.json"] == freeze["science_freeze"]
         and science["SOURCE_FREEZE.json"]["sha256"] == args.science_freeze_sha256, "science freeze SHA")
    sf = json.loads((args.science / "SOURCE_FREEZE.json").read_text())
    plans = [ast.literal_eval(n.value) for n in ast.parse((args.science / "check_ambiguity.py").read_text()).body
             if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "PLAN" for t in n.targets)]
    need(len(plans) == 1 and plans[0] == freeze["plan"] == sf["plan"], "literal scientific plan")
    need(sf["plan"]["cases"] == 77 and sf["plan"]["checks"] == 464, "fixed finite counts")
    python = {"implementation": sys.implementation.name, "version": sys.version,
              "executable": identity(Path(sys.executable).resolve())}
    need(set(sf) == {"schema", "files", "plan", "python"}
         and sf["schema"] == "hepta.global-cvar-ambiguity.freeze.v1"
         and sf["files"] == {n: science[n] for n in SCIENCE} and sf["python"] == python, "science/source/runtime")
    runtime = freeze["runtime"]
    need(python == runtime["python"] and sys.path == runtime["sys_path"], "fixed Python and import path")
    need(sys.pycache_prefix == runtime["pycache_prefix"] and not Path(sys.pycache_prefix).exists(), "absent cache prefix")
    need(not ({"sitecustomize", "usercustomize"} & set(sys.modules)), "customization absent")
    stdlib = {path: identity(Path(path)) for path in runtime["stdlib"]}
    need(stdlib == runtime["stdlib"], "necessary stdlib file identities")
    for name, module in tuple(sys.modules.items()):
        path = getattr(module, "__file__", None)
        if path and name not in {"__main__", "cvar_owned_process"}:
            need(str(Path(path).resolve()) in stdlib, "unbound Python module: " + name)
    owner = identity(args.owner)
    need(owner == freeze["owner"] and owner == {"bytes": 7343, "sha256": OWNER_SHA}, "approved Owner")
    return freeze, {"outer": own, "science": science, "owner": owner, "python": python, "stdlib": stdlib}


def saved_output(root, args, freeze, before):
    names = ("records.jsonl", "checks.jsonl", "SOURCE_IDENTITIES.json", "RESULT.json", "MANIFEST.json")
    files = closed(root, names)
    manifest = json.loads((root / "MANIFEST.json").read_text())
    need(manifest == {"exclude_self": True, "files": {n: files[n] for n in names if n != "MANIFEST.json"}}, "inner manifest")
    result = json.loads((root / "RESULT.json").read_text())
    plan = freeze["plan"]
    need(result["passed"] is True and result["publication"] == args.publication and result["plan"] == plan
         and result["actual_cases"] == 77 and result["actual_checks"] == 464 and result["groups"] == plan["groups"], "inner result")
    expected = {"files": before["science"], "python": before["python"]}
    need(json.loads((root / "SOURCE_IDENTITIES.json").read_text()) == {"before": expected, "after": expected}, "inner identities")
    cases = [json.loads(line) for line in (root / "records.jsonl").read_text().splitlines()]
    checks = [json.loads(line) for line in (root / "checks.jsonl").read_text().splitlines()]
    need(len(cases) == 77 and len(checks) == 464, "complete saved records")
    groups, per_case, seen = {}, {}, set()
    for index, row in enumerate(cases, 1):
        need(row["case"] == index and row["group"] in plan["groups"], "case order/group")
        groups.setdefault(row["group"], [0, 0])[0] += 1
    for index, row in enumerate(checks, 1):
        key = (row["case"], row["name"])
        need(row["check"] == index and row["passed"] is True and 1 <= row["case"] <= 77 and key not in seen, "check order/pass/name")
        seen.add(key)
        group = cases[row["case"] - 1]["group"]
        groups[group][1] += 1
        per_case[row["case"]] = per_case.get(row["case"], 0) + 1
    need(groups == plan["groups"] and all(per_case.get(row["case"], 0) ==
         plan["groups"][row["group"]][1] // plan["groups"][row["group"]][0] for row in cases), "all planned groups/case checks")
    critic = [row["facts"]["robust_accepted"] for row in cases if row["group"] == "critic_cost"]
    need(len(critic) == 36 and all(type(flag) is bool for flag in critic), "critic admission boolean records")
    admissions = {"accepted": sum(critic), "conservative_rejected": len(critic) - sum(critic)}
    need(admissions == {"accepted": 12, "conservative_rejected": 24}, "all declared critic admissions retained")
    return {"files": files, "result": result, "critic_admission_counts": admissions,
            "scope": "saved structure/bytes only; no independent mathematical recomputation"}


def main():
    parser = argparse.ArgumentParser()
    for key in ("science", "owner", "output"):
        parser.add_argument("--" + key, required=True, type=Path)
    for key in ("science-freeze-sha256", "execution-freeze-sha256", "publication"):
        parser.add_argument("--" + key, required=True)
    args = parser.parse_args()
    need(Path(__file__).absolute() == HERE / "collect.py" and not Path(__file__).is_symlink(), "actual fixed entry")
    need(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode and not sys.flags.optimize, "I/S/B; no O")
    need(re.fullmatch("[0-9a-f]{40}", args.publication), "publication format, not proof")
    output = args.output.absolute()
    need(output == output.resolve() and all(not output.is_relative_to(p) and not p.is_relative_to(output)
         for p in (HERE, args.science.absolute(), args.owner.absolute().parent)), "new output outside protected sources")
    output.mkdir(exist_ok=False)
    journal = (output / "ownership_events.jsonl").open("x", encoding="utf-8")
    start, cpu = time.monotonic(), os.times()
    owner = before = after = child_exit = cleanup = validated = freeze = None
    errors, io_errors, streams, event_count, timed_out = [], [], [], 0, None

    def emit(event):
        nonlocal event_count
        event_count += 1
        try:
            journal.write(json.dumps({"index": event_count, **event}, sort_keys=True, allow_nan=False) + "\n")
            journal.flush()
            os.fsync(journal.fileno())
        except Exception as exc:
            io_errors.append({"stage": "journal", "type": type(exc).__name__, "detail": str(exc)})

    def failure(stage, exc):
        errors.append({"stage": stage, "type": type(exc).__name__, "detail": str(exc), "traceback": traceback.format_exc()})
        emit({"event": "failure", "stage": stage, "type": type(exc).__name__, "detail": str(exc)})

    def interrupted(signum, frame):
        raise InterruptedError("received signal " + str(signum))

    signal.signal(signal.SIGTERM, interrupted)
    try:
        freeze, before = verify(args)
        command = [sys.executable, "-I", "-S", "-B", "-X", "pycache_prefix=" + sys.pycache_prefix,
                   str(args.science / "check_ambiguity.py"), "--output", str(output / "science"), "--publication", args.publication]
        put(output / "START.json", {"command": command, "publication": args.publication, "limits": LIMITS,
            "unix_ns": time.time_ns(), "environment_policy": "inherited; isolated Python ignores PYTHON*; no site or bytecode writes"})
        spec = importlib.util.spec_from_file_location("cvar_owned_process", args.owner)
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module
        spec.loader.exec_module(module)
        owner = module.Owner(emit)
        owner.prepare()
        need(not io_errors, "prelaunch journal durable")
        for name in ("stdout.log", "stderr.log"):
            streams.append((output / name).open("xb"))
        owner.launch(command, *streams)
        need(not io_errors, "launch journal durable")
        timed_out = owner.wait_leader(60)
        need(not timed_out, "scientific wait exceeded 60 seconds")
    except BaseException as exc:
        failure("execute", exc)
    finally:
        if owner is not None and owner.process is not None:
            for stage, operation in (("terminate_owned_group", owner.terminate_group_once), ("actual_popen_wait", owner.reap_leader),
                                     ("final_ECHILD", owner.drain_adopted)):
                try:
                    value = operation()
                    if stage == "actual_popen_wait":
                        child_exit = value
                    elif stage == "final_ECHILD":
                        cleanup = value
                except BaseException as exc:
                    failure(stage, exc)
        for stream in streams:
            try:
                stream.flush()
                os.fsync(stream.fileno())
            except Exception as exc:
                io_errors.append({"stage": "stream_sync", "detail": str(exc)})
            try:
                stream.close()
            except Exception as exc:
                io_errors.append({"stage": "stream_close", "detail": str(exc)})
    try:
        _, after = verify(args)
        need(before is not None and before == after, "source/runtime unchanged")
        need(child_exit == 0 and timed_out is False and cleanup is not None and cleanup["complete"] is True
             and cleanup["final_waitid"] == "ECHILD" and cleanup["observed"] == [], "real zero exit and own child set empty")
        validated = saved_output(output / "science", args, freeze, before)
    except BaseException as exc:
        failure("closure", exc)
    emit({"event": "execution_closed", "actual_child_exit": child_exit, "timed_out": timed_out, "cleanup": cleanup})
    for stage, operation in (("journal_sync", lambda: (journal.flush(), os.fsync(journal.fileno()))), ("journal_close", journal.close)):
        try:
            operation()
        except Exception as exc:
            io_errors.append({"stage": stage, "detail": str(exc)})
    passed = not errors and not io_errors and validated is not None
    final_cpu = os.times()
    put(output / "DRIVER_WAIT.json", {"actual_popen_wait_exit_code": child_exit, "timed_out": timed_out, "cleanup": cleanup})
    result = {"passed": passed, "intended_exit_code": 0 if passed else 1, "publication": args.publication,
              "actual_child_exit": child_exit, "cleanup": cleanup, "timed_out": timed_out, "events": event_count,
              "identity_before": before, "identity_after": after, "errors": errors, "io_errors": io_errors,
              "scientific_output": validated, "wall_to_result_seconds": time.monotonic() - start,
              "cpu_seconds": {"outer_user": final_cpu.user - cpu.user, "outer_system": final_cpu.system - cpu.system,
                  "children_user": final_cpu.children_user - cpu.children_user, "children_system": final_cpu.children_system - cpu.children_system},
              "scope": "Requires caller's real outer exit and complete streams; no absolute all-I/O time guarantee."}
    put(output / "OUTER_RESULT.json", result)
    files = {str(p.relative_to(output)): identity(p) for p in sorted(output.rglob("*")) if p.is_file()}
    put(output / "MANIFEST.json", {"exclude_self": True, "files": files})
    print(json.dumps({"passed": passed, "actual_child_exit": child_exit}), flush=True)
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
