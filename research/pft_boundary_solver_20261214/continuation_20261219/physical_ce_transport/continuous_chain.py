"""One root-invoked create/bind/finalize/first-run chain; never retry unknown work."""

import argparse
import contextlib
import errno
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import stat
import sys
import time
import types

STARTED = time.monotonic()
CPU_STARTED = time.process_time()
CHILDREN_STARTED = resource.getrusage(resource.RUSAGE_CHILDREN)
STATIC_FILES = {
    "continuous_chain.py", "finalize_registration.py", "CHAIN_PROTOCOL.json",
    "PROTOCOL.template.json", "supervise.py", "verified_entry.py", "v7_history.py",
    "history_v6/PROTOCOL.json", "history_v6/SCIENCE_PROTOCOL.json",
    "history_v6/RETIREMENT_MANIFEST.json"}
DEPENDENCY_CODE = (
    "import json,numpy,scipy; print(json.dumps({"
    "'numpy':numpy.__version__,'scipy':scipy.__version__,"
    "'float64_nmant':int(numpy.finfo(numpy.float64).nmant),"
    "'longdouble_nmant':int(numpy.finfo(numpy.longdouble).nmant),"
    "'model_or_training_loaded':False},sort_keys=True))")


def checked_bytes(path, limit):
    path = Path(path)
    if (not path.is_absolute() or ".." in path.parts
            or any(p.is_symlink() for p in (path, *path.parents))):
        raise ValueError("unsafe_static_source_path")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        first = os.fstat(fd)
        if not stat.S_ISREG(first.st_mode) or first.st_size > limit:
            raise ValueError("static_source_extent")
        with os.fdopen(fd, "rb", closefd=False) as stream:
            raw = stream.read(limit + 1)
        last, current = os.fstat(fd), path.stat()
        identity = lambda x: (x.st_dev, x.st_ino, x.st_size, x.st_mtime_ns, x.st_ctime_ns)
        if len(raw) > limit or identity(first) != identity(last) or identity(first) != identity(current):
            raise ValueError("static_source_changed_during_read")
        return raw
    finally:
        os.close(fd)


def load_static(root, expected):
    raw = checked_bytes(root / "TRANSPORT_STATIC_FREEZE.json", 32768)
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError("static_manifest_hash_mismatch")
    manifest = json.loads(raw)
    if (manifest.get("schema") != "pft.physical-ce.continuous-static-freeze.v1"
            or set(manifest.get("files", {})) != STATIC_FILES):
        raise ValueError("static_manifest_member_set")
    sources = {}
    for name, digest in manifest["files"].items():
        value = checked_bytes(root / name, 262144)
        if hashlib.sha256(value).hexdigest() != digest:
            raise ValueError("static_member_hash_mismatch")
        sources[name] = value
    # No non-stdlib module is compiled until every static member is admitted.
    modules = []
    for name in ("supervise.py", "finalize_registration.py"):
        module = types.ModuleType("_pft_continuous_" + name[:-3])
        module.__file__ = str(root / name)
        exec(compile(sources[name], module.__file__, "exec"), module.__dict__)
        modules.append(module)
    core, finalizer = modules
    return core, finalizer, raw, manifest, sources


class BoundedText:
    def __init__(self, file, maximum=65536):
        self.file, self.maximum, self.bytes = file, maximum, 0

    def write(self, value):
        raw = value.encode("utf-8")
        if self.bytes + len(raw) > self.maximum:
            raise ValueError("science_entry_output_limit")
        self.file.write(raw)
        self.bytes += len(raw)
        return len(value)

    def flush(self):
        self.file.flush()
        os.fsync(self.file.fileno())


