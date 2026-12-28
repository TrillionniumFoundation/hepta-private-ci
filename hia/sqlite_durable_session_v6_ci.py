"""Prepare the original V6 source package in the declared producer userland.

This joins the existing validation stages. It does not run a replacement Rust
suite or change the original feature inventory, offline command, or 60s budget.
The V7 CI module is used only for its official crate download and archive I/O.
"""
import argparse
import json
import os
from pathlib import Path
import platform
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import tomllib
import traceback
import uuid

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import qualification_custody as C
import sqlite_durable_session_v6_package as K
import sqlite_durable_session_v6_producer as F
import sqlite_owned_resource_v7_ci as IO

P = F.P
ROOT = "sqlite-durable-session-v6"
ARCHIVE = ROOT + ".tar.gz"
SCHEMA = "codex.hia.sqlite-durable-session-ci.v6"
ENVIRONMENT = "HIA_SQLITE_DURABLE_SESSION_V6_PACKAGE"
TARGET = "x86_64-unknown-linux-gnu"
IMAGE = "docker.io/library/ubuntu@sha256:59ece4bf6b7ecc5850550e13c2703fd252715fa4b0108bddb402651f68274c4c"
DOCKERFILE = "sqlite_durable_session_v6_toolchain.Dockerfile"
STAGES = ("sqlite-v6-official-source", "sqlite-v6-toolchain",
          "sqlite-v6-source-producer", "sqlite-v6-package-admission")


def required(repo):
    path = repo / "codex-rs/utils/hia-native/Cargo.toml"
    if not path.exists():
        return False
    data = tomllib.loads(path.read_text())
    if "sqlite-error-capture" not in data["features"]:
        return False
    C.require(data["features"]["sqlite-error-capture"] == ["hia-native", "dep:libc", "dep:sha2"]
              and all(data["dependencies"][name].get("optional") is True for name in ("libc", "sha2")),
              "V6 feature must retain its original native and optional dependency closure")
    return True


def decode(path, identity=None):
    return P.preparation.decode(P.bound_read(path, identity or P.regular(path)))


def canonical(path):
    C.require(path.is_absolute() and path.resolve(strict=True) == path
              and "," not in str(path), "V6 container role is not canonical or mount-safe")
    return path


def repository(path):
    C.require(path == Path(__file__).resolve().parent.parent,
              "V6 CI repository differs from its executing source")
    canonical(path)
    C.require(sys.platform == "linux" and platform.machine() == "x86_64",
              "original V6 producer requires GNU x86_64")
    return path


def docker():
    path = shutil.which("docker")
    C.require(path is not None, "original V6 producer requires the normal Docker engine")
    return Path(path).resolve(strict=True)


def toolchain(repo, output):
    repository(repo)
    C.require(not output.exists() and not output.is_relative_to(repo),
              "V6 toolchain output must be new and outside source")
    output.mkdir(mode=0o700)
    run = P.Build(output)
    run.report = {"schema": SCHEMA, "status": "running", "commands": [],
                  "base_image": IMAGE, "rust_consumer_qualified": False}
    try:
        original = repo / "hia" / DOCKERFILE
        row = run.remember(original)
        data = P.bound_read(original, row)
        C.require(data.splitlines()[0] == ("FROM " + IMAGE).encode(),
                  "V6 producer base image differs")
        context = output / "context"
        context.mkdir(mode=0o700)
        P.retain(original, context / "Dockerfile", row)
        run.remember(context / "Dockerfile")
        P.put(context / ".dockerignore", b"*\n!Dockerfile\n")
        run.remember(context / ".dockerignore")
        engine = docker()
        run.remember(engine)
        run.command("prepare-official-toolchain", [engine, "build", "--iidfile",
                    output / "image-id.txt", context], timeout=600)
        image = (output / "image-id.txt").read_text().strip()
        C.require(re.fullmatch(r"sha256:[0-9a-f]{64}", image) is not None,
                  "V6 image ID is invalid")
        run.remember(output / "image-id.txt")
        observed = run.command("inspect-official-toolchain", [engine, "image", "inspect", image], timeout=20)
        records = json.loads(P.bound_read(Path(observed["stdout"]["path"]), observed["stdout"]))
        C.require(len(records) == 1 and records[0]["Id"] == image
                  and records[0]["Architecture"] == "amd64" and records[0]["Os"] == "linux",
                  "V6 actual producer image differs")
        run.check_inputs()
        run.report.update(status="prepared", image_id=image, dockerfile=row,
                          image_bytes=records[0]["Size"], input_identities=run.inputs)
    except BaseException as error:
        run.report.update(status="failed", error=repr(error), traceback=traceback.format_exc())
        raise
    finally:
        P.save(output / "toolchain.json", run.report)


