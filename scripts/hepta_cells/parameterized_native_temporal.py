"""One parameter-artifact-bound HIA block with original event-time execution.

The existing frozen component and native library are unchanged. This distinct
component reuses their real forward path; it does not fit parameters, grant
qualification, or migrate live state. Population registration is a separate step.
"""

from .component_types import CellError
from .native_temporal_component import NativeTemporalComponent
from .native_temporal_parameters import STATE_SCHEMA, NativeTemporalParameters
from .native_temporal_runtime import NativeTemporalRuntime
from .stem_contract import TimeContract


class ParameterizedNativeTemporalComponent(NativeTemporalComponent):
    def __init__(self, runtime, cell_id, parameters, episode_id, contract, start_us):
        if (
            type(parameters) is not NativeTemporalParameters
            or type(runtime) is not NativeTemporalRuntime
            or type(contract) is not TimeContract
        ):
            raise CellError(
                "parameterized HIA requires exact artifact and runtime types"
            )
        parameters.record()
        if (
            runtime.library_sha256 != parameters.library_sha256
            or contract.value_dim != 2
            or contract.max_gap_us != parameters.max_gap_us
        ):
            raise CellError(
                "actual native library or time profile differs from parameters"
            )
        self.parameters = parameters
        super().__init__(
            runtime,
            cell_id,
            parameters.coefficients_q8,
            episode_id,
            contract,
            start_us,
            parameters.time_unit_us,
        )

    @property
    def identity(self):
        if type(self.parameters) is not NativeTemporalParameters:
            raise CellError("native parameter artifact type changed")
        parameters = self.parameters
        parameters.record()
        if (
            type(self.runtime) is not NativeTemporalRuntime
            or self.runtime.library_sha256 != parameters.library_sha256
            or type(self.coefficients) is not tuple
            or len(self.coefficients) != 1
            or type(self.coefficients[0]) is not tuple
            or any(type(value) is not int for value in self.coefficients[0])
            or self.coefficients != parameters.coefficients_q8
            or type(self.contract) is not TimeContract
            or type(self.contract.value_dim) is not int
            or self.contract.value_dim != 2
            or type(self.contract.max_gap_us) is not int
            or self.contract.max_gap_us != parameters.max_gap_us
            or type(self.time_unit_us) is not int
            or self.time_unit_us != parameters.time_unit_us
        ):
            raise CellError(
                "actual HIA execution no longer matches its parameter artifact"
            )
        return parameters.component_identity

    def initial_state(self):
        state = super().initial_state()
        state["schema"] = STATE_SCHEMA
        return state
