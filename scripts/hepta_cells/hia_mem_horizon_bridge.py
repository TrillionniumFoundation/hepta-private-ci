"""Linux IPC for one real H12 planner or one original MEM microstep.

The two ABIs stay separate. This helper never chooses a replacement action,
replays an unknown invocation, creates a Cell receipt, or reads hidden truth.
"""

from dataclasses import asdict
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import traceback

MEM_LIBRARY = "22eb4b16ef2102a866361c76cbbbb9d06b936dfb9b3192b4d1d084e3507844b8"
MEM_BRIDGE = "7f7e756e5c84702ea96a10aef6588ed1b8e3712b1f37b873c7a2cc3df5cebf38"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    data = (
        value
        if type(value) is bytes
        else (json.dumps(value, indent=2, sort_keys=True) + "\n").encode()
    )
    with path.open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    descriptor = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def epoch():
    require(sys.platform == "linux", "Linux clock profile required")
    require(
        time.get_clock_info("monotonic").implementation
        == "clock_gettime(CLOCK_MONOTONIC)",
        "CLOCK_MONOTONIC implementation required",
    )
    return {
        "kind": "CLOCK_MONOTONIC",
        "boot_id": Path("/proc/sys/kernel/random/boot_id").read_text().strip(),
        "time_namespace": os.readlink("/proc/self/ns/time"),
    }


def current(request):
    require(request["epoch"] == epoch(), "same boot/time namespace required")
    require(
        type(request["deadline_ns"]) is int
        and time.monotonic_ns() < request["deadline_ns"],
        "original conservative host deadline expired",
    )