def container_argv(engine, name, uid, gid, repo, hepta, crate, output, image):
    argv = [engine, "create", "--name", name, "--label", "hepta.v6.owner=" + name,
            "--network", "none", "--cpus", "2",
            "--memory", "4g", "--user", str(uid) + ":" + str(gid),
            "--env", "PYTHONDONTWRITEBYTECODE=1", "--env", "PATH=/usr/bin:/bin", "--workdir", repo]
    for path, readonly in ((repo, True), (hepta, True), (crate, True), (output.parent, False)):
        argv.extend(("--mount", "type=bind,src=" + str(path) + ",dst=" + str(path)
                     + (",readonly" if readonly else "")))
    argv.extend((image, "/usr/bin/python3", "-I", "-B", repo / "hia/sqlite_durable_session_v6_producer.py",
                 "--hepta-root", hepta, "--sqlite-crate", crate,
                 "--gcc", "/usr/bin/x86_64-linux-gnu-gcc-15",
                 "--ld", "/usr/bin/x86_64-linux-gnu-ld.bfd", "--output", output))
    return list(map(str, argv))


class ContainerCancelled(BaseException):
    def __init__(self, signum):
        super().__init__("V6 producer received signal " + str(signum))
        self.signum = signum


def owned_container(run, engine, name, image, argv, timeout=3600):
    """Reap this exact daemon-side container before finishing a catchable cancellation."""
    journal = run.output / "owned-container.json"
    observed = []
    phase = "preparing"
    child = None
    container_id = None
    streams = []
    failure = None
    cleanup_errors = []
    command = None
    prior = {}
    progress = []
    owner = {"schema": "codex.hia.sqlite-v6-owned-container.v1", "name": name, "image": image,
             "create_argv": list(map(str, argv)), "observed_signals": observed,
             "cleanup_complete": False, "phase": phase}

    def save():
        owner["phase"] = phase
        owner["progress_steps"] = list(progress)
        destination = journal if phase == "retained" else run.output / ("owned-container-step-%03d.json" % len(progress))
        row = P.save(destination, owner)
        if phase != "retained":
            progress.append(row)

    def cancelled(signum, _frame):
        observed.append({"signal": signum, "phase": phase})
        if phase == "waiting":
            raise ContainerCancelled(signum)

    def check_cancelled():
        if observed:
            raise ContainerCancelled(observed[0]["signal"])

    def control(label, arguments, create=False):
        started = time.monotonic()
        row = {"name": label, "argv": list(map(str, arguments)), "cwd": str(run.output),
               "timeout_seconds": 20, "timed_out": False, "returncode": None}
        raw_out, raw_err = b"", b""
        run.report.setdefault("commands" if create else "cleanup_commands", []).append(row)
        try:
            result = subprocess.run(row["argv"], cwd=run.output, stdout=subprocess.PIPE,
                                    stderr=subprocess.PIPE, timeout=20, check=False)
            raw_out, raw_err = result.stdout, result.stderr
            row["returncode"] = result.returncode
        except subprocess.TimeoutExpired as error:
            raw_out, raw_err = error.stdout or b"", error.stderr or b""
            row.update(returncode=None, timed_out=True)
            raise
        finally:
            row.update(elapsed_seconds=time.monotonic() - started,
                       stdout=P.put(run.output / (label + ".stdout"), raw_out),
                       stderr=P.put(run.output / (label + ".stderr"), raw_err))
        C.require(row["returncode"] == 0, "V6 owned container control failed: " + label)
        return raw_out

    def inspect(label):
        identifier = container_id or name
        value = json.loads(control(label, [engine, "inspect", "--type", "container", identifier]))
        C.require(len(value) == 1 and value[0]["Image"] == image
                  and value[0]["Name"] == "/" + name
                  and value[0]["Config"]["Labels"].get("hepta.v6.owner") == name,
                  "V6 daemon-side container does not match its recorded owner")
        if container_id is not None:
            C.require(value[0]["Id"] == container_id, "V6 daemon-side container ID changed")
        return value[0]

    try:
        for signum in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
            prior[signum] = signal.signal(signum, cancelled)
        save()
        check_cancelled()
        # A signal during this bounded control is recorded. No workload is
        # started until its create response and actual ID have been retained.
        raw = control("create-original-v6-source-container", argv, create=True)
        container_id = raw.decode().strip()
        C.require(re.fullmatch(r"[0-9a-f]{64}", container_id) is not None, "invalid V6 created container ID")
        owner["container_id"] = container_id
        phase = "created"
        save()
        check_cancelled()
        created = inspect("inspect-created-owned-container")
        C.require(created["State"]["Status"] == "created" and created["State"]["Pid"] == 0,
                  "V6 container started before its owner admitted it")
        check_cancelled()
        command = {"name": "original-v6-source-producer", "argv": [str(engine), "start", "--attach", container_id],
                   "cwd": str(run.output), "timeout_seconds": timeout, "timed_out": False}
        run.report["commands"].append(command)
        for stream in ("stdout", "stderr"):
            streams.append((stream, (run.output / (command["name"] + "." + stream)).open("xb")))
        phase = "starting"
        save()
        started = time.monotonic()
        child = subprocess.Popen(command["argv"], cwd=run.output, stdout=streams[0][1],
                                 stderr=streams[1][1], start_new_session=True)
        owner["cli_pid"] = child.pid
        phase = "waiting"
        save()
        check_cancelled()
        try:
            command["returncode"] = child.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            command["timed_out"] = True
            raise
        finally:
            command["elapsed_seconds"] = time.monotonic() - started
        phase = "completed-command"
        check_cancelled()
        C.require(command["returncode"] == 0, "original V6 container command failed")
    except BaseException as error:
        failure = error
        owner.update(error=repr(error), traceback=traceback.format_exc())
    finally:
        phase = "cleanup"
        try:
            if container_id is not None:
                state = inspect("inspect-completed-owned-container")
                if state["State"]["Running"]:
                    control("stop-incomplete-owned-container", [engine, "kill", container_id])
                if state["State"]["Status"] == "created":
                    if child is None:
                        owner["never_started"] = True
                    else:
                        # An in-flight start can outlive the attached CLI.
                        # Withdraw this exact ID before accepting quiescence.
                        control("withdraw-pending-owned-container", [engine, "rm", "--force", container_id])
                        remaining = control("verify-withdrawn-owned-container", [engine, "container", "ls",
                            "--all", "--no-trunc", "--filter", "id=" + container_id, "--format", "{{.ID}}"])
                        C.require(remaining.strip() == b"", "V6 withdrawn container still exists")
                        owner["removed_without_terminal_ack"] = True
                else:
                    waited = int(control("reap-completed-owned-container", [engine, "wait", container_id]).decode().strip())
                    state = inspect("inspect-terminal-owned-container")
                    C.require(state["State"]["Status"] == "exited" and state["State"]["Running"] is False
                              and state["State"]["Pid"] == 0 and state["State"]["ExitCode"] == waited,
                              "V6 daemon-side exit acknowledgment differs")
                run.report.update(container_id=container_id, container_state=state["State"])
                owner["container_state"] = state["State"]
            elif owner.get("create_argv") and run.report.get("commands"):
                # The create control has no trustworthy ACK; keep the durable
                # owner record unresolved. It never reached a start command.
                cleanup_errors.append("container create acknowledgment was not observed")
        except BaseException as error:
            cleanup_errors.append(repr(error))
        try:
            if child is not None:
                try:
                    child.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    os.killpg(child.pid, signal.SIGTERM)
                    try:
                        child.wait(timeout=1)
                    except subprocess.TimeoutExpired:
                        os.killpg(child.pid, signal.SIGKILL)
                        child.wait(timeout=2)
                owner["cli_returncode"] = child.returncode
                if command is not None:
                    command["returncode"] = child.returncode
                C.require(not P.group_exists(child.pid), "V6 attached CLI process group remains alive")
        except BaseException as error:
            cleanup_errors.append(repr(error))
        for stream, handle in streams:
            try:
                handle.flush()
                os.fsync(handle.fileno())
                command[stream] = P.regular(Path(handle.name))
            except BaseException as error:
                cleanup_errors.append(repr(error))
            finally:
                handle.close()
        owner.update(cleanup_errors=cleanup_errors, cleanup_complete=not cleanup_errors)
        phase = "retained"
        try:
            save()
            run.report["owned_container"] = P.regular(journal)
            run.report["observed_signals"] = observed
        finally:
            for signum, previous in prior.items():
                signal.signal(signum, previous)
    C.require(not cleanup_errors, "V6 owned container cleanup remains unresolved")
    if failure is not None:
        raise failure
    check_cancelled()
    C.require(run.report["container_state"]["Status"] == "exited"
              and run.report["container_state"]["ExitCode"] == 0
              and run.report["container_state"]["OOMKilled"] is False, "V6 source container exited unsuccessfully")
    run.check_inputs()
    return command


