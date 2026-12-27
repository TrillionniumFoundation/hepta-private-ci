"""Optional full-width HCSN shared latent port; no new role heads or training."""
import copy
from dataclasses import asdict, replace
import math
import platform
import time
from types import MappingProxyType

import torch

from checkpoint_runtime import CheckpointRuntime, digest_json, execution_profile, hash_file
from runtime_contract import (
    ContractError, EventClock, EventEnvelope, FeatureBinding, MAX_SHARED_CELLS,
    MAX_SHARED_WIDTH, Q24, _id, export_shared_readout, q24_vector,
)

SCHEMA = 'hepta.hcsn.shared-latent-runtime.v1'
TRANSFORMS = ('raw_hidden_v1', 'tanh_unit_v1')


def latent_profile(width, transform):
    if transform not in TRANSFORMS:
        raise ContractError('unknown explicit latent transform')
    if not isinstance(width, int) or isinstance(width, bool) or not 1 <= width <= MAX_SHARED_WIDTH:
        raise ContractError('full hidden width must be within shared_encoder 1..4096')
    return dict(schema='hepta.hcsn.full-hidden-export.v1', width=width,
        transform=transform, input='complete final hidden vector; no selected coordinates or projection',
        raw_units='dimensionless learned residual coordinates',
        exported_units='raw hidden coordinates' if transform == 'raw_hidden_v1' else 'tanh of raw hidden coordinates',
        computation='float64 host values unchanged' if transform == 'raw_hidden_v1' else 'Python math.tanh of float64 host values',
        python_version=platform.python_version(), q24_rounding='nearest_even', q24_range_abs=8,
        silent_clipping=False, trained_heads_on_exported_profile=[],
        role_head_requirement='train and validate each role head on this exact exported schema/profile',
        bitwise_equivalence_across_profiles=False)


def transform_latent(values, transform):
    values = tuple(values)
    if any(not math.isfinite(value) for value in values):
        raise ContractError('nonfinite latent coordinate')
    if transform == 'raw_hidden_v1':
        return values
    if transform == 'tanh_unit_v1':
        return tuple(math.tanh(value) for value in values)
    raise ContractError('unknown explicit latent transform')


class SharedLatentSession:
    """One event forward exports all hidden coordinates and original heads.

    The checkpoint facade verifies actual tensor/source hashes before creation.
    Low-level callers must supply equivalently verified immutable weights.
    Version checks detect ordinary mutation, not hostile Python code. Failure
    never commits state or time, and no legacy port is widened.
    """
    def __init__(self, model, binding: FeatureBinding, *, transform='raw_hidden_v1'):
        if binding.port != 'shared_encoder_v1':
            raise ContractError('full latent export requires the shared_encoder_v1 port')
        if model.config.input_dim != binding.input_width or model.config.width != binding.output_width:
            raise ContractError('binding must declare exact input and complete hidden widths')
        self.latent_profile = latent_profile(model.config.width, transform)
        self._latent_profile_digest = digest_json(self.latent_profile)
        self.model, self.binding, self.transform = model, binding, transform
        self.clock, self._state = EventClock(), None
        self._versions = tuple((id(value), value._version) for value in model.parameters())
        self._config = asdict(model.config)
        self._execution_profile = execution_profile(model, scan_mode=model.config.scan_mode)

    def _check_model(self):
        if digest_json(self.latent_profile) != self._latent_profile_digest or self.transform != self.latent_profile['transform']:
            raise ContractError('latent export profile changed inside a generation')
        if tuple((id(value), value._version) for value in self.model.parameters()) != self._versions:
            raise ContractError('model weights changed inside a bound latent generation')
        if asdict(self.model.config) != self._config or execution_profile(self.model,
                scan_mode=self.model.config.scan_mode) != self._execution_profile:
            raise ContractError('model configuration or numerical profile changed')

    def forward(self, event: EventEnvelope, input_q24, cell_ids):
        self._check_model()
        if event.binding != self.binding:
            raise ContractError('event differs from full-latent feature binding')
        elapsed = self.clock.check(event)
        values = q24_vector(input_q24, maximum_width=MAX_SHARED_WIDTH)
        if len(values) != self.binding.input_width:
            raise ContractError('input width mismatch')
        cells = tuple(cell_ids)
        if not 1 <= len(cells) <= MAX_SHARED_CELLS or len(set(cells)) != len(cells):
            raise ContractError('shared invocation requires 1..4096 unique cells')
        for cell in cells:
            _id(cell, 'cell_id')
        parameter = next(self.model.parameters())
        tensor = torch.tensor(values, device=parameter.device, dtype=torch.float64).div(Q24)
        tensor = tensor.to(parameter.dtype).reshape(1, 1, -1)
        # A private prestate protects committed state even if an extension fails
        # after mutating its input. The frozen HCSN core itself is functional.
        state = None if self._state is None else tuple(tuple(value.clone() for value in layer) for layer in self._state)
        if parameter.device.type == 'cuda':
            torch.cuda.synchronize(parameter.device)
        started = time.perf_counter_ns()
        with torch.no_grad():
            output = self.model(tensor, state=state)
        if parameter.device.type == 'cuda':
            torch.cuda.synchronize(parameter.device)
        latency = (time.perf_counter_ns() - started + 999) // 1000
        self._check_model()
        hidden = output['hidden']
        if tuple(hidden.shape) != (1, 1, self.binding.output_width):
            raise ContractError('model did not return complete declared hidden vector')
        raw = tuple(hidden[0, 0].to(torch.float64).cpu().tolist())
        shared = export_shared_readout(event, transform_latent(raw, self.transform), cells)
        heads = {}
        for name, spec in self.model.config.heads.items():
            value = output['heads'][name]
            if tuple(value.shape) != (1, 1, spec['dim']) or not torch.isfinite(value).all():
                raise ContractError('invalid legacy head shape or values')
            heads[name] = tuple(value[0, 0].to(torch.float64).cpu().tolist())
        if len(output['state']) != self.model.config.layers:
            raise ContractError('invalid number of next-state layers')
        next_state = []
        for layer in output['state']:
            if len(layer) != 2 or any(tuple(value.shape) != (1, self.model.config.width) or
                    not torch.isfinite(value).all() for value in layer):
                raise ContractError('invalid next-state shape or values')
            next_state.append(tuple(value.detach().clone() for value in layer))
        self.clock.commit(event)
        self._state = tuple(next_state)
        return MappingProxyType(dict(shared=shared, heads=MappingProxyType(heads),
            raw_latent=raw, latent_profile=MappingProxyType(self.latent_profile),
            elapsed_seconds=elapsed, model_latency_micros=latency,
            resident_bytes=None, transient_allocation_bytes=None,
            status='research_shared_latent_output', native_owner_receipt=None))