def mem(config, request, root):
    current(request)
    library, bridge = Path(config["library"]), Path(config["mem_bridge"])
    require(
        sha256(library.read_bytes()).hexdigest() == MEM_LIBRARY
        and sha256(bridge.read_bytes()).hexdigest() == MEM_BRIDGE,
        "original MEM bytes changed",
    )
    payload = json.dumps(
        {"source": request["source"], "command": request["command"]}
    ).encode()
    # Parent supervises this complete process group under its original Instant.
    # No subprocess timeout is reconstructed from the time this request arrived.
    executed = subprocess.run(
        [sys.executable, str(bridge), str(library)],
        input=payload,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    save(root / "ORIGINAL_MEM_STDOUT.raw", executed.stdout)
    save(root / "ORIGINAL_MEM_STDERR.raw", executed.stderr)
    save(
        root / "ORIGINAL_MEM_TERMINATION.json",
        {
            "returncode": executed.returncode,
            "native_count_not_inferred_from_exit": True,
        },
    )
    require(
        executed.returncode == 0 and len(executed.stdout) <= 8192,
        "original MEM bridge failed",
    )
    result = json.loads(executed.stdout)
    require(
        sha256(library.read_bytes()).hexdigest() == MEM_LIBRARY
        and sha256(bridge.read_bytes()).hexdigest() == MEM_BRIDGE,
        "original MEM bytes changed after call",
    )
    if request["delay_after_native"] is True:
        save(
            root / "DELAY_AFTER_NATIVE.json",
            {
                "fault": "durable raw reply withheld from parent",
                "original_result_is_not_an_owner_commit": True,
            },
        )
        # Diagnostic withholding outlasts the parent's unchanged original window.
        time.sleep(config["episode_budget_ns"] / 1e9 + 1)
    current(request)
    return result


def planner(config, request, root):
    current(request)
    project = Path(config["reference_root"])
    workflow_path = (
        project / "research/cell_system_audit_20261223/moment_horizon_hia_consumer_v1"
    )
    sys.path[:0] = [str(project), str(workflow_path)]
    from hepta.hia_agent_service import HIAAgentService
    from scripts.hepta_cells.hia_moment_horizon_consumer import (
        HiaMomentHorizonConsumer,
        HorizonSlotBinding,
    )
    from service_workflow import RecordedService, Workflow

    class DurableService(RecordedService):
        def dispatch(self, method, *args):
            self.sequence += 1
            prefix = self.output / "calls" / f"{self.sequence:05d}-{method}"
            save(
                prefix.with_suffix(".request.json"),
                {
                    "method": method,
                    "args": args,
                    "before_monotonic_ns": time.monotonic_ns(),
                    "automatic_retry": False,
                },
            )
            kind = {
                "acquire_slot": "acquire",
                "invoke_lease": "invoke",
                "release_slot": "release",
            }.get(method)
            if kind:
                self.counts[kind + "_attempts"] += 1
            start = time.monotonic_ns()
            try:
                result = getattr(self.service, method)(*args)
            except BaseException as error:
                save(
                    prefix.with_suffix(".error.json"),
                    {
                        "type": type(error).__name__,
                        "error": str(error),
                        "outcome_unknown_unless_original_evidence_confirms": True,
                    },
                )
                raise
            save(
                prefix.with_suffix(".response.json"),
                {"result": result, "wall_ns": time.monotonic_ns() - start},
            )
            if kind == "invoke":
                if type(result) is dict and result.get("termination_confirmed") is True:
                    self.counts["invoke_confirmed_returns"] += 1
            elif kind:
                self.counts[kind + "_returns"] += 1
            return result

    binding = HorizonSlotBinding(
        **json.loads(Path(config["binding_path"]).read_bytes())
    )
    service_protocol = json.loads(Path(config["protocol_path"]).read_bytes())[
        "public_service"
    ]
    service = HIAAgentService(
        Path(config["service_state"]),
        artifact_roots=(Path(config["activation_root"]) / "inputs",),
    )
    recorded = DurableService(service, root)
    workflow, consumer, observation = None, None, None
    try:
        workflow = Workflow(recorded, root, service_protocol)
        consumer = HiaMomentHorizonConsumer(recorded, binding)
        try:
            observation = consumer.invoke(
                bytes.fromhex(request["source_hex"]), deadline_ns=request["deadline_ns"]
            )
        except BaseException as error:
            expired = getattr(error, "completed_observation", None)
            if expired is not None:
                workflow.retain_refs(json.loads(expired.public_evidence_json))
                save(
                    root / "EXPIRED_OBSERVATION.json",
                    {
                        **asdict(expired),
                        "buffers": [data.hex() for data in expired.buffers],
                        "action": None,
                    },
                )
            raise
        workflow.retain_refs(json.loads(observation.public_evidence_json))
        save(root / "ARTIFACT_INDEX.json", workflow.artifacts)
        save(
            root / "H12_OBSERVATION.json",
            {
                **asdict(observation),
                "buffers": [data.hex() for data in observation.buffers],
            },
        )
        require(observation.action is not None, "no executable H12 action")
        result = {
            "binding": request["binding"],
            "source_hex": observation.buffers[0].hex(),
            "output_hex": observation.buffers[1].hex(),
            "workspace_hex": observation.buffers[2].hex(),
            "core_status": observation.core_status,
            "action": observation.action,
        }
        save(root / "BOUND_REPLY.json", result)
    finally:
        save(
            root / "CONSUMER_STATE.json",
            {
                "state": json.loads(consumer.last_call_json)
                if consumer is not None and consumer.last_call_json
                else None,
                "counts": recorded.counts,
                "automatic_recovery": False,
            },
        )
        if workflow is not None and not (root / "ARTIFACT_INDEX.json").exists():
            save(root / "ARTIFACT_INDEX.json", workflow.artifacts)
        # Closing storage is not a release/retry operation. Unknown leases stay
        # recorded in the original service state; no cleanup dispatch is added.
        service.close()
    if request["delay_after_result"] is True:
        save(
            root / "DELAY_AFTER_RESULT.json",
            {"fault": "completed actual planner reply withheld from parent"},
        )
        time.sleep(config["episode_budget_ns"] / 1e9 + 1)
    current(request)
    return result


def main():
    if not __debug__:
        raise RuntimeError("qualification rejects optimized Python")
    require(len(sys.argv) == 4, "MODE CONFIG REQUEST required")
    mode, config_path, request_path = sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3])
    config, request = (
        json.loads(config_path.read_bytes()),
        json.loads(request_path.read_bytes()),
    )
    root = request_path.parent
    try:
        require(
            not any(
                key.startswith("HEPTA_HIA_") and value
                for key, value in os.environ.items()
            ),
            "existing HIA selection must not be replaced",
        )
        require(
            Path(sys.prefix).resolve() == Path(config["venv_root"]).resolve(),
            "pinned Python environment",
        )
        if mode == "clock":
            result = {
                "epoch": epoch(),
                "monotonic_ns": time.monotonic_ns(),
                "native_calls": 0,
            }
        elif mode == "mem":
            result = mem(config, request, root)
        elif mode == "planner":
            result = planner(config, request, root)
        else:
            raise ValueError("unknown mode")
        print(json.dumps(result, sort_keys=True), flush=True)
    except BaseException:
        save(root / "BRIDGE_ERROR.txt", traceback.format_exc().encode())
        raise


if __name__ == "__main__":
    main()