def producer(repo, hepta, crate, prepared_tools, output, execution):
    repository(repo)
    for path in (hepta, crate, prepared_tools):
        canonical(path)
    C.require(not output.exists() and not execution.exists()
              and output.parent == execution.parent and output.parent.is_dir()
              and not output.is_relative_to(repo), "V6 producer outputs overlap or already exist")
    tools = decode(prepared_tools / "toolchain.json")
    C.require(tools["schema"] == SCHEMA and tools["status"] == "prepared"
              and tools["base_image"] == IMAGE, "V6 toolchain did not prepare")
    for path, row in tools["input_identities"].items():
        C.require(P.regular(Path(path)) == row, "V6 prepared toolchain input changed")
    C.require(P.regular(repo / "hia" / DOCKERFILE) == tools["dockerfile"],
              "V6 Dockerfile differs from prepared source")
    # The ordinary compiler preparation supplies a self-contained checkout.
    # Do not silently borrow host-only alternate object stores in the container.
    C.require((hepta / ".git").is_dir() and not (hepta / ".git/objects/info/alternates").exists(),
              "V6 container compiler must have its complete admitted Git metadata")
    execution.mkdir(mode=0o700)
    run = P.Build(execution)
    run.report = {"schema": SCHEMA, "status": "running", "commands": [],
                  "rust_consumer_qualified": False, "image_id": tools["image_id"]}
    engine = docker()
    name = "hepta-v6-" + uuid.uuid4().hex
    run.report.update(container_name=name, producer_uid=os.getuid(), producer_gid=os.getgid())
    try:
        run.remember(prepared_tools / "toolchain.json")
        for path in (repo, hepta, crate, output.parent):
            canonical(path)
        argv = container_argv(engine, name, os.getuid(), os.getgid(), repo, hepta, crate, output, tools["image_id"])
        owned_container(run, engine, name, tools["image_id"], argv, timeout=3600)
        observed = decode(output / "build.json")
        C.require(observed["status"] == "built" and observed["all_inputs_unchanged"] is True
                  and observed["original_policy_methods"] == 3 and observed["original_c34_commands"] == 34
                  and observed["original_pic_commands"] == 3 and observed["rust_consumer_qualified"] is False
                  and observed["v7_used_as_v6"] is False, "V6 original source producer did not complete")
        run.report.update(status="produced", build=P.regular(output / "build.json"))
    except BaseException as error:
        run.report.update(status="failed", error=repr(error), traceback=traceback.format_exc())
        raise
    finally:
        P.save(execution / "execution.json", run.report)