class Chain:
    def __init__(self, core, finalizer, source_root, static_raw, static_sha,
                 config, template, runner_factory=None):
        self.core, self.finalizer = core, finalizer
        self.source_root, self.static_raw, self.static_sha = source_root, static_raw, static_sha
        self.config, self.template = config, template
        self.root = core.safe_path(config["root"])
        self.started, self.cpu_started = STARTED, CPU_STARTED
        self.deadline = STARTED + config["overall_wall_seconds"]
        self.root.mkdir(mode=0o700, parents=False, exist_ok=False)
        core.write_new(self.root / "STARTED.json", core.canonical({
            "schema": "pft.physical-ce.continuous-start.v1", "pid": os.getpid(),
            "argv": sys.argv, "unix_seconds": time.time(), "static_sha256": static_sha,
            "provision_key": config["provision_key"], "provider_commands_started": 0}))
        self.ledger = core.Ledger(self.root, self.started, self.cpu_started)
        factory = runner_factory or core.CommandRunner
        self.runner = factory(self.root, self.ledger, template["bounds"], self.deadline)
        self.management_intents, self.management_results = [], []
        self.identity = {"provision_key": config["provision_key"]}
        self.history, self.registration, self.created = None, None, None
        self.deployment = None
        self.deployment_request = (None, None)

    def source_check(self):
        self.core.require_running()
        self.core.need(time.monotonic() + self.template["bounds"]["cleanup_reserve_seconds"]
                       < self.deadline, "chain_deadline")
        return self.finalizer.verify_static_sources(self.core, self.source_root,
                                                    self.static_raw, self.static_sha)

    def runtime_sources(self):
        core, cfg, protocol = self.core, self.config, self.template
        result = {}
        for name, spec in cfg["runtime_bootstrap"].items():
            item = core.file_record(Path(spec["path"]), 134217728 if name == "interpreter" else 262144)
            core.need(item["sha256"] == spec["sha256"], "chain_bootstrap_changed")
            result[name] = item
        map_spec = cfg["release_map"]
        raw = core.regular_bytes(Path(map_spec["path"]), 262144)
        core.need(len(raw) == map_spec["size"] and core.sha(raw) == map_spec["sha256"],
                  "chain_release_map_changed")
        control = cfg["manage_control"]
        core.need(core.parse_json(raw).get("control") == control, "chain_control_map_changed")
        for name, digest in control["files"].items():
            item = core.file_record(Path(control["directory"]) / name, 262144)
            core.need(item["sha256"] == digest, "chain_manage_source_changed")
            result["control/" + name] = item
        sdk_python = Path(control["python"]).resolve(strict=True)
        core.need(str(sdk_python) == cfg["runtime_bootstrap"]["interpreter"]["path"]
                  and core.file_record(sdk_python, 134217728)["sha256"] == control["python_sha256"],
                  "chain_sdk_interpreter_changed")
        for spec in cfg["sdk_sources"]:
            item = core.file_record(Path(spec["path"]), 262144)
            core.need(item["bytes"] == spec["size"] and item["sha256"] == spec["sha256"],
                      "chain_sdk_source_changed")
            result["sdk/" + Path(spec["path"]).name] = item
        for name, digest in protocol["runtime_source_sha256"].items():
            if name == "release_dispatcher.py":
                continue
            item = core.file_record(Path(protocol["runtime_release_root"]) / name, 262144)
            core.need(item["sha256"] == digest, "chain_job_source_changed")
            result["job/" + name] = item
        result["release_map"] = {"path": map_spec["path"], "bytes": len(raw), "sha256": core.sha(raw)}
        return result

    def plan(self, argv, runtime):
        core = self.core
        dispatcher = runtime["dispatcher"]
        raw = core.regular_bytes(Path(dispatcher["path"]), 262144)
        core.need(core.sha(raw) == dispatcher["sha256"], "chain_dispatcher_changed_before_import")
        module = types.ModuleType("_pft_continuous_dispatcher")
        module.__file__ = dispatcher["path"]
        sys.modules[module.__name__] = module
        try:
            exec(compile(raw, module.__file__, "exec"), module.__dict__)
            plan = module.make_plan(argv[1:])
            control = self.config["manage_control"]
            expected = [control["python"], "-I", "-B", "-X", "pycache_prefix=/dev/null",
                        str(Path(control["directory"]) / "account_launcher.py"), *argv[1:]]
            core.need(list(plan.command) == expected and plan.release == control["label"]
                      and plan.reason == "current_manage_control"
                      and os.environ.get("HOME") == plan.home, "chain_management_plan_changed")
            return {"logical_argv": argv, "planned_argv": list(plan.command),
                    "release": plan.release, "reason": plan.reason, "provider_execution": False}
        finally:
            sys.modules.pop(module.__name__, None)

    def account_and_absence(self):
        core, cfg = self.core, self.config
        raw = core.regular_bytes(Path(cfg["account_config_path"]), 32768)
        entry = core.parse_json(raw)["accounts"][cfg["account_alias"]]
        core.need(core.sha(entry["email"].casefold().encode()) == self.history["cpu_v2_account_sha256"]
                  and entry["state_dir"] == cfg["account_state_directory"],
                  "chain_account_state_changed")
        state = core.safe_path(entry["state_dir"])
        digest = core.sha(cfg["provision_key"].encode())
        paths = [state / "bootstrap" / "provisioning" / (digest + ".json"),
                 state / "profiles" / (digest + ".json")]
        proofs = []
        for path in paths:
            core.safe_path(path)
            fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
            try:
                info = os.fstat(fd)
                core.need(stat.S_ISDIR(info.st_mode) and info.st_uid == os.geteuid()
                          and info.st_mode & 0o777 == 0o700, "provision_parent_not_private_owned")
                try:
                    os.stat(path.name, dir_fd=fd, follow_symlinks=False)
                except FileNotFoundError as exc:
                    core.need(exc.errno == errno.ENOENT, "provision_absence_errno_unexpected")
                else:
                    raise core.Stopped("new_provision_or_profile_not_absent")
                current = path.parent.stat()
                core.need((info.st_dev, info.st_ino, info.st_uid, info.st_mode)
                          == (current.st_dev, current.st_ino, current.st_uid, current.st_mode),
                          "provision_parent_changed_during_absence_check")
                proofs.append({"path": str(path), "observed_errno": "ENOENT",
                    "parent_device": info.st_dev, "parent_inode": info.st_ino,
                    "parent_uid": info.st_uid, "parent_mode": oct(info.st_mode & 0o777)})
            finally:
                os.close(fd)
        return {"account_config_sha256": core.sha(raw), "account_alias": cfg["account_alias"],
                "state_directory": str(state), "new_key": cfg["provision_key"],
                "journal_and_profile_absent": True, "credential_contents_read": False,
                "absence_proofs": proofs, "bootstrap_lock_held_by_preflight": False,
                "scope": "Observed local ENOENT under fixed private parents; not an assertion about all cloud assignments. "
                    "The installed Manager.create separately checks its journal under bootstrap.lock; an existing key is reconciled without allocation."}

    def preflight(self):
        core, cfg, template = self.core, self.config, self.template
        manifest = self.source_check()
        core.need(cfg["schema"] == "pft.physical-ce.continuous-chain.v1"
                  and str(self.source_root) == cfg["source_root"] == str(core.HERE)
                  and cfg["provision_key"] == template["provision_key"] == "pft-ce-ray-53fa14228509-cloud-v3"
                  and cfg["run_id"] == template["registered_run_id"] == "pft-phys-twoowners-53fa-v7"
                  and cfg["scientific_output"] == template["registered_output"]
                  and cfg["root"] == template["chain_registration"]["root"]
                  and cfg["scientific_freeze_sha256"] == core.SCIENCE_SHA == template["scientific_freeze_sha256"],
                  "chain_registration_mismatch")
        cli, key = [template["colab_cli"], template["account_alias"]], template["provision_key"]
        expected_argv = {
            "create": cli + ["manage", "create", "--key", key, "--kind", "cpu", "--accelerator",
                             "NONE", "--shape", "standard", "--resource-profile", "legacy-600s-32m-v1"],
            "bind": cli + ["--provision-key", key, "manage", "bind", "--key", key]}
        core.need(cfg["management_argv"] == expected_argv
                  and cfg["account_alias"] == template["account_alias"]
                  and cfg["runtime_bootstrap"] == template["runtime_bootstrap"]
                  and template["local_python"] == cfg["runtime_bootstrap"]["interpreter"]["path"]
                  and cfg["management_limits"] == {"wall_seconds": 120,
                      "address_space_bytes": 2147483648, "cpu_seconds": 120}
                  and cfg["overall_wall_seconds"] == 2100 and cfg["dependency_wall_seconds"] == 60,
                  "chain_command_or_limit_registration")
        core.need(template["registered_cpu"]["create"]["path"] == str(self.root / "CREATE_RESULT.json")
                  and template["registered_cpu"]["bind"]["path"] == str(self.root / "BIND_RESULT.json")
                  and template["chain_registration"]["record_path"] == str(self.root / "REGISTRATION.json"),
                  "chain_receipt_paths_changed")
        for path in (Path(cfg["scientific_output"]), self.source_root / "PROTOCOL.json",
                     self.source_root / "TRANSPORT_SOURCE_FREEZE.json",
                     Path(template["chain_registration"]["record_path"]),
                     *(Path(template["registered_cpu"][name]["path"]) for name in ("create", "bind"))):
            core.safe_path(path)
            core.need(not path.exists() and not path.is_symlink(), "chain_target_already_exists")
        self.history = core.load_registration_history(template, manifest["files"]["v7_history.py"])
        science_root = core.safe_path(cfg["science_root"])
        science = core.verify_manifest(science_root, core.SCIENCE_SHA, "SOURCE_FREEZE.json",
                                      core.SCIENCE_FILES, "pft.physical-ce.source-freeze.v1")
        owner = core.verify_science_owner_registration(core.regular_bytes(science_root / "PROTOCOL.json", 262144),
                                                       science["files"]["PROTOCOL.json"], template)
        training = core.file_record(Path(template["training_path"]), 9389444)
        core.need(training["bytes"] == 9389444 and training["sha256"] == template["training_sha256"],
                  "chain_training_identity")
        runtime = self.runtime_sources()
        plans = {name: self.plan(argv, runtime) for name, argv in cfg["management_argv"].items()}
        account = self.account_and_absence()
        limits = cfg["management_limits"]
        dependencies, receipt = self.runner.run("dependency_preflight",
            [template["local_python"], "-I", "-B", "-c", DEPENDENCY_CODE],
            {"model_or_training_loaded": False}, cfg["dependency_wall_seconds"],
            limits["address_space_bytes"], cfg["dependency_wall_seconds"])
        core.need(dependencies.get("model_or_training_loaded") is False
                  and type(dependencies.get("longdouble_nmant")) is int
                  and type(dependencies.get("float64_nmant")) is int
                  and dependencies["longdouble_nmant"] > dependencies["float64_nmant"],
                  "required_numerical_dependencies_unqualified")
        self.source_check()
        core.need(self.runtime_sources() == runtime and self.account_and_absence() == account,
                  "preflight_environment_changed")
        result = {"schema": "pft.physical-ce.continuous-preflight.v1",
            "static_sha256": self.static_sha, "historical_v6": self.history["v6"],
            "historical_cpu_v2": self.history["cpu_v2"], "owner_registration": owner,
            "training_identity": training, "runtime_sources": runtime, "plans": plans,
            "account_absence": account, "dependencies": dependencies,
            "dependency_command_cost": receipt["cost"], "provider_commands_started": 0}
        core.write_new(self.root / "PREFLIGHT.json", core.canonical(result))
        self.ledger.event("preflight_complete", result)
        return result

    def management(self, name):
        core, cfg = self.core, self.config
        expected = [] if name == "create" else ["create"]
        core.need(name in ("create", "bind") and self.management_intents == expected
                  and (name == "create" or self.created is not None),
                  "unregistered_management_sequence")
        self.source_check()
        runtime = self.runtime_sources()
        argv = cfg["management_argv"][name]
        plan = self.plan(argv, runtime)
        if name == "create":
            self.account_and_absence()
        self.management_intents.append(name)
        self.ledger.event("management_original_intent", {"stage": name, "argv": argv,
            "provision_key": cfg["provision_key"], "plan": plan,
            "automatic_retry": False, "unix_seconds": time.time()})
        receipt = None
        try:
            limits = cfg["management_limits"]
            value, receipt = self.runner.run("manage_" + name, argv,
                {"provision_key": cfg["provision_key"], "plan": plan,
                 "runtime_sources": runtime}, limits["wall_seconds"],
                limits["address_space_bytes"], limits["cpu_seconds"])
        finally:
            last = receipt or self.runner.last_receipt
            if last is not None and last.get("stage") == "manage_" + name:
                stdout = core.regular_bytes(Path(last["stdout"]["path"]), 1048576)
                stderr = core.regular_bytes(Path(last["stderr"]["path"]), 1048576)
                # Raw streams are already retained even when UTF-8/JSON is bad.
                outer = {"argv": argv, "returncode": last["returncode"],
                    "stdout": stdout.decode("utf-8"), "stderr": stderr.decode("utf-8"),
                    "timeout": last["reason"] == "timeout",
                    "wall_seconds": last["cost"]["wall_seconds"],
                    "scientific_execution_requested": False,
                    "automatic_retry": False, "command_receipt": {
                        "path": str(Path(last["cwd"]) / "RECEIPT.json"),
                        "sha256": core.sha(core.canonical(last))}}
                raw = core.canonical(outer)
                core.need(len(raw) <= 32768, "management_result_extent")
                core.write_new(Path(self.template["registered_cpu"][name]["path"]), raw)
                self.management_results.append({"stage": name, "sha256": core.sha(raw),
                                                "bytes": len(raw), "returncode": last["returncode"]})
        self.source_check()
        core.need(self.runtime_sources() == runtime, "runtime_changed_during_management")
        raw = core.regular_bytes(Path(self.template["registered_cpu"][name]["path"]), 32768)
        outer = core.parse_json(raw)
        if name == "create":
            self.created = self.finalizer.verify_create(core, self.template, outer, self.history)
            self.identity.update(endpoint=self.created["endpoint"],
                                 client_session_id=self.created["client_session_id"])
        else:
            create_raw = core.regular_bytes(Path(self.template["registered_cpu"]["create"]["path"]), 32768)
            _, _, admission = self.finalizer.make_protocol(core,
                core.regular_bytes(self.source_root / "PROTOCOL.template.json", 32768),
                create_raw, raw, self.history)
            self.identity.update(admission["binding"])
        self.ledger.event("management_completed", {"stage": name, "identity": self.identity,
            "source_result_sha256": core.sha(raw), "source_result_bytes": len(raw)})
        return value

    def handoff(self):
        core = self.core
        self.source_check()
        core.need(self.management_intents == ["create", "bind"], "management_pair_incomplete")
        start, cpu = time.monotonic(), time.process_time()
        self.registration = self.finalizer.finalize(core, self.source_root,
            self.static_raw, self.static_sha, self.history)
        registration, protocol = self.finalizer.verify_finalized(core, self.source_root,
            self.static_raw, self.static_sha, self.history)
        self.ledger.event("registration_frozen", {"registration": registration,
            "wall_seconds": time.monotonic() - start, "cpu_seconds": time.process_time() - cpu,
            "same_supervisor_module_object": True})
        core.require_running()
        args = ["--science-root", self.config["science_root"],
            "--out", protocol["registered_output"], "--run-id", protocol["registered_run_id"],
            "--transport-freeze-sha256", registration["transport_freeze_sha256"]]
        if self.deployment is not None:
            args += ["--initial-deployment-receipt", self.deployment["path"],
                     "--initial-deployment-sha256", self.deployment["sha256"]]
        clock = {"science_started": time.monotonic(), "science_cpu_started": time.process_time(),
                 "chain_deadline": self.deadline}
        self.ledger.event("science_handoff_intent", {"argv": [str(self.source_root / "supervise.py"), *args],
            "same_process_pid": os.getpid(), "clock": clock, "nested_supervisor_process": False,
            "registration_sha256": core.sha(core.canonical(registration))})
        saved_argv = sys.argv
        try:
            sys.argv = [str(self.source_root / "supervise.py"), *args]
            with (self.root / "SCIENCE_ENTRY_STDOUT.bin").open("xb") as out, \
                    (self.root / "SCIENCE_ENTRY_STDERR.bin").open("xb") as err:
                stdout, stderr = BoundedText(out), BoundedText(err)
                try:
                    with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                        # Same module and signal flags; each command owns its original group.
                        status = core.main(args, chain_clock=clock)
                finally:
                    stdout.flush()
                    stderr.flush()
        finally:
            sys.argv = saved_argv
        self.ledger.event("science_handoff_returned", {"returncode": status,
            "elapsed_wall_seconds": time.monotonic() - clock["science_started"],
            "pending_signal": core.PENDING_SIGNAL})
        core.need(status == 0, "scientific_transport_stopped")
        result_path = Path(protocol["registered_output"]) / "COMPLETED.json"
        raw = core.regular_bytes(result_path, 4194304)
        result = core.parse_json(raw)
        core.need(result.get("status") == "completed"
                  and result.get("run_id") == protocol["registered_run_id"]
                  and result.get("transport_freeze_sha256") == registration["transport_freeze_sha256"]
                  and result.get("science_freeze_sha256") == core.SCIENCE_SHA
                  and result.get("cost", {}).get("known_successful_cloud_jobs", 0) > 0,
                  "scientific_completion_not_proven")
        self.finalizer.verify_finalized(core, self.source_root, self.static_raw, self.static_sha, self.history)
        return {"path": str(result_path), "bytes": len(raw), "sha256": core.sha(raw)}

    def totals(self):
        child = resource.getrusage(resource.RUSAGE_CHILDREN)
        return {"chain_wall_seconds": time.monotonic() - self.started,
            "chain_self_cpu_seconds": time.process_time() - self.cpu_started,
            "chain_reaped_children_cpu_seconds": child.ru_utime + child.ru_stime
                - CHILDREN_STARTED.ru_utime - CHILDREN_STARTED.ru_stime,
            "preflight_and_management_commands": len(self.runner.receipts),
            "management_command_intents": list(self.management_intents),
            "management_results": list(self.management_results),
            "sum_preflight_management_command_wall_seconds": sum(x["cost"]["wall_seconds"] for x in self.runner.receipts),
            "scientific_cost_remains_in_separate_transport_result": True,
            "overlapping_intervals_summed": False, "initial_deployment": self.deployment,
            "pty_and_provider_network_costs_not_fully_measured": True}

    def attach_deployment(self):
        path, digest = self.deployment_request
        if path is None and digest is None:
            return
        core = self.core
        core.need(path and digest, "deployment_pin_pair_required")
        raw = core.regular_bytes(Path(path), 4194304)
        core.need(core.sha(raw) == core.pin(digest), "chain_deployment_hash_changed")
        core.parse_json(raw)
        target = self.root / "INITIAL_DEPLOYMENT.json"
        core.write_new(target, raw)
        self.deployment = {"path": str(target), "bytes": len(raw), "sha256": core.sha(raw),
                           "totals_not_automatically_combined": True}
        self.ledger.event("initial_deployment_attached", self.deployment)

    def execute(self):
        core = self.core
        try:
            self.attach_deployment()
            self.preflight()
            self.management("create")
            self.management("bind")
            scientific = self.handoff()
            core.require_running()
            value = {"schema": "pft.physical-ce.continuous-completion.v1", "status": "completed",
                "original_identity": self.identity, "static_sha256": self.static_sha,
                "registration": self.registration, "scientific_result": scientific,
                "cost": self.totals(), "automatic_retry": False,
                "registered_new_runtime_created": True, "automatic_replacement_resource_created": False,
                "decentralized_speedup_claim": False}
            self.ledger.event("chain_completed", value)
            value["last_ledger_event_sha256"] = self.ledger.previous
            core.write_new(self.root / "COMPLETED.json", core.canonical(value))
            return 0
        except BaseException as exc:
            value = {"schema": "pft.physical-ce.continuous-stop.v1", "status": "stopped",
                "reason": str(exc) if isinstance(exc, core.Stopped) else type(exc).__name__,
                "original_identity": self.identity, "static_sha256": self.static_sha,
                "registration": self.registration, "cost": self.totals(),
                "last_command_receipt": self.runner.last_receipt,
                "pending_signal": core.PENDING_SIGNAL, "signal_observations": core.PENDING_SIGNAL_COUNT,
                "automatic_retry": False, "automatic_cancellation": False,
                "instruction": "Inspect this exact original key/identity. Do not resume output or create replacement resources."}
            self.ledger.event("chain_stopped", value)
            value["last_ledger_event_sha256"] = self.ledger.previous
            core.write_new(self.root / "STOPPED.json", core.canonical(value))
            return 2


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--static-freeze-sha256", required=True)
    parser.add_argument("--execute-registered-chain", action="store_true", required=True)
    parser.add_argument("--initial-deployment-receipt")
    parser.add_argument("--initial-deployment-sha256")
    args = parser.parse_args()
    os.umask(0o077)
    root = Path(__file__).resolve().parent
    core, finalizer, static_raw, manifest, sources = load_static(root, args.static_freeze_sha256)
    for signum in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        signal.signal(signum, core.request_stop)
    config = core.parse_json(sources["CHAIN_PROTOCOL.json"])
    template = core.parse_json(sources["PROTOCOL.template.json"])
    chain = Chain(core, finalizer, root, static_raw, args.static_freeze_sha256, config, template)
    chain.deployment_request = (args.initial_deployment_receipt, args.initial_deployment_sha256)
    status = chain.execute()
    print(json.dumps({"status": "completed" if status == 0 else "stopped", "out": str(chain.root)}, sort_keys=True))
    return status


if __name__ == "__main__":
    raise SystemExit(main())
