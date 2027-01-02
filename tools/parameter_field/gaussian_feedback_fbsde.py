"""Matched semantic feedback with the same analytic decoupling field.

The additional fixed matrix changes the forward process. A matched driver
preserves the field equation. This is a declared equation family, not a
solver for arbitrary independently supplied drift/driver coefficients.
"""

from dataclasses import dataclass
import json

import numpy as np

from gaussian_decoupling_field import GaussianField, MAX_ARTIFACT_BYTES, MAX_QUERY_TERMS


SCHEMA = 'hepta.gaussian-feedback-fbsde.v1'
FAMILY = 'gaussian-analytic-semantic-feedback-fbsde-v1'
NUMERIC_PROFILE = 'numpy-binary64-compensated-feedback-v1'


def _finite_array(value, shape_tail, name):
    array = np.asarray(value)
    if array.dtype.kind not in 'iuf' or array.ndim != len(shape_tail) + 1:
        raise ValueError(name + ' has an invalid type or rank')
    if array.shape[1:] != shape_tail or not len(array) or array.size > MAX_QUERY_TERMS:
        raise ValueError(name + ' has an invalid shape or work budget')
    array = np.asarray(array, dtype=np.float64)
    if not np.isfinite(array).all():
        raise ValueError(name + ' is not finite')
    return array


@dataclass(frozen=True)
class GaussianFeedbackField:
    base: GaussianField
    feedback_matrix: np.ndarray

    def __post_init__(self):
        if not isinstance(self.base, GaussianField):
            raise TypeError('feedback requires the registered Gaussian base field')
        matrix = np.asarray(self.feedback_matrix)
        shape = (self.base.centers.shape[1], self.base.readout.shape[1])
        if matrix.dtype.kind not in 'iuf' or matrix.shape != shape:
            raise ValueError('feedback matrix must have shape state_dimension x semantic_dimension')
        matrix = np.array(matrix, dtype=np.float64, copy=True)
        if not np.isfinite(matrix).all():
            raise ValueError('feedback matrix must be finite')
        matrix.setflags(write=False)
        object.__setattr__(self, 'feedback_matrix', matrix)

    @property
    def state_dimension(self):
        return self.base.centers.shape[1]

    @property
    def semantic_dimension(self):
        return self.base.readout.shape[1]

    def _force(self, value):
        total = self.state_dimension + self.semantic_dimension
        value = _finite_array(value, (total,), 'backward value')
        force = value[:, self.state_dimension:] @ self.feedback_matrix.T
        if not np.isfinite(force).all():
            raise ValueError('semantic force is not representable')
        return value, force

    def drift_from_y(self, value):
        value, force = self._force(value)
        drift = -self.base.nu * value[:, :self.state_dimension] + force
        if not np.isfinite(drift).all():
            raise ValueError('feedback drift is not representable')
        return drift

    def driver(self, value, noise):
        value, force = self._force(value)
        noise = _finite_array(noise, (value.shape[1], self.state_dimension), 'backward noise')
        if len(noise) != len(value):
            raise ValueError('backward value and noise have different batch sizes')
        result = -np.einsum('nqd,nd->nq', noise, force) / self.base.sigma
        if not np.isfinite(result).all():
            raise ValueError('matched driver is not representable')
        return result

    def evaluate(self, time, inputs):
        base = self.base.evaluate(time, inputs)
        value = np.concatenate((base['control_u'], base['semantic_u']), axis=1)
        return {'control_u': base['control_u'], 'semantic_u': base['semantic_u'],
                'drift': self.drift_from_y(value), 'base_potential': base['potential']}

    def noise_fields(self, time, inputs):
        return self.base.noise_fields(time, inputs)

    def coefficients(self, time, inputs):
        values = self.evaluate(time, inputs)
        noise = self.noise_fields(time, inputs)
        value = np.concatenate((values['control_u'], values['semantic_u']), axis=1)
        z = np.concatenate((noise['control_z'], noise['semantic_z']), axis=1)
        return {'value': value, 'drift': values['drift'], 'z': z, 'driver': self.driver(value, z)}

    def with_base(self, base):
        return GaussianFeedbackField(base, self.feedback_matrix)

    def to_dict(self):
        return {'schema': SCHEMA, 'family': FAMILY, 'numeric_profile': NUMERIC_PROFILE,
                'base_field': self.base.to_dict(), 'feedback_matrix': self.feedback_matrix.tolist()}

    def to_json(self):
        text = json.dumps(self.to_dict(), sort_keys=True, separators=(',', ':'), allow_nan=False)
        if len(text.encode()) > MAX_ARTIFACT_BYTES:
            raise ValueError('feedback field exceeds the artifact budget')
        return text

    @classmethod
    def from_dict(cls, obj):
        keys = {'schema', 'family', 'numeric_profile', 'base_field', 'feedback_matrix'}
        if not isinstance(obj, dict) or set(obj) != keys:
            raise ValueError('feedback artifact keys do not match the schema')
        if (obj['schema'], obj['family'], obj['numeric_profile']) != (SCHEMA, FAMILY, NUMERIC_PROFILE):
            raise ValueError('feedback identity/profile is unsupported')
        return cls(GaussianField.from_dict(obj['base_field']), obj['feedback_matrix'])

    @classmethod
    def from_json(cls, text):
        if not isinstance(text, str) or len(text.encode()) > MAX_ARTIFACT_BYTES:
            raise ValueError('invalid or oversized feedback JSON')

        def unique(pairs):
            result = {}
            for key, value in pairs:
                if key in result:
                    raise ValueError('duplicate feedback JSON key')
                result[key] = value
            return result

        return cls.from_dict(json.loads(text, object_pairs_hook=unique))