def report(run, name, value):
    data = {"schema": SCHEMA, "stage": name, "status": "passed", "checks": 1,
            "rust_consumer_qualified": False, "production_writer_migrated": False, **value}
    path = run.output / "reports" / (name + ".json")
    row = P.save(path, data)
    run.summary["external_artifact_hashes"][str(path)] = row["sha256"]
    return {"report": str(path), "sha256": row["sha256"], "checks": 1}


def prepare(run, repo, hepta, environment, dependencies, prepared, python):
    repository(repo)
    root = run.output / ROOT
    actual_python = Path(python).resolve(strict=True)
    script = repo / "hia/sqlite_durable_session_v6_ci.py"

    def source_check(_):
        C.require(prepared is not None and prepared["name"] == "native-source-preparation"
                  and prepared["status"] == "passed", "V6 requires this run's original compiler capture")
        preparation = P.regular(run.output / "reports/native-source-preparation.json")
        C.require(prepared["result"]["report"] == preparation["path"]
                  and prepared["result"]["sha256"] == preparation["sha256"], "V6 preparation binding differs")
        root.mkdir(mode=0o700)
        # Reuse only the already admitted official SQLite crate downloader.
        downloaded = IO.download(repo, root / "source")
        contract = decode(repo / "hia/sqlite_durable_session_v6.package_contract.json")
        P.admit_sqlite_lock(repo / "codex-rs/Cargo.lock", contract["sqlite"])
        C.require(downloaded["archive"]["sha256"] == contract["sqlite"]["checksum"],
                  "V6 and current official SQLite source identities differ")
        return report(run, STAGES[0], {"download": downloaded, "native_source_preparation": preparation,
                      "ci_source": P.regular(script), "dockerfile": P.regular(repo / "hia" / DOCKERFILE),
                      "hepta_root": str(hepta), "python": P.regular(actual_python)})

    source = run.stage(STAGES[0], depends=dependencies, check=source_check)
    def toolchain_check(_):
        path = root / "toolchain/toolchain.json"
        value = decode(path)
        C.require(value["schema"] == SCHEMA and value["status"] == "prepared"
                  and value["base_image"] == IMAGE, "V6 toolchain receipt did not prepare")
        return report(run, STAGES[1], {"toolchain": P.regular(path), "source_report": P.regular(
            run.output / "reports" / (STAGES[0] + ".json"))})

    tools = run.stage(STAGES[1], [actual_python, script, "toolchain", "--repository", repo,
                      "--output", root / "toolchain"], cwd=repo, env=environment, depends=(source,),
                      check=toolchain_check)
    crate = (Path(decode(run.output / "reports" / (STAGES[0] + ".json"))["download"]["archive"]["path"])
             if source["status"] == "passed" else root / "unavailable-source")

    def build_check(_):
        path, control = root / "package/build.json", root / "execution/execution.json"
        value, execution = decode(path), decode(control)
        C.require(value["schema"] == F.SCHEMA and value["status"] == "built"
                  and value["all_inputs_unchanged"] is True and execution["schema"] == SCHEMA
                  and execution["status"] == "produced"
                  and execution["build"] == P.regular(path), "V6 original producer receipt differs")
        return report(run, STAGES[2], {"build": P.regular(path), "execution": P.regular(control),
                      "toolchain_report": P.regular(run.output / "reports" / (STAGES[1] + ".json"))})

    built = run.stage(STAGES[2], [actual_python, script, "producer", "--repository", repo,
                      "--hepta-root", hepta, "--sqlite-crate", crate, "--prepared-tools", root / "toolchain",
                      "--output", root / "package", "--execution", root / "execution"],
                      cwd=repo, env=environment, depends=(tools,),
                      check=build_check)

    def admitted_check(_):
        out = root / "admission"
        out.mkdir(mode=0o700)
        bridge, digest = K.admit(root / "package", repo, out, TARGET)
        receipts = list(out.glob("*/cargo-binding.json"))
        C.require(len(receipts) == 1, "V6 live admission receipt inventory differs")
        retained = IO.seal(root, run.output / ARCHIVE)
        value = {"package": str(root / "package"), "bridge": P.regular(bridge),
                 "compiled_bridge_sha256": digest, "binding": P.regular(receipts[0]),
                 "environment": {ENVIRONMENT: str(root / "package")}, **retained,
                 "build_report": P.regular(run.output / "reports" / (STAGES[2] + ".json"))}
        receipt = report(run, STAGES[3], value)
        run.summary["sqlite_durable_session_v6"] = {**value, "report": P.regular(Path(receipt["report"])),
            "rust_consumer_qualified": False, "production_writer_migrated": False}
        run.summary["external_artifact_hashes"][str(run.output / ARCHIVE)] = retained["archive"]["sha256"]
        return receipt

    admitted = run.stage(STAGES[3], depends=(built,), check=admitted_check)
    run.save()
    return admitted, run.summary.get("sqlite_durable_session_v6", {}).get("environment", {})


