"""Concrete pinned-process composition for the exact direct-pair prefix owner.

The bridge must call the real Rust verifier and Memory owner. No caller can
supply a report, evaluator callback, current=true flag, or replacement executable
through a task request. Test-domain bridge configuration is explicitly retained;
this module does not turn its keys or task oracle into a deployed independent
Observer service.
"""
from dataclasses import asdict, dataclass
from hashlib import sha256
import base64
import os
from pathlib import Path

import direct_pair_codec as wire
from direct_pair_process import ProgramPin, publish, read_pin, run_owned


class HostFailure(RuntimeError):
    def __init__(self, message, *, artifact=None):
        super().__init__(message)
        self.artifact = artifact


@dataclass(frozen=True)
class DirectHostConfig:
    archive_root: str
    python: ProgramPin
    collector: ProgramPin
    bridge: ProgramPin
    bridge_configuration: ProgramPin
    bridge_command: tuple[str, ...]
    parent_command: tuple[str, ...]
    candidate_command: tuple[str, ...]
    additional_programs: tuple[ProgramPin, ...]
    parent_artifact: ProgramPin
    candidate_artifact: ProgramPin
    environment: tuple[tuple[str, str], ...]
    working_directory: str
    bridge_wall_budget_ns: int = 30_000_000_000
    maximum_commands: int = 4096
    observer_deployment: str = "source-bound-test-domain-v1"


def _encoded(raw):
    return base64.b64encode(raw).decode("ascii")


