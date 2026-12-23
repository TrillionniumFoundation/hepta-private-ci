"""One bounded, pinned stdlib/Fraction child; real owned wait and final ECHILD."""
import argparse
import ast
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import time


def identity(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError("regular nonlink file required: "+str(path))
    data = path.read_bytes()
    return dict(bytes=len(data), sha256=hashlib.sha256(data).hexdigest())


def require(ok, name):
    if not ok:
        raise AssertionError(name)


def write(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, sort_keys=True, separators=(",", ":"), allow_nan=False)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--science", required=True, type=Path)
    parser.add_argument("--owner", required=True, type=Path)
    parser.add_argument("--freeze", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--publication", required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    started = time.monotonic_ns()
    require(sys.flags.isolated and sys.flags.no_site and not sys.flags.optimize
            and sys.dont_write_bytecode, "run outer with -I -S -B, never -O")
    require("sitecustomize" not in sys.modules and "usercustomize" not in sys.modules, "customize modules")
    freeze_before = identity(args.freeze)
    freeze = json.loads(args.freeze.read_text())
    require(freeze["schema"] == "hepta.prefix-selection.execution-freeze.v1", "execution schema")
    require(re.fullmatch("[0-9a-f]{40}", args.publication) is not None
            and args.publication == freeze["science_publication"], "external publication identity")
    require(identity(Path(__file__).resolve()) == freeze["collector"], "launched collector")
    require(identity(args.owner) == freeze["owner"], "original Owner bytes")
    python = Path(sys.executable).resolve(strict=True)
    require(str(python) == freeze["python"]["path"]
            and identity(python) == freeze["python"]["identity"]
            and sys.version == freeze["python"]["version"], "fixed Python")
    def snapshot():
        collector = identity(Path(__file__).resolve())
        protocol = identity(Path(__file__).resolve().parent/"EXECUTION_PROTOCOL_ZH.md")
        require(collector == freeze["collector"] and protocol == freeze["protocol"], "execution source identities")
        manifest_path = args.science/"STAGE_A_MANIFEST.json"
        require(identity(manifest_path) == freeze["science_manifest"], "fixed candidate manifest")
        manifest = json.loads(manifest_path.read_text())
        require(set(p.name for p in args.science.iterdir()) == set(manifest["files"]) | {"STAGE_A_MANIFEST.json"},
                "closed isolated five-source directory")
        sources = {name: identity(args.science/name) for name in manifest["files"]}
        require(sources == manifest["files"], "all four scientific/document bytes")
        runtime = {name: identity(Path(pin["path"])) for name, pin in freeze["stdlib_files"].items()}
        require(all(runtime[name] == pin["identity"] for name, pin in freeze["stdlib_files"].items()),
                "declared stdlib file identities")
        return dict(collector=collector, protocol=protocol, sources=sources, manifest=identity(manifest_path), stdlib=runtime,
                    python=identity(python), owner=identity(args.owner), freeze=identity(args.freeze))
    before = snapshot()
    source = (args.science/"finite_examples.py").read_bytes()
    require(dict(bytes=len(source), sha256=hashlib.sha256(source).hexdigest())
            == before["sources"]["finite_examples.py"], "actual child source bytes")
    plan_nodes = [n.value for n in ast.parse(source).body if isinstance(n, ast.Assign)
                  and any(isinstance(t, ast.Name) and t.id == "PLAN" for t in n.targets)]
    require(len(plan_nodes) == 1 and ast.literal_eval(plan_nodes[0]) == freeze["plan"], "literal finite plan")
    owner_source = args.owner.read_bytes()
    require(dict(bytes=len(owner_source), sha256=hashlib.sha256(owner_source).hexdigest()) == freeze["owner"],
            "loaded Owner bytes")
    namespace = {"__name__": "pinned_owner", "__file__": str(args.owner)}
    exec(compile(owner_source, str(args.owner), "exec"), namespace)
    command = [str(python), "-I", "-S", "-B", "-c", source.decode(), "--output", str(args.output/"science")]
    write(args.output/"START.json", dict(publication=args.publication, command=command, before=before,
          publication_scope="external publisher receipt; this collector does not query Git"))
    events, log_errors, failures = [], [], []
    journal = (args.output/"events.jsonl").open("x")
    def emit(event):
        row = dict(index=len(events)+1, elapsed_ns=time.monotonic_ns()-started, **event)
        events.append(row)
        try:
            journal.write(json.dumps(row, sort_keys=True)+"\n")
            journal.flush()
            os.fsync(journal.fileno())
        except (OSError, ValueError) as error:
            log_errors.append(dict(type=type(error).__name__, message=str(error)))
    owner, code, timed_out, cleanup = namespace["Owner"](emit), None, False, None
    with (args.output/"stdout.log").open("xb") as stdout, (args.output/"stderr.log").open("xb") as stderr:
        try:
            owner.prepare()
            owner.launch(command, stdout, stderr)
            timed_out = owner.wait_leader(60)
            if timed_out:
                failures.append("science wait reached 60 seconds")
        except BaseException as error:
            failures.append(type(error).__name__+": "+str(error))
        finally:
            if owner.process is not None:
                try:
                    owner.terminate_group_once()
                except BaseException as error:
                    failures.append("group signal "+type(error).__name__+": "+str(error))
                try:
                    code = owner.reap_leader()
                except BaseException as error:
                    failures.append("leader wait "+type(error).__name__+": "+str(error))
                try:
                    cleanup = owner.drain_adopted()
                except BaseException as error:
                    failures.append("adopted drain "+type(error).__name__+": "+str(error))
    write(args.output/"DRIVER_WAIT.json", dict(actual_popen_wait=code, timed_out=timed_out,
          descendant_cleanup=cleanup, failures=failures))
    science_result, after = None, None
    try:
        require(code == 0 and not timed_out and cleanup is not None
                and cleanup["complete"] and cleanup["final_waitid"] == "ECHILD"
                and cleanup["observed"] == [], "real child/cleanup success")
        science = args.output/"science"
        require(set(p.name for p in science.iterdir()) == {"cases.jsonl", "RESULT.json", "MANIFEST.json"},
                "successful science output closure")
        manifest = json.loads((science/"MANIFEST.json").read_text())
        require(set(manifest) == {"cases.jsonl", "RESULT.json"}
                and all(identity(science/name) == pin for name, pin in manifest.items()), "science manifest")
        science_result = json.loads((science/"RESULT.json").read_text())
        require(science_result["passed"] and science_result["plan"] == freeze["plan"]
                and science_result["cases"] == 46 and science_result["checks"] == 260, "science plan complete")
        rows = [json.loads(line) for line in (science/"cases.jsonl").read_text().splitlines()]
        require(len(rows) == 46 and [row["index"] for row in rows] == list(range(1, 47))
                and {kind: sum(r["kind"] == kind for r in rows) for kind in ("partial", "block", "negative", "reservation")}
                == {"partial": 27, "block": 9, "negative": 6, "reservation": 4}, "all finite records")
        after = snapshot()
        require(after == before and identity(args.freeze) == freeze_before, "all identities unchanged")
    except BaseException as error:
        failures.append("verification "+type(error).__name__+": "+str(error))
    emit(dict(event="outer_complete", actual_popen_wait=code, failure_count=len(failures)))
    try:
        journal.close()
    except (OSError, ValueError) as error:
        log_errors.append(dict(type=type(error).__name__, message=str(error)))
    passed = not failures and not log_errors and science_result is not None and after == before
    write(args.output/"RESULT.json", dict(passed=passed, actual_popen_wait=code, timed_out=timed_out,
          descendant_cleanup=cleanup, failures=failures, journal_failures=log_errors,
          source_before=before, source_after=after, science_result=science_result,
          elapsed_ns=time.monotonic_ns()-started, event_count=len(events)))
    write(args.output/"MANIFEST.json", {str(p.relative_to(args.output)): identity(p)
          for p in sorted(args.output.rglob("*")) if p.is_file()})
    print(json.dumps(dict(passed=passed, actual_popen_wait=code, cases=46 if passed else None)))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
