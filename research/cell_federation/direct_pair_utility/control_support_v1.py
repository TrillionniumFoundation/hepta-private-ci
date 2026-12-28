"""Finite local test fixtures. No production identity, oracle, or reward claim."""
from contextlib import closing
from dataclasses import asdict, replace
from fractions import Fraction
from hashlib import sha256
import base64
import os
from pathlib import Path
import signal
import sqlite3
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[3]
TOOLS = ROOT / "tools" / "cell_learning"
sys.path.insert(0, str(TOOLS))

import direct_pair_codec as wire
import direct_pair_host as host
from direct_pair_prefix import DirectPairPrefix
from direct_pair_process import ProgramPin
import evaluator_prefix as old_owner
import prefix_codec as old
from risk_budget_ledger import RiskLedger, RiskPlan
from sequential_utility import Contract, CostAxis


def raw_json(path, value):
    raw = wire.canonical(value, 64 * 1024 * 1024)
    path = Path(path)
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "wb") as output:
        output.write(raw)
        output.flush()
        os.fsync(output.fileno())
    return raw


def b64(raw):
    return base64.b64encode(raw).decode("ascii")


def pin(path, maximum=256 * 1024 * 1024):
    path = Path(path).resolve()
    return ProgramPin(str(path), sha256(path.read_bytes()).hexdigest(), maximum)


def pins(names):
    return tuple((name, sha256((TOOLS / name).read_bytes()).hexdigest()) for name in names)


def direct_command(root, name, command, source=b"", *, expected=0):
    directory = Path(root) / name
    directory.mkdir(mode=0o700)
    raw_json(directory / "command.request.json", {
        "argv": list(command), "input_sha256": sha256(source).hexdigest(),
        "expected_exit": expected, "scope": "fixture-setup-or-read-only-control-not-paired-statistical-cost",
    })
    (directory / "stdin.bin").write_bytes(source)
    start_wall, start_cpu = time.monotonic_ns(), time.process_time_ns()
    with (directory / "stdout.bin").open("xb") as stdout, (directory / "stderr.bin").open("xb") as stderr:
        process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=stdout, stderr=stderr,
                                   env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
        timed_out = False
        try:
            process.communicate(source, timeout=45)
        except subprocess.TimeoutExpired:
            timed_out = True
            process.kill()
            process.communicate()
        raw_json(directory / "command.finish.json", {
            "pid": process.pid, "exit_code": process.returncode, "timed_out": timed_out,
            "wall_ns": time.monotonic_ns() - start_wall,
            "parent_process_cpu_ns": time.process_time_ns() - start_cpu,
            "child_cpu_measured_here": False, "expected_exit": expected,
        })
    if expected is not None:
        assert process.returncode == expected and not timed_out, (directory, process.returncode)
    return (directory / "stdout.bin").read_bytes(), (directory / "stderr.bin").read_bytes(), process.returncode


