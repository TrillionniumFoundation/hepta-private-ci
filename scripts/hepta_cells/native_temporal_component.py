"""Frozen HIA time dynamics in the existing durable Cell and request owners.

Availability is a host-declared clock. Absolute elapsed ticks are rounded once
relative to the retained origin, avoiding per-gap rounding drift. Current drive
is the backward-Euler right-endpoint input; missing coordinates use zero drive
and remain visible in the output mask. This exposes state dynamics, not a
trained forecast, continuous-time exact flow or live state migration.
"""

import time
from dataclasses import asdict

from .component_types import CellError, ComponentIdentity, StepResult, _token, digest
from .native_temporal_runtime import ABI, STATE_SCALE, NativeTemporalRuntime

IMPLEMENTATION = "hepta.native-temporal-be.v1"
STATE_SCHEMA = "hepta.cell.native-temporal-be-state.v1"
KERNEL = "hia_rot2_be"


class NativeTemporalComponent:
    def __init__(
        self,
        runtime,
        cell_id,
        coefficients,
        episode_id,
        contract,
        start_us,
        time_unit_us=1_000_000,
    ):
        from .stem_contract import TimeContract

        _token(cell_id)
        _token(episode_id)
        if (
            type(runtime) is not NativeTemporalRuntime
            or type(contract) is not TimeContract
            or type(coefficients) is not tuple
            or not 1 <= len(coefficients) <= 255
            or any(
                type(row) is not tuple
                or len(row) != 2
                or any(type(x) is not int for x in row)
                or not 64 <= row[0] <= 512
                or not -768 <= row[1] <= 768
                for row in coefficients
            )
            or contract.value_dim != 2 * len(coefficients)
            or type(time_unit_us) is not int
            or not 1 <= time_unit_us <= 10**12
            or contract.max_gap_us > 2 * time_unit_us
            or type(start_us) is not int
            or not 0 <= start_us < 2**63
        ):
            raise CellError("native temporal model or event-time profile is invalid")
        self.runtime, self.cell_id, self.coefficients = runtime, cell_id, coefficients
        self.episode_id, self.contract = episode_id, contract
        self.start_us, self.time_unit_us = start_us, time_unit_us

    @property
    def identity(self):
        return ComponentIdentity(
            IMPLEMENTATION,
            digest(
                {
                    "abi": ABI,
                    "coefficients_q8": [list(row) for row in self.coefficients],
                }
            ),
            configuration_digest=digest(
                {
                    "library_sha256": self.runtime.library_sha256,
                    "value_dim": self.contract.value_dim,
                    "max_gap_us": self.contract.max_gap_us,
                    "time_unit_us": self.time_unit_us,
                    "time_encoding": "absolute-elapsed-q8-nearest-ties-positive.v1",
                    "drive_encoding": "binary64-to-q12-nearest-ties-positive-missing-zero.v1",
                    "forcing": "current-observation-right-endpoint",
                }
            ),
        )

    @property
    def execution_binding(self):
        return {
            "schema": "hepta.cell.time-execution.v1",
            "episode_id": self.episode_id,
            "contract": asdict(self.contract),
            "start_us": self.start_us,
        }

    def initial_state(self):
        return {
            "schema": STATE_SCHEMA,
            "identity": self.identity.digest,
            "execution_binding": self.execution_binding,
            "available_us": self.start_us,
            "elapsed_ticks_q8": 0,
            "cursor": 0,
            "state_q24": [[0, 0] for _ in self.coefficients],
        }

    def _ticks(self, available_us):
        return (2 * (available_us - self.start_us) * 256 + self.time_unit_us) // (
            2 * self.time_unit_us
        )

    def step(self, payload, state, context):
        wall, cpu = time.perf_counter(), time.process_time()
        initial = self.initial_state()
        if (
            type(state) is not dict
            or set(state) != set(initial)
            or any(
                state[key] != initial[key]
                for key in ("schema", "identity", "execution_binding")
            )
            or context.identity != self.identity
            or context.partition.cell_id != self.cell_id
            or context.partition.run_id != self.episode_id
            or len(self.coefficients) > context.budget.max_work_units
            or type(state["available_us"]) is not int
            or not self.start_us <= state["available_us"] < 2**63
            or type(state["elapsed_ticks_q8"]) is not int
            or state["elapsed_ticks_q8"] != self._ticks(state["available_us"])
            or type(state["cursor"]) is not int
            or not 0 <= state["cursor"] < 2**53 - 1
            or (state["cursor"] == 0 and state != initial)
        ):
            raise CellError(
                "native temporal state differs from its retained run or budget"
            )
        if (
            type(payload) is not dict
            or set(payload) != {"operation", "event"}
            or payload["operation"] != "observe"
        ):
            raise CellError("native temporal component requires an observe event")
        event = payload["event"]
        encoded = self.contract.encode(event, state["available_us"], state["cursor"])
        width = self.contract.value_dim
        values, mask = encoded[:width], encoded[width : 2 * width]
        if any(abs(value) > 1 for value in values):
            raise CellError("native drive values must be in [-1,1]")
        drive = []
        for value in values:
            numerator, denominator = value.as_integer_ratio()
            drive.append((2 * numerator * 4096 + denominator) // (2 * denominator))
        ticks = self._ticks(event["available_us"])
        elapsed = ticks - state["elapsed_ticks_q8"]
        parameters = [
            (*row, drive[2 * index], drive[2 * index + 1])
            for index, row in enumerate(self.coefficients)
        ]
        hidden = self.runtime.step(state["state_q24"], elapsed, parameters)
        next_state = dict(
            state,
            available_us=event["available_us"],
            elapsed_ticks_q8=ticks,
            cursor=state["cursor"] + 1,
            state_q24=hidden,
        )
        output = {
            "state_q24": hidden,
            "state": [[value / STATE_SCALE for value in row] for row in hidden],
            "observed_mask": mask,
            "available_us": event["available_us"],
            "clock_identity": self.contract.clock_identity,
            "elapsed_ticks_q8": ticks,
            "step_ticks_q8": elapsed,
            "execution_binding_digest": digest(self.execution_binding),
            "cost": {
                "native_calls": 1,
                "native_block_steps": len(hidden),
                "wall_seconds": time.perf_counter() - wall,
                "process_cpu_seconds": time.process_time() - cpu,
                "scope": "event validation, quantization, native state step; owner IO excluded",
            },
        }
        return StepResult(output, next_state, len(hidden))
