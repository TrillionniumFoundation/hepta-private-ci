"""Qualify the fixed native source, then run one explicitly separate research stage."""
import argparse
import os
from pathlib import Path
import platform
import resource
import signal
import subprocess
import sys
import time
import traceback
from router_support import load, require, save, seal, sha

BASE = "97b111fb99570a0beacf8af9677d5db491fb956c"
NATIVE_BASE = "af4784cdbdc057e9664c48dc3033f961f758d154"
NATIVE_BLOBS = {
    "codex-rs/hepta-neuron/examples/digits_kernel_router.rs": "cbef309262bf73adadce7921612640423bd4286f",
    "codex-rs/hepta-neuron/examples/digits_kernel_router/calibrated_tests.rs": "061c3307e8135582292500ceb17bc9fe898b2398",
}

def run(args):
    repo = Path(__file__).resolve().parents[2]
    root = args.output.resolve()
    root.mkdir(parents=True, exist_ok=False)
    (root/"logs").mkdir()
    started = time.perf_counter()
    commands, status = [], "incomplete"
    env = dict(os.environ, CARGO_TERM_COLOR="never", PYTHONDONTWRITEBYTECODE="1")
    def command(name, argv, cwd=repo, expected_exit=0, reason=None):
        tick = time.perf_counter()
        before = resource.getrusage(resource.RUSAGE_CHILDREN)
        process = None
        code = None
        error = None
        log = root/"logs"/(name+".log")
        try:
            with log.open("xb") as stream:
                process = subprocess.Popen(list(map(str, argv)), cwd=cwd, env=env,
                    stdout=stream, stderr=subprocess.STDOUT, start_new_session=True)
                try:
                    code = process.wait(timeout=1200)
                except subprocess.TimeoutExpired:
                    os.killpg(process.pid, signal.SIGKILL)
                    process.wait()
                    code = 124
        except BaseException:
            error = "".join(traceback.format_exception(*sys.exc_info()))
            raise
        finally:
            if process is not None and process.poll() is None:
                os.killpg(process.pid, signal.SIGKILL)
                process.wait()
            after = resource.getrusage(resource.RUSAGE_CHILDREN)
            record = dict(name=name, argv=list(map(str, argv)), cwd=str(cwd),
                exit_code=code, expected_exit_code=expected_exit, original_exception=error,
                wall_seconds=time.perf_counter()-tick,
                child_cpu_seconds=after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime)
            commands.append(record)
            save(root/"logs"/(name+".json"), record)
            print(__import__("json").dumps(record), flush=True)
        captured = log.read_text(errors="replace")
        print(captured[-6000:], flush=True)
        require(code == expected_exit and (reason is None or reason in captured), "command: "+name)
        return captured
    try:
        source = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo, text=True).strip()
        require(source == os.environ["EXPECTED_SOURCE"], "exact source epoch")
        require(not subprocess.check_output(["git","status","--porcelain"],cwd=repo), "clean source epoch")
        subprocess.run(["git", "merge-base", "--is-ancestor", BASE, source],cwd=repo,check=True)
        for name, blob in NATIVE_BLOBS.items():
            actual = subprocess.check_output(["git","hash-object",name],cwd=repo,text=True).strip()
            require(actual == blob, "formatted native source: "+name)
        paths = subprocess.check_output(["git","ls-files","codex-rs/hepta-neuron",
            "qualification/dense-calibrated-router-20261201",
            "qualification/dense-retention-20261130/run_public_digits.py",
            "codex-rs/Cargo.toml","codex-rs/Cargo.lock","justfile"],cwd=repo,text=True).splitlines()
        save(root/"SOURCE.json",dict(commit=source,
            tree=subprocess.check_output(["git","rev-parse","HEAD^{tree}"],cwd=repo,text=True).strip(),
            files={name:sha((repo/name).read_bytes()) for name in paths},
            formatted_native_base=NATIVE_BASE,platform=platform.platform(),python=sys.version,
            stage=args.stage,authority="DENY_ALL"))
        if args.stage == "development":
            require(args.prior_execution is not None and all(value is None for value in
                (args.selection,args.final_pool,args.publication_commit,args.selected_sha256)), "development-only arguments")
        else:
            require(args.prior_execution is None and all(value is not None for value in
                (args.selection,args.final_pool,args.publication_commit,args.selected_sha256)), "separate final arguments")
        command("calibration-arithmetic-controls",[sys.executable,"-B",Path(__file__).with_name("calibration_controls.py"),"-v"])
        command("synthetic-final-input-controls",[sys.executable,"-B",Path(__file__).with_name("final_controls.py"),"-v"])
        example = command("native-example-controls",["just","test","--locked","-p","codex-hepta-neuron",
            "--example","digits_kernel_router","--retries","0"],repo/"codex-rs")
        require("7 tests run: 7 passed, 0 skipped" in example,"seven original/new native example controls")
        crate = command("native-crate-tests",["just","test","--locked","-p","codex-hepta-neuron",
            "--retries","0"],repo/"codex-rs")
        require("239 tests run: 239 passed, 0 skipped" in crate,"original native crate gate")
        command("release-build",["cargo","build","--locked","--release","-p","codex-hepta-neuron",
            "--example","digits_kernel_router"],repo/"codex-rs")
        target = Path(env.get("CARGO_TARGET_DIR",str(repo/"codex-rs/target")))
        require(target.is_absolute(), "absolute target identity")
        binary = target/"release/examples/digits_kernel_router"
        save(root/"BINARY.json",dict(path=str(binary),sha256=sha(binary.read_bytes()),bytes=binary.stat().st_size))
        for name, mode, threshold, reason in (
            ("original-command-nongrid","predict","-544627","route outside frozen protocol"),
            ("calibrated-command-out-of-range","predict_calibrated","16777217","route outside calibrated protocol")):
            out = root/name
            command(name,[binary,mode,"missing-data","missing-parent","missing-child","missing-router",
                "missing-encoder","full",threshold,"intact",out],expected_exit=1,reason=reason)
            require(not (out/"RESULT.json").exists(),"refused CLI produced a result")
        if args.stage == "development":
            command("native-development-calibration",[sys.executable,"-B",Path(__file__).with_name("calibrate.py"),
                "--router",binary,"--prior-execution",args.prior_execution,
                "--expected-source",source,"--output",root/"development"])
            selected_path = root/"development/SELECTED.json"
            selected = load(selected_path)[0] if selected_path.exists() else None
            outcome = dict(stage=args.stage,selected=None if selected is None else selected["candidate"],
                native_development_confirmed=selected is not None,final_scored=False)
        else:
            command("one-published-final-evaluation",[sys.executable,"-B",Path(__file__).with_name("evaluate_final.py"),
                "--router",binary,"--selection",args.selection,"--final-pool",args.final_pool,
                "--expected-source",source,"--publication-commit",args.publication_commit,
                "--selected-sha256",args.selected_sha256,"--output",root/"final"])
            result,_ = load(root/"final/RESULT.json")
            outcome = dict(stage=args.stage,experiment_completed=result["experiment_completed"],
                primary_gate_passed=result["primary_gate_passed"],final_scored=result["final_scored"],
                final_pool_consumed=result["final_pool_consumed"])
        save(root/"OUTCOME.json",dict(outcome,adoption=False,reward=False))
        command("scoped-fix",["just","fix","-p","codex-hepta-neuron"],repo/"codex-rs")
        command("final-format",["just","fmt","--base",BASE],repo/"codex-rs")
        command("diff-check",["git","diff","--check"])
        require(not subprocess.check_output(["git","status","--porcelain"],cwd=repo),
            "tooling changed source: preserve this epoch; do not transfer its selected identity")
        status = "completed"
    finally:
        error = sys.exc_info()
        preservation = []
        try:
            (root/"FINAL_DIFF.patch").write_bytes(subprocess.check_output(["git","diff","--binary","HEAD"],cwd=repo))
            (root/"INDEX_DIFF.patch").write_bytes(subprocess.check_output(["git","diff","--cached","--binary"],cwd=repo))
            changed = subprocess.check_output(["git","status","--porcelain","-z"],cwd=repo)
            (root/"FINAL_STATUS.bin").write_bytes(changed)
            save(root/"POST_TOOL_NATIVE.json",{name:sha((repo/name).read_bytes()) for name in NATIVE_BLOBS})
            names = set(NATIVE_BLOBS)
            for command_args in (["git","diff","--name-only","-z","HEAD"],
                                 ["git","ls-files","--others","--exclude-standard","-z"]):
                names.update(name.decode() for name in subprocess.check_output(command_args,cwd=repo).split(bytes([0])) if name)
            snapshots, total = {}, 0
            for name in sorted(names):
                relative = Path(name)
                require(not relative.is_absolute() and ".." not in relative.parts,"source snapshot path")
                path = repo/relative
                if path.is_symlink():
                    snapshots[name] = dict(kind="symlink",target=os.readlink(path))
                elif path.is_file():
                    size = path.stat().st_size
                    total += size
                    require(size <= 16*1024*1024 and total <= 64*1024*1024,"source snapshot bound")
                    raw = path.read_bytes()
                    destination = root/"SOURCE_AFTER_TOOLS"/relative
                    destination.parent.mkdir(parents=True,exist_ok=True)
                    destination.write_bytes(raw)
                    snapshots[name] = dict(kind="regular",bytes=len(raw),sha256=sha(raw))
                else:
                    snapshots[name] = dict(kind="deleted-or-nonregular")
            save(root/"SOURCE_SNAPSHOTS.json",snapshots)
        except BaseException:
            preservation.append("".join(traceback.format_exception(*sys.exc_info())))
        save(root/"EXECUTION.json",dict(status=status,commands=commands,stage=args.stage,
            complete_wall_seconds=time.perf_counter()-started,tests_after_fix_or_format=False,
            original_exception=None if error[0] is None else "".join(traceback.format_exception(*error)),
            preservation_errors=preservation,authority="DENY_ALL",
            cost_scope="command CPU/wall include nested synchronous children; never add nested levels"))
        seal(root)
        if preservation and error[0] is None:
            raise RuntimeError("source preservation incomplete")

if __name__ == "__main__":
    def interrupted(signum, frame):
        raise SystemExit(128+signum)
    signal.signal(signal.SIGTERM, interrupted)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage",choices=("development","final"),required=True)
    parser.add_argument("--output",type=Path,required=True)
    for name in ("prior-execution","selection","final-pool"):
        parser.add_argument("--"+name,type=Path)
    for name in ("publication-commit","selected-sha256"):
        parser.add_argument("--"+name)
    run(parser.parse_args())