def _raw(value, maximum):
    wire.require(type(value) is str and len(value) <= 4 * ((maximum + 2) // 3), "bounded original base64")
    try:
        raw = base64.b64decode(value, validate=True)
    except ValueError as error:
        raise HostFailure("malformed original bytes") from error
    wire.require(len(raw) <= maximum and _encoded(raw) == value, "canonical original base64")
    return raw


class DirectPairHost:
    def __init__(self, configuration):
        wire.require(type(configuration) is DirectHostConfig, "exact trusted host configuration required")
        self._configuration, self._pid = configuration, os.getpid()
        self._poisoned = False
        self._root = Path(configuration.archive_root)
        wire.require(self._root.is_absolute() and self._root.is_dir() and not self._root.is_symlink(),
                     "existing private host archive directory required")
        info = self._root.stat()
        self._root_identity = info.st_dev, info.st_ino
        wire.require(type(configuration.maximum_commands) is int
                     and 1 <= configuration.maximum_commands <= 4096
                     and 0 < configuration.bridge_wall_budget_ns <= 30_000_000_000,
                     "frozen finite host resource envelope")
        wire.require(configuration.observer_deployment == "source-bound-test-domain-v1",
                     "a deployed Observer profile needs its own reviewed host binding")
        wire.require(configuration.bridge_command and configuration.bridge_command[0] == configuration.bridge.path,
                     "actual pinned Rust bridge command required")
        self._pins = (configuration.python, configuration.collector, configuration.bridge,
                      configuration.bridge_configuration, configuration.parent_artifact,
                      configuration.candidate_artifact, *configuration.additional_programs)
        allowed = {pin.path for pin in self._pins}
        for command in (configuration.parent_command, configuration.candidate_command):
            wire.require(type(command) is tuple and command and command[0] in allowed
                         and all(type(part) is str and len(part) <= 4096 for part in command),
                         "fixed host-owned arm command required")
        wire.require(configuration.bridge_configuration.path in configuration.bridge_command,
                     "bridge must consume the pinned host configuration")
        wire.require(type(configuration.environment) is tuple
                     and tuple(sorted(set(configuration.environment))) == configuration.environment,
                     "canonical fixed process environment required")
        wire.require(all(key in {"PATH", "LANG", "LC_ALL", "PYTHONDONTWRITEBYTECODE", "PYTHONUNBUFFERED"}
                         and type(value) is str and len(value) <= 8192
                         for key, value in configuration.environment),
                     "only declared noncredential process environment is retained")
        self._payload = wire.canonical({
            "schema": "hepta-direct-pair-host-binding-v1", "configuration": asdict(configuration),
            "archive_identity": list(self._root_identity),
            "authority": {name: False for name in wire.FALSE_FLAGS},
        }, wire.MAX_REQUEST)
        self.binding_sha256 = sha256(self._payload).hexdigest()
        self.check_binding()

    def check_binding(self):
        wire.require(not self._poisoned and os.getpid() == self._pid,
                     "poisoned or forked host object must be reconstructed")
        info = self._root.stat()
        wire.require(self._root.is_dir() and not self._root.is_symlink()
                     and (info.st_dev, info.st_ino) == self._root_identity,
                     "actual original host archive changed")
        for pin in self._pins:
            read_pin(pin)

    def _directory(self, kind):
        self.check_binding()
        wire.label(kind)
        for index in range(self._configuration.maximum_commands):
            path = self._root / f"command-{index:04d}"
            try:
                path.mkdir(mode=0o700)
            except FileExistsError:
                continue
            publish(path / "kind.txt", kind.encode())
            return path
        raise HostFailure("frozen host command/retention count exhausted")

    def _begin_completion_cost(self, trial_id, attempt_id, entry):
        for value in (trial_id, attempt_id, entry):
            wire.label(value)
        directory = self._directory("completion-cost")
        publish(directory / "completion.request.json", wire.canonical({
            "schema": "hepta-direct-completion-cost-request-v1",
            "trial_id": trial_id, "attempt_id": attempt_id, "entry": entry,
            "pid": os.getpid(), "host_binding_sha256": self.binding_sha256,
            "missing_finish_means_unknown_cost": True,
            **{name: False for name in wire.FALSE_FLAGS},
        }, wire.MAX_POSTLUDE))
        return directory

    def _finish_completion_cost(self, directory, measured):
        wire.require(directory.parent == self._root and directory.is_dir()
                     and not directory.is_symlink()
                     and (directory / "kind.txt").read_bytes() == b"completion-cost",
                     "actual owned completion-cost record required")
        wire.require(type(measured) is bytes and len(measured) <= wire.MAX_POSTLUDE,
                     "bounded measured completion record")
        try:
            publish(directory / "completion.finish.json", measured)
        except OSError as error:
            self._poisoned = True
            raise wire.risk.Indeterminate("completion cost persistence uncertain; retain same claim") from error

    def _command(self, kind, command, source, budget, limit):
        root = self._directory(kind)
        try:
            receipt, raw, stdout, stderr = run_owned(
                root / "owned", command, source, python=self._configuration.python,
                collector=self._configuration.collector, budget_ns=budget,
                output_limit=limit, cwd=self._configuration.working_directory,
                env=dict(self._configuration.environment))
        except BaseException as error:
            failure = {
                "type": type(error).__name__, "message": str(error)[:2048],
                "scope_complete": False, "production_reward_authorized": False,
            }
            cleanup = getattr(error, "owned_cleanup_report", None)
            if cleanup is not None:
                # This is the same-call post-write projection. The attempted
                # frame hash is not a claim that an unsuccessful write persisted.
                failure["owned_cleanup"] = cleanup
            try:
                publish(root / "controller-failure.json", wire.canonical(failure, 32 * 1024))
            except BaseException as publication_error:
                error.add_note("controller-failure publication failed: "
                               + type(publication_error).__name__ + ": " + str(publication_error)[:512])
                raise error from publication_error
            raise
        return {
            "receipt_b64": _encoded(raw), "stdout_b64": _encoded(stdout), "stderr_b64": _encoded(stderr),
            "input_b64": _encoded(source),
            "collector_request_b64": _encoded((root / "owned" / "collector-request.json").read_bytes()),
            "receipt_sha256": sha256(raw).hexdigest(), "host_command_directory": root.name,
        }, receipt, stdout

    def _rpc(self, operation, request, *, claim=None, registration=None, original=None, execution=None):
        # The helper receives original bytes; canonical re-encoding cannot silently
        # replace the input identified in the authoritative prefix.
        wire.label(operation)
        source = wire.canonical({
            "schema": "hepta-direct-pair-bridge-request-v1", "operation": operation,
            "request_b64": _encoded(request), "claim_b64": None if claim is None else _encoded(claim),
            "registration_b64": None if registration is None else _encoded(registration),
            "original_b64": None if original is None else _encoded(original),
            "execution": execution,
        }, wire.MAX_RPC_INPUT)
        artifact, receipt, stdout = self._command(
            "bridge-" + operation, (*self._configuration.bridge_command, operation), source,
            self._configuration.bridge_wall_budget_ns, 1024 * 1024)
        if not receipt["scope_complete"] or receipt["exit_code"] != 0 or receipt["timed_out"]:
            raise HostFailure("original Rust bridge failed; retained " + artifact["host_command_directory"], artifact=artifact)
        reply = wire.decoded(stdout, wire.MAX_REPORT)
        wire.require(type(reply) is dict and set(reply) == {
            "schema", "operation", "request_sha256", "actual_binary_sha256", "reply"},
            "closed actual Rust bridge response required")
        wire.require(reply["schema"] == "hepta-direct-pair-bridge-response-v1"
                     and reply["operation"] == operation
                     and reply["request_sha256"] == sha256(request).hexdigest()
                     and reply["actual_binary_sha256"] == self._configuration.bridge.sha256,
                     "actual Rust verifier/operation/request identity differs")
        return reply["reply"], artifact, receipt, stdout

    def admit(self, request, intent, registration):
        plan = wire.decoded(request, wire.MAX_REQUEST)
        frozen = wire.decoded(registration, wire.MAX_REQUEST)
        wire.require(type(plan) is dict and plan.get("schema") == "hepta-direct-pair-request-v1",
                     "closed native direct request required")
        expected_allocation = sha256(wire.canonical(frozen["allocation"], wire.MAX_REQUEST)).hexdigest()
        contract = frozen["contract"]
        wire.require(plan["plan_sha256"] == intent.plan_sha256
                     and plan["plan"]["trial_id"] == contract["trial_id"]
                     and plan["plan"]["contract_sha256"] == frozen["allocation"]["contract_sha256"]
                     and plan["plan"]["risk_reservation_sha256"] == expected_allocation
                     and tuple(tuple(row) for row in plan["source_identities"]) == intent.source_identities
                     and tuple(plan["task_call_ids"]) == intent.task_call_ids,
                     "actual risk reservation/source/call plan differs")
        wire.require(plan["parent"]["payload_sha256"] == contract["parent_sha256"]
                     == self._configuration.parent_artifact.sha256
                     and plan["candidate"]["payload_sha256"] == contract["candidate_sha256"]
                     == self._configuration.candidate_artifact.sha256,
                     "actual frozen arm artifact bytes differ")
        axes = plan["plan"]["cost_axes"]
        wire.require(len(axes) == len(contract["costs"]), "exact frozen cost axis coverage required")
        for axis, declared in zip(axes, contract["costs"], strict=True):
            maximum = wire.fraction(declared["maximum"])
            wire.require(maximum.denominator == 1 and str(maximum.numerator) == axis["maximum_batch_amount"]
                         and axis["axis_id"] == declared["name"] and axis["unit_id"] == declared["unit"],
                         "native integer measurement axis differs from exact rational contract")
        reply, _, _, _ = self._rpc("admit", request, registration=registration)
        wire.require(reply.get("plan_sha256") == intent.plan_sha256
                     and reply.get("source_use_receipt_sha256") == plan["plan"]["source_use_receipt_sha256"]
                     and reply.get("production_reward_authorized") is False
                     and reply.get("parent_command_sha256") == sha256(wire.canonical(list(self._configuration.parent_command), wire.MAX_REQUEST)).hexdigest()
                     and reply.get("candidate_command_sha256") == sha256(wire.canonical(list(self._configuration.candidate_command), wire.MAX_REQUEST)).hexdigest(),
                     "actual source/plan/command admission differs")

    def current(self, request, *, original=None, claim=None, registration=None):
        reply, artifact, _, stdout = self._rpc(
            "current", request, original=original, claim=claim, registration=registration)
        wire.require(type(reply) is dict and reply.get("production_reward_authorized") is False
                     and reply.get("atomic_cross_owner_snapshot") is False,
                     "actual per-owner currentness report required")
        return wire.canonical({
            "schema": "hepta-direct-pair-current-checks-v1", "actual_reply_b64": _encoded(stdout),
            "original_process": artifact, "host_binding_sha256": self.binding_sha256,
            **{name: False for name in wire.FALSE_FLAGS},
        }, wire.MAX_REPORT)

    def _execute_fresh(self, request, claim, registration, owner):
        from direct_pair_prefix import DirectPairPrefix
        wire.require(type(owner) is DirectPairPrefix and owner._host is self,
                     "only the actual prefix composition invokes a fresh execution")
        self.check_binding()
        owner._assert_live_execution(claim)
        claim_digest = sha256(claim).hexdigest()
        archive = self._root / ("execution-" + claim_digest)
        try:
            archive.mkdir(mode=0o700)
        except FileExistsError as error:
            raise HostFailure("existing execution directory cannot produce another invocation") from error
        publish(archive / "request.bin", request)
        publish(archive / "claim.bin", claim)
        publish(archive / "registration.bin", registration)
        plan = wire.decoded(request, wire.MAX_REQUEST)
        completed, common, observer, failure = {}, [], None, None
        try:
            for role in plan["plan"]["arm_order"]:
                owner._assert_live_execution(claim)
                reply, artifact, _, _ = self._rpc("inputs", request, claim=claim, registration=registration)
                common.append(artifact)
                wire.require(type(reply) is dict and set(reply) == {"inputs_b64", "input_manifest_sha256"},
                             "actual source input response required")
                inputs = _raw(reply["inputs_b64"], wire.MAX_REQUEST)
                wire.require(sha256(inputs).hexdigest() == reply["input_manifest_sha256"],
                             "actual source input bytes differ")
                command = self._configuration.parent_command if role == "Parent" \
                    else self._configuration.candidate_command
                run, _, _ = self._command("arm-" + role, command, inputs,
                                         plan["plan"]["arm_wall_budget_ns"], plan["plan"]["maximum_output_bytes"])
                completed[role] = run
                publish(archive / ("arm-" + role + ".json"), wire.canonical(run, wire.MAX_ORIGINAL))
            execution = {
                "schema": "hepta-direct-pair-execution-manifest-v1", "request_sha256": sha256(request).hexdigest(),
                "execution_claim_sha256": claim_digest, "arms": completed, "source_processes": common,
            }
            execution_raw = wire.canonical(execution, wire.MAX_ORIGINAL)
            publish(archive / "execution-manifest.json", execution_raw)
            owner._assert_live_execution(claim)
            _, observer, _, _ = self._rpc("observe", request, claim=claim,
                                         registration=registration, execution=execution)
            # Observer process output and its actual returned cost are now known.
            common.append(observer)
        except Exception as error:
            if isinstance(error, HostFailure) and error.artifact is not None:
                common.append(error.artifact)
            failure = {"type": type(error).__name__, "message": str(error)[:2048]}
        envelope = {
            "schema": "hepta-direct-pair-original-envelope-v1", "request_sha256": sha256(request).hexdigest(),
            "execution_claim_sha256": claim_digest, "arms": completed, "common_processes": common,
            "observer": observer, "failure": failure,
            "observer_deployment": self._configuration.observer_deployment,
            **{name: False for name in wire.FALSE_FLAGS},
        }
        raw = wire.canonical(envelope, wire.MAX_ORIGINAL)
        try:
            publish(archive / "original.json", raw)
        except OSError as error:
            self._poisoned = True
            raise wire.risk.Indeterminate("original host result persistence uncertain; cold-read the same claim") from error
        self.check_binding()
        return raw

    def recover_original(self, request, claim, registration):
        self.check_binding()
        archive = self._root / ("execution-" + sha256(claim).hexdigest())
        target = archive / "original.json"
        if not target.exists():
            return None
        for name, expected in (("request.bin", request), ("claim.bin", claim), ("registration.bin", registration)):
            wire.require((archive / name).read_bytes() == expected, "original host execution inputs changed")
        info = target.stat()
        wire.require(not target.is_symlink() and target.is_file() and info.st_nlink == 1
                     and 0 < info.st_size <= wire.MAX_ORIGINAL, "bounded original result file required")
        raw = target.read_bytes()
        value = wire.decoded(raw, wire.MAX_ORIGINAL)
        wire.require(value.get("schema") == "hepta-direct-pair-original-envelope-v1"
                     and value.get("request_sha256") == sha256(request).hexdigest()
                     and value.get("execution_claim_sha256") == sha256(claim).hexdigest(),
                     "cold recovery requires the same complete original bytes")
        try:
            with target.open("rb") as handle:
                current = os.fstat(handle.fileno())
                wire.require((current.st_dev, current.st_ino, current.st_size)
                             == (info.st_dev, info.st_ino, info.st_size) and handle.read() == raw,
                             "original bytes changed during cold resync")
                os.fsync(handle.fileno())
            descriptor = os.open(archive, os.O_RDONLY)
            try:
                os.fsync(descriptor)
            finally:
                os.close(descriptor)
        except OSError as error:
            self._poisoned = True
            raise wire.risk.Indeterminate("cold original resync uncertain; no fresh provider") from error
        return raw

    def verify(self, request, claim, registration, original):
        reply, _, _, stdout = self._rpc("verify", request, claim=claim,
                                        registration=registration, original=original)
        wire.require(type(reply) is dict and set(reply) == {"report", "current_sources"}
                     and reply["report"].get("original_sha256") == sha256(original).hexdigest(),
                     "verifier must bind the full retained envelope, not only its typed body")
        # The actual Rust helper supplies all numerical/status/source fields.
        # These three fields bind the executed implementation and original reply.
        report = dict(reply["report"])
        report["source_current_readback_sha256"] = sha256(wire.canonical(reply["current_sources"], wire.MAX_REPORT)).hexdigest()
        report["host_binding_sha256"] = self.binding_sha256
        report["verifier_binary_sha256"] = self._configuration.bridge.sha256
        report["verification_receipt_sha256"] = sha256(stdout).hexdigest()
        return wire.canonical(report, wire.MAX_REPORT)