class Context:
    children = []

    @classmethod
    def create(cls, root, *, parent=None, candidate=None, fault="none", collision=False,
               alpha=Fraction(1, 20), maximum_attempts=8, budget_ns=2_000_000_000,
               payload_budget=512 * 1024 * 1024, transfer=True):
        self = cls()
        self.root = Path(root)
        self.root.mkdir(mode=0o700)
        self.python = pin(sys.executable)
        self.bridge = pin(os.environ["HEPTA_DIRECT_PAIR_BRIDGE_BINARY"])
        self.collector = pin(TOOLS / "direct_pair_collect.py", 2 * 1024 * 1024)
        self.runtime = pin(Path(__file__).with_name("arm_fixture_v1.py"), 2 * 1024 * 1024)
        self.parent_path, self.candidate_path = self.root / "parent.json", self.root / "candidate.json"
        raw_json(self.parent_path, parent or {"offset": 0})
        raw_json(self.candidate_path, candidate or {"offset": 1})
        environment = {
            "PATH": "/usr/bin:/bin", "LANG": "C", "PYTHONDONTWRITEBYTECODE": "1", "PYTHONUNBUFFERED": "1",
        }
        parent_command = (self.python.path, self.runtime.path, str(self.parent_path))
        candidate_command = (self.python.path, self.runtime.path, str(self.candidate_path))
        now = int(time.time())
        seed = {
            "schema": "hepta-direct-pair-test-host-v1", "fleet_root": str(self.root / "fleet"),
            "owner_id": "00000000-0000-4000-8000-000000000101",
            "consumer_id": "00000000-0000-4000-8000-000000000102",
            "workspace_sha256": sha256(str(self.root).encode()).hexdigest(), "parameter_scope": "direct-test-head",
            "issued_at": now, "expires_at": now + 3600, "parent_artifact": str(self.parent_path),
            "candidate_artifact": str(self.candidate_path), "arm_runtime": self.runtime.path,
            "parent_command": list(parent_command), "candidate_command": list(candidate_command),
            "environment_sha256": sha256(wire.canonical({
                "env": environment, "cwd": str(self.root), "runtime_sha256": self.runtime.sha256,
            })).hexdigest(),
            "tasks": [{"task_id": f"task-{index}", "input_b64": b64(str(index + 3).encode()),
                       "expected_output_b64": b64(str(index + 4).encode())} for index in range(6)],
            "observer_controller_collision": collision, "observer_fault": fault,
        }
        self.config_path = self.root / "bridge-config.json"
        raw_json(self.root / "bridge-seed.json", seed)
        direct_command(self.root, "setup", (self.bridge.path, "--fixture-setup",
                       str(self.root / "bridge-seed.json"), str(self.config_path)))
        archive = self.root / "host-archive"
        archive.mkdir(mode=0o700)
        self.host_config = host.DirectHostConfig(
            str(archive), self.python, self.collector, self.bridge, pin(self.config_path, 1024 * 1024),
            (self.bridge.path, "--fixture-config", str(self.config_path)), parent_command, candidate_command,
            (self.runtime,), pin(self.parent_path, 16 * 1024 * 1024), pin(self.candidate_path, 16 * 1024 * 1024),
            tuple(sorted(environment.items())), str(self.root), maximum_commands=256,
        )
        self.host = host.DirectPairHost(self.host_config)
        self.risk_plan = RiskPlan("direct-test-risk", sha256(b"direct-test-protocol-v1").hexdigest(), alpha, 8)
        self.risk = RiskLedger.create(self.root / "risk.sqlite", self.risk_plan)
        self.legacy_plan = old.PrefixPlan("direct-test-owner", sha256(b"direct-test-stream-v1").hexdigest(),
                                         pins(old.SOURCE_NAMES), maximum_trials=8, maximum_attempts=8)
        self.legacy = old_owner.PrefixLedger.create(self.root / "prefix.sqlite", self.risk, self.legacy_plan)
        self.direct_plan = wire.DirectOwnerPlan(
            "direct-test-successor", sha256(b"direct-test-successor-protocol-v1").hexdigest(),
            pins(wire.SOURCE_NAMES), self.host.binding_sha256, maximum_trials=8,
            maximum_attempts=maximum_attempts, payload_budget=payload_budget)
        self.owner = DirectPairPrefix.transfer_empty(self.legacy, self.direct_plan, self.host) if transfer else None
        self.budget_ns = budget_ns
        raw_json(self.root / "context.json", {
            "host": asdict(self.host_config), "risk": {"plan_id": self.risk_plan.plan_id,
                "protocol_sha256": self.risk_plan.protocol_sha256, "global_alpha": old.fraction_wire(alpha),
                "maximum_trials": 8}, "legacy": asdict(self.legacy_plan), "direct": asdict(self.direct_plan),
            "budget_ns": budget_ns,
        })
        return self

    @classmethod
    def open(cls, root, *, upgraded=True):
        self = cls()
        self.root = Path(root)
        data = wire.decoded((self.root / "context.json").read_bytes(), wire.MAX_REQUEST)
        config = data["host"]
        for key in ("python", "collector", "bridge", "bridge_configuration", "parent_artifact", "candidate_artifact"):
            config[key] = ProgramPin(**config[key])
        config["additional_programs"] = tuple(ProgramPin(**value) for value in config["additional_programs"])
        for key in ("bridge_command", "parent_command", "candidate_command"):
            config[key] = tuple(config[key])
        config["environment"] = tuple(tuple(row) for row in config["environment"])
        self.host_config = host.DirectHostConfig(**config)
        self.host = host.DirectPairHost(self.host_config)
        self.python, self.bridge, self.collector = self.host_config.python, self.host_config.bridge, self.host_config.collector
        self.config_path = Path(self.host_config.bridge_configuration.path)
        self.parent_path, self.candidate_path = Path(self.host_config.parent_artifact.path), Path(self.host_config.candidate_artifact.path)
        risk_plan = data["risk"]
        risk_plan["global_alpha"] = old.fraction_read(risk_plan["global_alpha"])
        self.risk_plan = RiskPlan(**risk_plan)
        self.risk = RiskLedger.open(self.root / "risk.sqlite", self.risk_plan)
        legacy = data["legacy"]
        legacy["source_pins"] = tuple(tuple(row) for row in legacy["source_pins"])
        legacy["chain_reader_pins"] = tuple(tuple(row) for row in legacy["chain_reader_pins"])
        self.legacy_plan = old.PrefixPlan(**legacy)
        self.legacy = old_owner.PrefixLedger(self.root / "prefix.sqlite", self.risk, self.legacy_plan)
        direct = data["direct"]
        direct["source_pins"] = tuple(tuple(row) for row in direct["source_pins"])
        self.direct_plan = wire.DirectOwnerPlan(**direct)
        self.owner = DirectPairPrefix.open(self.legacy, self.direct_plan, self.host) if upgraded else None
        self.budget_ns = data["budget_ns"]
        return self

    def contract(self, trial_id="trial-one", *, maximum_units=3, stakes=None):
        contract = Contract(
            trial_id, sha256(self.parent_path.read_bytes()).hexdigest(),
            sha256(self.candidate_path.read_bytes()).hexdigest(), "test-observed-cohort",
            "test-owned-command-cost-v1", "disjoint-batch", Fraction(1, 40), Fraction(0), maximum_units,
            (CostAxis("owned_cpu_ns", "reported_ns", Fraction(300_000_000_000), Fraction(0)),
             CostAxis("owned_wall_ns", "ns", Fraction(300_000_000_000), Fraction(0))),
        )
        if stakes is not None:
            contract = replace(contract, stakes=stakes)
        return contract

    def register(self, trial_id="trial-one", *, maximum_units=3, stakes=None, legacy=False):
        contract = self.contract(trial_id, maximum_units=maximum_units, stakes=stakes)
        from risk_budget_ledger import contract_digest
        allocation = self.risk.reserve(trial_id, contract_digest(contract))
        contract = replace(contract, alpha=allocation.alpha)
        registration = (self.legacy if legacy else self.owner).register(contract, old.Stream(
            "stream:" + trial_id, sha256(b"finite-direct-control-stream-v1").hexdigest(), "actual-test-memory-owner"))
        return contract, registration

    def prepare(self, trial_id="trial-one", attempt_id="attempt-one", *, cohort=0, rule="ObservedDeadlineFailureIsZero",
                registration=None, call_id=None, do_prepare=True):
        if registration is None:
            with self.owner._transaction(write=False) as connection:
                import direct_pair_state
                registration = direct_pair_state.state(self.owner, connection)[0][trial_id]["registration"]
        readback = self.owner.readback(trial_id)
        source = wire.canonical({
            "registration_b64": b64(registration), "attempt_id": attempt_id,
            "arm_wall_budget_ns": self.budget_ns, "maximum_output_bytes": 1024 * 1024,
            "failure_rule": rule, "task_ids": [f"task-{2 * cohort}", f"task-{2 * cohort + 1}"],
        }, wire.MAX_REQUEST)
        request, _, _ = direct_command(self.root, "make-" + attempt_id,
                                       (*self.host_config.bridge_command, "make-request"), source)
        value = wire.decoded(request, wire.MAX_REQUEST)
        intent = wire.DirectIntent(
            attempt_id, call_id or "controller:" + attempt_id, readback.committed_units + 1,
            readback.prefix_sha256, value["plan_sha256"], sha256(request).hexdigest(),
            tuple(tuple(row) for row in value["source_identities"]), tuple(value["task_call_ids"]))
        if do_prepare:
            self.owner.prepare_next(trial_id, intent, request)
        return intent, request

    def state(self):
        with self.owner._transaction(write=False) as connection:
            import direct_pair_state
            return direct_pair_state.state(self.owner, connection)

    def sql_counts(self):
        with closing(sqlite3.connect((self.root / "prefix.sqlite").as_uri() + "?mode=ro", uri=True)) as connection:
            return {name: connection.execute("SELECT count(*) FROM " + name).fetchone()[0]
                    for name in ("prefix_trials_v1", "prefix_attempts_v1", "prefix_claims_v1", "direct_execution_v1")}

    def commands(self):
        return [(path.name, (path / "kind.txt").read_text())
                for path in sorted((self.root / "host-archive").glob("command-*")) if (path / "kind.txt").is_file()]

    def child(self, mode, name="child"):
        directory = self.root / name
        directory.mkdir(mode=0o700)
        stdout, stderr = (directory / "stdout.bin").open("xb"), (directory / "stderr.bin").open("xb")
        argv = (self.python.path, str(Path(__file__)), mode, str(self.root), str(directory))
        raw_json(directory / "command.request.json", {"argv": list(argv), "mode": mode})
        process = subprocess.Popen(argv, stdout=stdout, stderr=stderr,
                                   env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
        child = [process, directory, stdout, stderr, False]
        self.children.append(child)
        return child

    @staticmethod
    def join(child, expected):
        process, directory, stdout, stderr, _ = child
        timed_out, hard_kill = False, False
        try:
            code = process.wait(timeout=45)
        except subprocess.TimeoutExpired:
            timed_out = True
            process.terminate()
            try:
                code = process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                hard_kill = True
                process.kill()
                code = process.wait()
        finally:
            stdout.close()
            stderr.close()
            child[4] = True
        raw_json(directory / "command.finish.json", {
            "pid": process.pid, "exit_code": code, "expected_exit": expected,
            "timed_out": timed_out, "hard_kill": hard_kill,
            "owned_collector_cleanup_unconfirmed": hard_kill,
        })
        assert not timed_out and code in expected, (directory, code, timed_out)
        return code

    @classmethod
    def cleanup_children(cls):
        failures = []
        for child in cls.children:
            process, directory, stdout, stderr, joined = child
            if joined:
                continue
            # A Python SIGTERM handler unwinds the live owner/collector finally.
            # A hard-killed owner is explicitly unconfirmed, never a passing case.
            process.terminate()
            hard_kill = False
            try:
                code = process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                hard_kill = True
                process.kill()
                code = process.wait()
            stdout.close()
            stderr.close()
            child[4] = True
            raw_json(directory / "abandoned-child-cleanup.json", {
                "pid": process.pid, "exit_code": code, "hard_kill": hard_kill,
                "owned_collector_cleanup_unconfirmed": hard_kill,
            })
            if hard_kill:
                failures.append(str(directory))
        cls.children.clear()
        assert not failures, ("unconfirmed owned cleanup", failures)


def wait_for(path, seconds=20):
    start = time.monotonic()
    while not Path(path).exists() and time.monotonic() - start < seconds:
        time.sleep(0.002)
    assert Path(path).exists(), path


def child_main(mode, root, directory):
    def terminate(_number, _frame):
        raise InterruptedError("finite control parent requested cleanup")
    signal.signal(signal.SIGTERM, terminate)
    context = Context.open(root, upgraded=mode not in ("legacy-write", "legacy-read"))
    directory = Path(directory)
    if mode in ("legacy-write", "legacy-read"):
        raw_json(directory / "ready.json", {"pid": os.getpid(), "old_handle_opened": True})
        wait_for(Path(root) / "go.json")
        try:
            if mode == "legacy-write":
                context.register(legacy=True)
            else:
                with context.legacy._transaction(write=False) as connection:
                    context.legacy._state(connection)
            raw_json(directory / "result.json", {"old_operation_accepted": True})
        except wire.Refusal as error:
            raw_json(directory / "result.json", {"old_operation_accepted": False, "reason": str(error)})
            raise SystemExit(2)
        return
    if mode == "race":
        raw_json(directory / "ready.json", {"pid": os.getpid()})
        wait_for(Path(root) / "go.json")
    elif mode == "after-claim":
        def stop(request, claim, registration, owner):
            raw_json(directory / "claim-committed.json", {"claim_sha256": sha256(claim).hexdigest()})
            os._exit(73)
        context.host._execute_fresh = stop
    elif mode == "after-arm-one":
        original = context.owner._assert_live_execution
        def stop(claim):
            original(claim)
            archive = Path(context.host_config.archive_root) / ("execution-" + sha256(claim).hexdigest())
            if (archive / "arm-Parent.json").exists():
                raw_json(directory / "first-arm-retained.json", {"claim_sha256": sha256(claim).hexdigest()})
                os._exit(74)
        context.owner._assert_live_execution = stop
    elif mode == "after-original":
        def stop(*args):
            raw_json(directory / "original-retained.json", {"prefix_counts": context.sql_counts()})
            os._exit(75)
        context.host.verify = stop
    elif mode != "normal":
        raise RuntimeError("unknown finite child mode")
    try:
        result = context.owner.execute_once("trial-one", "attempt-one")
        raw_json(directory / "result.json", {"state": result.state, "units": result.committed_units,
                                           "current_complete": result.current_complete})
    except Exception as error:
        raw_json(directory / "failure.json", {"type": type(error).__name__, "message": str(error)})
        raise


if __name__ == "__main__":
    child_main(*sys.argv[1:])