def read_stage(output, summary, name):
    rows = [row for row in summary["stages"] if row["name"] == name]
    C.require(len(rows) == 1 and rows[0]["status"] == "passed", "V6 prerequisite did not pass: " + name)
    path = output / "reports" / (name + ".json")
    current = P.regular(path)
    original = Path(summary["output_root"]) / "reports" / (name + ".json")
    row = rows[0]
    C.require(row["result"]["report"] == str(original)
              and row["result"]["sha256"] == current["sha256"], "V6 original stage report differs")
    value = decode(path, current)
    C.require(value["schema"] == SCHEMA and value["stage"] == name and value["status"] == "passed"
              and type(value["checks"]) is int and value["checks"] == 1
              and row["result"]["checks"] == value["checks"]
              and value["rust_consumer_qualified"] is False
              and value["production_writer_migrated"] is False, "V6 stage scope differs")
    return row, value, current


def recorded(output, summary):
    _, value, current = read_stage(output, summary, STAGES[3])
    bound = summary["sqlite_durable_session_v6"]
    keys = ("package", "bridge", "compiled_bridge_sha256", "binding", "environment", "archive", "members",
            "all_bytes_modes_read_back", "build_report", "rust_consumer_qualified", "production_writer_migrated")
    C.require({key: bound[key] for key in keys} == {key: value[key] for key in keys}
              and IO.same_content(bound["report"], current, mode=False), "V6 summary and stage binding differ")
    original = Path(summary["output_root"])
    C.require(bound["package"] == str(original / ROOT / "package")
              and bound["environment"] == {ENVIRONMENT: bound["package"]}
              and bound["report"]["path"] == str(original / "reports" / (STAGES[3] + ".json"))
              and bound["archive"]["path"] == str(original / ARCHIVE)
              and bound["all_bytes_modes_read_back"] is True
              and bound["rust_consumer_qualified"] is False
              and bound["production_writer_migrated"] is False, "V6 live package role or scope differs")
    return bound


