"""Immutable nominal outputs. Constructors are private to the validated factories."""
from dataclasses import dataclass

D0 = 1 << 24
MAX_N = 1 << 40
MAX_EVENT = (1 << 64) - 1
MAX_CATALOG = 4096
MAX_ID = 96
_SEAL = object()
_CONTEXT_FIELDS = ("task_id", "encoder_id", "model_id", "objective_id")


def context_record(context):
    return dict(zip(_CONTEXT_FIELDS, context))


def made(cls, **fields):
    value = object.__new__(cls)
    for name, field in fields.items():
        object.__setattr__(value, name, field)
    object.__setattr__(value, "_seal", _SEAL)
    return value


def ratio_record(value):
    return None if value is None else [str(value.numerator), str(value.denominator)]


@dataclass(frozen=True, init=False, repr=False, eq=False)
class FrozenEpoch:
    __slots__ = ("_epoch_id", "_context", "_rows", "_functions", "_alpha", "_digest", "_seal")
    _epoch_id: str
    _context: tuple
    _rows: tuple
    _functions: tuple
    _alpha: object
    _digest: str
    _seal: object

    def __init__(self):
        raise TypeError("use freeze_epoch")

    def record(self):
        return dict(schema="hepta.two-moment.epoch.v1", epoch_id=self._epoch_id,
            **context_record(self._context),
            row_ids=list(self._rows), function_ids=list(self._functions),
            R=len(self._rows), J=len(self._functions),
            alpha=ratio_record(self._alpha), catalog_sha256=self._digest,
            declaration="IMMUTABLE_CALLER_DECLARATION",
            frozen_before_data_verified=False, predictable_visits_verified=False,
            function_semantics_verified=False, cross_epoch_alpha_total=None)


@dataclass(frozen=True, init=False, repr=False, eq=False)
class MomentState:
    __slots__ = ("_epoch", "_row", "_function", "_n", "_s1", "_s2",
        "_last_event", "_imported_prefix_n", "_origin", "_limits", "_seal")
    _epoch: FrozenEpoch
    _row: int
    _function: int
    _n: int
    _s1: int
    _s2: int
    _last_event: object
    _imported_prefix_n: int
    _origin: str
    _limits: tuple
    _seal: object

    def __init__(self):
        raise TypeError("use empty_state or import_statistics")

    @property
    def n(self):
        return self._n

    def record(self):
        e = self._epoch
        names = ("N_times_D", "N_times_D_squared", "D_times_S1",
                 "S1_squared", "N_times_S2")
        return dict(schema="hepta.two-moment.state.v1", epoch_id=e._epoch_id,
            **context_record(e._context),
            catalog_sha256=e._digest, R=len(e._rows), J=len(e._functions),
            alpha=ratio_record(e._alpha), row_index=self._row,
            function_index=self._function, row_id=e._rows[self._row],
            function_id=e._functions[self._function], N=str(self._n),
            S1=str(self._s1), S2=str(self._s2),
            last_event_id=None if self._last_event is None else str(self._last_event),
            imported_prefix_N=str(self._imported_prefix_n),
            local_appends=str(self._n - self._imported_prefix_n), origin=self._origin,
            necessary_algebra={k: str(v) for k, v in zip(names, self._limits)},
            observation_denominator=str(D0), maximum_N=str(MAX_N),
            maximum_event_id=str(MAX_EVENT), source_verified=False,
            original_stream_realizability_verified=False)


@dataclass(frozen=True, init=False, repr=False, eq=False)
class MomentBounds:
    __slots__ = ("_state", "_status", "_mean", "_second", "_radius",
        "_mean_interval", "_second_interval", "_tilt", "_stitch", "_seal")
    _state: MomentState
    _status: str
    _mean: object
    _second: object
    _radius: object
    _mean_interval: object
    _second_interval: object
    _tilt: object
    _stitch: object
    _seal: object

    def __init__(self):
        raise TypeError("use enclose_moments")

    @property
    def status(self):
        return self._status

    @property
    def empirical_mean(self):
        return self._mean

    @property
    def empirical_second(self):
        return self._second

    @property
    def radius(self):
        return self._radius

    @property
    def mean_interval(self):
        return self._mean_interval

    @property
    def second_interval(self):
        return self._second_interval

    def record(self):
        interval = lambda x: None if x is None else [ratio_record(v) for v in x]
        keys = ("j", "ell", "ell_left", "ell_target", "q", "D_j",
                "ceil_radicand", "raw_radius_numerator", "raw_radius_denominator")
        return dict(schema="hepta.two-moment.bounds.v1", status=self._status,
            statistics=self._state.record(), empirical_mean=ratio_record(self._mean),
            empirical_second=ratio_record(self._second), radius=ratio_record(self._radius),
            mean_interval=interval(self._mean_interval),
            second_interval=interval(self._second_interval),
            tilt=ratio_record(self._tilt), stitch=None if self._stitch is None else
                {k: str(v) for k, v in zip(keys, self._stitch)},
            variable_range=[["0", "1"], ["1", "1"]],
            target="VISIT_AVERAGE_CONDITIONAL_MOMENTS",
            confidence="CONDITIONAL_ON_FROZEN_PREDICTABLE_TRUE_STREAM",
            future_moment_drift=None, cross_epoch_alpha_total=None,
            ndu_or_p256_evaluated=False, scheme="STITCHED_ONLY")