class CheckpointLatentRuntime(CheckpointRuntime):
    """Verified v1 weights, optional full latent, unchanged legacy 4/4/1 logic.

    The inherited step checks source clocks, inverses USD normalization and
    exports legacy drive/prediction before its outer transactional commit. Its
    replacement session calls the original model exactly once. The v1 source
    and original CheckpointRuntime class are unchanged.
    """
    def __init__(self, path, *, transform='raw_hidden_v1', **kwargs):
        super().__init__(path, **kwargs)
        self._configure_latent(transform)

    @classmethod
    def from_verified_runtime(cls, runtime: CheckpointRuntime, *, transform='raw_hidden_v1'):
        if type(runtime) is not CheckpointRuntime:
            raise ContractError('an original verified checkpoint runtime is required')
        if tuple((id(value), value._version) for value in runtime.model.parameters()) != runtime._weight_versions:
            raise ContractError('verified weights were modified')
        result = cls.__new__(cls)
        result.__dict__ = runtime.__dict__.copy()
        result._configure_latent(transform)
        return result

    def _configure_latent(self, transform):
        self.latent_profile = latent_profile(self.model.config.width, transform)
        self.latent_profile_digest = digest_json(self.latent_profile)
        source_hash = hash_file(__file__)
        parent_binding = asdict(self.binding)
        output_schema = dict(schema=SCHEMA, shared=self.latent_profile,
            legacy_representation=dict(drive=4, prediction=4, unchanged=True),
            unsupported=('action', 'uncertainty', 'confidence', 'untrained_role_heads'))
        self.binding = replace(self.binding, output_width=self.model.config.width,
            port='shared_encoder_v1', output_schema_digest=digest_json(output_schema),
            encoder_digest=digest_json(dict(parent_binding=parent_binding, source_sha256=source_hash,
                latent_profile=self.latent_profile, execution_profile_digest=self.profile_digest)))
        self.session = SharedLatentSession(self.model, self.binding, transform=transform)
        self._observed_time = self._origin_observed_time = None
        self.manifest = dict(self.manifest, schema=SCHEMA, binding=asdict(self.binding),
            latent_profile=self.latent_profile, latent_profile_digest=self.latent_profile_digest,
            latent_runtime_source_sha256=source_hash, legacy_heads_unchanged=True,
            no_new_role_training=True)

    def new_session(self):
        self.session._check_model()
        result = copy.copy(self)
        result.session = SharedLatentSession(self.model, self.binding, transform=self.session.transform)
        result._observed_time = result._origin_observed_time = None
        return result

    def step(self, *args, **kwargs):
        if digest_json(self.latent_profile) != self.latent_profile_digest:
            raise ContractError('latent profile changed; load a separately bound adapter')
        result = super().step(*args, **kwargs)
        result.update(schema=SCHEMA, latent_profile_digest=self.latent_profile_digest,
            shared_output_width=self.binding.output_width,
            shared_output_schema_digest=self.binding.output_schema_digest,
            shared_encoder_digest=self.binding.encoder_digest,
            new_role_heads_trained=False)
        return result