def retained_identity(root, origin, row):
    C.require(type(row) is dict and set(row) == {"path", "bytes", "sha256", "mode"},
              "invalid V6 retained identity")
    path = Path(row["path"])
    C.require(path.is_absolute() and path.is_relative_to(origin), "V6 retained identity escapes its role")
    relative = P.relative(path.relative_to(origin).as_posix())
    destination = root / relative
    current = P.regular(destination)
    C.require(IO.same_content(current, row), "V6 retained bytes or mode differ")
    P.bound_read(destination, current)
    return destination


def replay_binding(repo, package, origin, original_repo, binding):
    """Verify the original admission's complete read set without loading a moved image."""
    C.require(binding["schema"] == K.SCHEMA and binding["target"] == TARGET
              and binding["package"] == str(origin) and binding["rust_consumer_qualified"] is False
              and binding["production_writer_migrated"] is False, "V6 original Cargo admission scope differs")
    _, source_rows, manifest = F.sources(repo / "hia/sqlite_durable_session_v6")
    current = {str(repo / "codex-rs/Cargo.lock"), str(repo / "hia/sqlite_durable_session_v6.package_contract.json"),
               str(repo / "hia/sqlite_durable_session_v6/source-manifest.json")}
    current.update(str(repo / "hia" / name) for name in F.HELPERS)
    current.update(str(repo / "hia/sqlite_durable_session_v6" / name) for name in source_rows)
    package_rows = P.inventory(package)
    expected = {str(origin / name) for name in package_rows}
    expected.update(str(original_repo / Path(path).relative_to(repo)) for path in current)
    inputs = binding["input_identities"]
    C.require(binding["input_count"] == len(inputs) and set(inputs) == expected,
              "V6 original admission input inventory is not complete")
    for path, row in inputs.items():
        C.require(row["path"] == path, "V6 original input identity key differs")
        if Path(path).is_relative_to(origin):
            retained_identity(package, origin, row)
        else:
            retained_identity(repo, original_repo, row)
    C.require(binding["source_manifest"]["path"] == str(original_repo / "hia/sqlite_durable_session_v6/source-manifest.json")
              and IO.same_content(manifest, binding["source_manifest"]), "V6 current source manifest differs")
    bridge = retained_identity(package, origin, binding["bridge"])
    C.require(bridge == package / "pic/artifacts/libhepta_sqlite_durable_session.so", "V6 bridge role differs")
    retained_identity(package, origin, binding["artifact_manifest"])
    return bridge


