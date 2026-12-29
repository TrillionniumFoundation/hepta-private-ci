"""One real admitted malformed-version launch, with no refunded or retried work."""
from pathlib import Path

from durable_state_v1.budget_types import BudgetError
from joint_state_v1.joint_owner import JointOwner

from . import native
from .controller import FourModalNduTailCalls4Joint
from .qualification_common import AdmissionMeter, contract, partial, write_json
from .qualification_inputs import fresh_runner
from .limited_contract import HARD_LIMITS


def failed_setup(args, registry, evidence):
    pin, runner, _ = fresh_runner(args, registry)
    owner = JointOwner.create(Path(args.output) / "failed_setup.sqlite")
    controller = FourModalNduTailCalls4Joint.create(owner, "failed-setup", registry, pin)
    evidence.owner, evidence.run_ids = owner, ["failed-setup"]
    evidence.controller, evidence.runner, evidence.stage = controller, runner, "admitted_native_failure"
    meter = AdmissionMeter(registry, controller); evidence.meter = meter
    before = contract.canonical(dict(raw=registry.raw_attempts, meter=meter.rows))
    original_encode = native.encode
    def bad_version(graph):
        raw = original_encode(graph)
        if not raw.startswith(b"HEPTA_PROGRESS_TAIL_NDU_V1\n"):
            raise ValueError("the frozen native input version changed")
        return raw.replace(b"HEPTA_PROGRESS_TAIL_NDU_V1\n", b"HEPTA_PROGRESS_TAIL_NDU_INVALID\n", 1)
    native.encode = bad_version
    failure = None
    try:
        try:
            controller.setup(runner, Path(args.output) / "native_failed")
        except native.NativeFailure as error:
            failure = error.receipt
        finally:
            native.encode = original_encode
        initial_view = owner.inspect("failed-setup")
        observed = dict(native=failure, owner=initial_view, meter=meter.rows, raw_attempts=registry.raw_attempts)
        write_json(Path(args.output) / "FAILED_SETUP_OBSERVED.json", observed)
        partial(args.output, "failed_setup_original_preserved", observed, evidence)
        if (failure is None or not failure["process_started"] or failure["returncode"] in (None, 0)
                or failure["external_timeout"] or failure["completed_operations"] is not None
                or failure["numerical_gate_passed"] or runner.calls != 1
                or initial_view["run"]["used_operations"] != 1
                or initial_view["run"]["initial"] != dict(zip(contract.AXES, HARD_LIMITS))
                or initial_view["run"]["remaining"] != initial_view["run"]["initial"]
                or owner.inspect_batch("failed-setup", "four-calls4-ndu-setup")["outcome"] != "failed"
                or before != contract.canonical(dict(raw=registry.raw_attempts, meter=meter.rows))):
            raise ValueError("genuine admitted failure must burn exactly one operation without model execution")
        rejections = []
        for name, call in (
                ("same_instance_retry", lambda:controller.setup(runner, Path(args.output) / "forbidden_retry")),
                ("fresh_restore_failed_owner", lambda:FourModalNduTailCalls4Joint.restore(owner, "failed-setup", registry, pin))):
            error = None
            try:
                call()
            except (ValueError, RuntimeError) as caught:
                error = dict(type=type(caught).__name__, message=str(caught)[:512])
            row = dict(name=name, error=error, runner_calls=runner.calls,
                       owner_unchanged=owner.inspect("failed-setup") == initial_view)
            partial(args.output, "failure_rejection", row, evidence); rejections.append(row)
            if error is None or runner.calls != 1 or not row["owner_unchanged"] or before != contract.canonical(dict(raw=registry.raw_attempts, meter=meter.rows)):
                raise ValueError("failed setup obtained a free retry or recovery")
        result = dict(passed=True, native_launches=1, added_model_work=0, added_raw_reads=0,
            unknown_completed_operations=None, successful_utility=None, owner=initial_view,
            native=failure, rejections=rejections, reserved_operations_not_refunded=1)
        write_json(Path(args.output) / "FAILED_SETUP_RESULT.json", result)
        return result
    finally:
        native.encode = original_encode
        meter.close()
