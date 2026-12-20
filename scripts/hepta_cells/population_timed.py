"""Event-time execution with separate model and per-run population bindings.

The existing timed v1 component remains unchanged. This explicit population
adapter shares one model version across runs while retaining each run's clock,
origin and episode in state. It resets state on model adoption; it does not
migrate a live stream, authenticate a clock or implement a continuous-time flow.
"""

import time
from dataclasses import asdict, replace

from .component_types import CellError, ComponentIdentity, StepResult, digest

IMPLEMENTATION = "hepta.population-timed.v1"
STATE_SCHEMA = "hepta.cell.population-timed-state.v1"


class PopulationTimedComponent:
    """Use one GRU/diagonal model with immutable, distinct execution bindings.

    ``contract`` and ``start_us`` are host declarations. A recovering loader
    must reconstruct them from the retained request binding, not the current
    wall clock. The actual event-time encoding is the existing TimeContract.
    """

    def __init__(self, kernel, bundle, episode_id, contract, start_us):
        from .stem_contract import TimeContract, TimedTemporalComponent

        if type(contract) is not TimeContract:
            raise CellError("population time requires the canonical TimeContract")
        self._timed = TimedTemporalComponent(
            kernel, bundle, episode_id, contract, start_us
        )

    @property
    def kernel(self):
        return self._timed.inner.kernel

    @property
    def bundle(self):
        return self._timed.inner.bundle

    @property
    def episode_id(self):
        return self._timed.inner.episode_id

    @property
    def identity(self):
        contract = self._timed.contract
        return ComponentIdentity(
            IMPLEMENTATION,
            self._timed.inner.identity.bundle_digest,
            configuration_digest=digest(
                {
                    "encoding": "values-mask-elapsed-seconds.v1",
                    "value_dim": contract.value_dim,
                    "max_gap_us": contract.max_gap_us,
                }
            ),
        )

    @property
    def execution_binding(self):
        return {
            "schema": "hepta.cell.time-execution.v1",
            "episode_id": self.episode_id,
            "contract": asdict(self._timed.contract),
            "start_us": self._timed.start_us,
        }

    def initial_state(self):
        return {
            "schema": STATE_SCHEMA,
            "identity": self.identity.digest,
            "execution_binding": self.execution_binding,
            "timed": self._timed.initial_state(),
        }

    def step(self, payload, state, context):
        wall, cpu = time.perf_counter(), time.process_time()
        if (
            type(state) is not dict
            or set(state) != {"schema", "identity", "execution_binding", "timed"}
            or state["schema"] != STATE_SCHEMA
            or state["identity"] != self.identity.digest
            or state["execution_binding"] != self.execution_binding
            or context.identity != self.identity
        ):
            raise CellError("timed state differs from its model or execution binding")
        result = self._timed.step(
            payload,
            state["timed"],
            replace(context, identity=self._timed.identity),
        )
        output = dict(
            result.output,
            execution_binding_digest=digest(self.execution_binding),
        )
        output["cost"] = dict(
            output["cost"],
            wall_seconds=time.perf_counter() - wall,
            process_cpu_seconds=time.process_time() - cpu,
            scope="population binding, time encoding and kernel; owner IO excluded",
        )
        return StepResult(output, dict(state, timed=result.state), result.work_units)


def execution_binding(component):
    """Only explicitly admitted timed classes have a separate run binding."""
    from .native_parameter_observations import NativeParameterCandidate
    from .native_temporal_component import NativeTemporalComponent
    from .parameterized_native_temporal import ParameterizedNativeTemporalComponent

    if type(component) in (
        PopulationTimedComponent,
        NativeTemporalComponent,
        ParameterizedNativeTemporalComponent,
        NativeParameterCandidate,
    ):
        return component.execution_binding
    return None


def check_retained_time(binding, state, run_id):
    """Check the saved per-request binding against the actual owner state."""
    from .native_temporal_component import IMPLEMENTATION as NATIVE_IMPLEMENTATION
    from .native_temporal_component import STATE_SCHEMA as NATIVE_STATE_SCHEMA
    from .native_temporal_parameters import IMPLEMENTATION as PARAMETER_IMPLEMENTATION
    from .native_temporal_parameters import STATE_SCHEMA as PARAMETER_STATE_SCHEMA

    schemas = {
        IMPLEMENTATION: STATE_SCHEMA,
        NATIVE_IMPLEMENTATION: NATIVE_STATE_SCHEMA,
        PARAMETER_IMPLEMENTATION: PARAMETER_STATE_SCHEMA,
    }
    implementation = binding["identity"]["implementation"]
    if implementation not in schemas:
        if "execution_binding" in binding:
            raise CellError("untimed request has an unexpected execution binding")
        return
    saved = binding.get("execution_binding")
    if (
        type(saved) is not dict
        or set(saved) != {"schema", "episode_id", "contract", "start_us"}
        or saved["schema"] != "hepta.cell.time-execution.v1"
        or saved["episode_id"] != run_id
        or type(state) is not dict
        or state.get("schema") != schemas[implementation]
        or state.get("identity") != binding["identity_digest"]
        or state.get("execution_binding") != saved
    ):
        raise CellError("request has lost its original time execution binding")