def replay(repo, output, summary):
    """Replay retained source/admission evidence, not a relocated live V6 package."""
    values = {name: read_stage(output, summary, name) for name in STAGES}
    bound = recorded(output, summary)
    original = Path(summary["output_root"])
    original_repo = Path(summary["source_root"])
    source, tools, built = (values[name][1] for name in STAGES[:3])
    for identity, name in ((tools["source_report"], STAGES[0]), (built["toolchain_report"], STAGES[1]),
                           (bound["build_report"], STAGES[2])):
        C.require(identity["path"] == str(original / "reports" / (name + ".json"))
                  and IO.same_content(identity, values[name][2], mode=False), "V6 stage link differs")
    prep = output / "reports/native-source-preparation.json"
    C.require(source["native_source_preparation"]["path"] == str(original / "reports/native-source-preparation.json")
              and IO.same_content(P.regular(prep), source["native_source_preparation"], mode=False),
              "V6 original native preparation differs")
    retained_identity(repo, original_repo, source["ci_source"])
    C.require(source["ci_source"]["path"] == str(original_repo / "hia/sqlite_durable_session_v6_ci.py")
              and source["dockerfile"]["path"] == str(original_repo / "hia" / DOCKERFILE),
              "V6 current CI source role differs")
    retained_identity(repo, original_repo, source["dockerfile"])
    script = original_repo / "hia/sqlite_durable_session_v6_ci.py"
    expected_toolchain = [source["python"]["path"], str(script), "toolchain", "--repository", str(original_repo),
                          "--output", str(original / ROOT / "toolchain")]
    expected_producer = [source["python"]["path"], str(script), "producer", "--repository", str(original_repo),
                         "--hepta-root", source["hepta_root"], "--sqlite-crate", source["download"]["archive"]["path"],
                         "--prepared-tools", str(original / ROOT / "toolchain"),
                         "--output", bound["package"], "--execution", str(original / ROOT / "execution")]
    for name, expected in ((STAGES[1], expected_toolchain), (STAGES[2], expected_producer)):
        C.require(values[name][0]["command"] == expected and values[name][0]["cwd"] == str(original_repo),
                  "V6 original source command or repository role differs")
    current = P.regular(output / ARCHIVE)
    C.require(IO.same_content(current, bound["archive"], mode=False), "V6 transported archive differs")
    with tempfile.TemporaryDirectory(prefix="hia-v6-matrix-") as directory:
        root = Path(directory).resolve()
        IO.verify_archive(output / ARCHIVE, bound["members"], root)
        origin = original / ROOT
        package = root / "package"
        contract = decode(repo / "hia/sqlite_durable_session_v6.package_contract.json")
        sqlite = contract["sqlite"]
        name = sqlite["name"] + "-" + sqlite["version"] + ".crate"
        downloaded = source["download"]
        C.require(downloaded["url"] == "https://static.crates.io/crates/" + sqlite["name"] + "/" + name
                  and downloaded["cargo_cache_used"] is False
                  and downloaded["archive"]["sha256"] == sqlite["checksum"], "V6 original official source differs")
        retained_identity(root, origin, downloaded["archive"])
        build = decode(retained_identity(root, origin, built["build"]))
        execution = decode(retained_identity(root, origin, built["execution"]))
        toolchain_value = decode(retained_identity(root, origin, tools["toolchain"]))
        C.require(toolchain_value["schema"] == SCHEMA and toolchain_value["status"] == "prepared"
                  and toolchain_value["base_image"] == IMAGE
                  and toolchain_value["dockerfile"] == source["dockerfile"]
                  and execution["schema"] == SCHEMA and execution["status"] == "produced"
                  and execution["image_id"] == toolchain_value["image_id"]
                  and execution["build"] == built["build"]
                  and execution["container_state"]["ExitCode"] == 0
                  and execution["container_state"]["Running"] is False
                  and execution["container_state"]["OOMKilled"] is False, "V6 container producer evidence differs")
        C.require([row["name"] for row in toolchain_value["commands"]] ==
                  ["prepare-official-toolchain", "inspect-official-toolchain"], "V6 toolchain command set differs")
        engine = toolchain_value["commands"][0]["argv"][0]
        commands = (
            (toolchain_value["commands"][0], [engine, "build", "--iidfile", str(origin / "toolchain/image-id.txt"),
                                               str(origin / "toolchain/context")], 600, origin / "toolchain"),
            (toolchain_value["commands"][1], [engine, "image", "inspect", toolchain_value["image_id"]],
             20, origin / "toolchain"),
        )
        C.require([row["name"] for row in execution["commands"]] ==
                  ["create-original-v6-source-container", "original-v6-source-producer"],
                  "V6 executed container command set differs")
        expected = container_argv(engine, execution["container_name"], execution["producer_uid"],
                                  execution["producer_gid"], original_repo, Path(source["hepta_root"]),
                                  Path(downloaded["archive"]["path"]), origin / "package", toolchain_value["image_id"])
        commands += ((execution["commands"][0], expected, 20, origin / "execution"),
                     (execution["commands"][1], [engine, "start", "--attach", execution["container_id"]],
                      3600, origin / "execution"))
        owner = decode(retained_identity(root, origin, execution["owned_container"]))
        C.require(owner["schema"] == "codex.hia.sqlite-v6-owned-container.v1"
                  and owner["phase"] == "retained" and owner["cleanup_complete"] is True
                  and owner["cleanup_errors"] == [] and owner["observed_signals"] == execution["observed_signals"] == []
                  and owner["container_id"] == execution["container_id"]
                  and owner["name"] == execution["container_name"] and owner["image"] == execution["image_id"]
                  and owner["create_argv"] == expected and owner["cli_returncode"] == 0
                  and owner["container_state"] == execution["container_state"]
                  and owner["container_state"]["Status"] == "exited"
                  and owner["container_state"]["Pid"] == 0, "V6 owned container acknowledgment is incomplete")
        controls = execution["cleanup_commands"]
        identifier = execution["container_id"]
        C.require(re.fullmatch(r"[0-9a-f]{64}", identifier) is not None, "V6 container ID differs")
        expected_controls = [
            ("inspect-created-owned-container", [engine, "inspect", "--type", "container", identifier]),
            ("inspect-completed-owned-container", [engine, "inspect", "--type", "container", identifier]),
            ("reap-completed-owned-container", [engine, "wait", identifier]),
            ("inspect-terminal-owned-container", [engine, "inspect", "--type", "container", identifier]),
        ]
        C.require(len(controls) == len(expected_controls), "V6 owned cleanup control inventory differs")
        for row, (label, args) in zip(controls, expected_controls):
            C.require(row["name"] == label, "V6 owned cleanup control order differs")
            commands += ((row, args, 20, origin / "execution"),)
        for row, argv, timeout, cwd in commands:
            C.require(row["returncode"] == 0 and row["timed_out"] is False
                      and row["argv"] == argv and row["timeout_seconds"] == timeout and row["cwd"] == str(cwd),
                      "V6 container command, isolation, role or budget differs")
            for stream in ("stdout", "stderr"):
                retained_identity(root, origin, row[stream])
        C.require(P.bound_read(root / "toolchain/context/Dockerfile", P.regular(root / "toolchain/context/Dockerfile"))
                  == P.bound_read(repo / "hia" / DOCKERFILE, P.regular(repo / "hia" / DOCKERFILE)),
                  "V6 executed Dockerfile differs from current source")
        C.require(build["schema"] == F.SCHEMA and build["status"] == "built"
                  and build["all_inputs_unchanged"] is True and build["output"] == str(origin / "package")
                  and build["repository"] == str(original_repo) and build["compiler_root"] == source["hepta_root"]
                  and build["rust_consumer_qualified"] is False and build["production_writer_migrated"] is False
                  and build["v7_used_as_v6"] is False, "V6 original build scope differs")
        reader = K.K.Admission(package)
        reader.seal(build["pretest_seal"], origin / "package")
        reader.seal(build["completion_seal"], origin / "package")
        completed = reader.decode(package / "completed-build-observation.json")
        C.require({key: value for key, value in build.items() if key != "completion_seal"} == completed,
                  "V6 completed build observation differs")
        binding_path = retained_identity(root, origin, bound["binding"])
        C.require(binding_path.is_relative_to(root / "admission"), "V6 binding escaped admission output")
        binding = decode(binding_path)
        bridge = replay_binding(repo, package, origin / "package", original_repo, binding)
        C.require(binding["bridge"] == bound["bridge"]
                  and binding["bridge"]["sha256"] == bound["compiled_bridge_sha256"], "V6 compile pin differs")
        C.require(decode(package / "original-c34/bridge-gate-result.json") == contract["original_c34_result"],
                  "V6 original C controls differ")
        F.original_commands(package / "original-c34", 34)
        F.original_commands(package / "pic", 3)
        declared = F.declared_commands(origin / "package", *(Path(build["host_tools"][key]["path"])
                                                             for key in ("gcc", "ld", "python")), contract)
        C.require([row["name"] for row in build["commands"]] == list(declared), "V6 original build command set differs")
        for row in build["commands"]:
            timeout, argv = declared[row["name"]]
            C.require(row["returncode"] == 0 and row["timed_out"] is False
                      and row["timeout_seconds"] == timeout and row["argv"] == list(map(str, argv))
                      and row["cwd"] == str(origin / "package"), "V6 original build command or budget differs")
        C.require(F.inspect_bridge(bridge, package / "original-layout", contract) == build["elf"],
                  "V6 retained shared-image ABI differs")
        reader.unchanged()
    return {"recorded_source_admission_verified": True, "relocated_live_package_admitted": False,
            "rust_consumer_qualified": False, "production_writer_migrated": False}


def recheck(output, summary):
    bound = recorded(output, summary)
    C.require(Path(summary["output_root"]) == output, "V6 live output moved")
    C.require(P.regular(output / ARCHIVE) == bound["archive"]
              and IO.contents(output / ROOT) == bound["members"], "V6 source package changed")
    IO.verify_archive(output / ARCHIVE, bound["members"])
    C.require(P.regular(Path(bound["binding"]["path"])) == bound["binding"],
              "V6 Cargo admission receipt changed")
    binding = decode(Path(bound["binding"]["path"]), bound["binding"])
    for path, row in binding["input_identities"].items():
        C.require(P.regular(Path(path)) == row, "V6 live admitted input changed")
    return {"source_provider_unchanged": True, "rust_consumer_qualified": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("toolchain", "producer"))
    for name in ("repository", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    for name in ("hepta-root", "sqlite-crate", "prepared-tools", "execution"):
        parser.add_argument("--" + name, type=Path)
    args = parser.parse_args()
    if args.command == "toolchain":
        toolchain(args.repository, args.output)
    else:
        C.require(all(getattr(args, name) is not None for name in
                      ("hepta_root", "sqlite_crate", "prepared_tools", "execution")),
                  "V6 producer roles are incomplete")
        producer(args.repository, args.hepta_root, args.sqlite_crate,
                 args.prepared_tools, args.output, args.execution)


if __name__ == "__main__":
    try:
        main()
    except ContainerCancelled as error:
        raise SystemExit(128 + error.signum) from error
