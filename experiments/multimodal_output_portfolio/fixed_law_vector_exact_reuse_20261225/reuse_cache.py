"""Owner-local exact numerical reuse; risk arithmetic and witnesses never cached."""
from dataclasses import asdict, dataclass
from fractions import Fraction
import hashlib
import struct
from reuse_dependencies import reference

ref = reference()


def words(values):
    return tuple(struct.pack(">d", value).hex() for value in values)


def numeric_key(binding, history, action, nominal, values, coefficients, bounds):
    return (binding, history, action.action_id,
            tuple((Fraction(p).numerator, Fraction(p).denominator) for p in nominal),
            tuple(p > 0 for p in nominal), words(action.features),
            words((coefficients.rho, coefficients.cubic, coefficients.amplitude)),
            None if coefficients.raw is None else words(coefficients.raw),
            words((bounds.lower, bounds.upper, action.current_ndu_fee)),
            tuple(None if p == 0 else words((v,))[0] for p, v in zip(nominal, values)))


@dataclass(frozen=True, slots=True)
class Entry:
    key: tuple
    first_ordinal: int
    value: float
    diagnostic: tuple
    step: object


class _Invocation:
    def __init__(self, driver, coefficients, features, ledger, trace, ordinal):
        self._driver, self._coefficients, self._features = driver, coefficients, features
        self._ledger, self._trace, self._ordinal = ledger, trace, ordinal
        self.REFERENCE_BOX, self.step = driver.REFERENCE_BOX, None

    def coefficients_from_features(self, features):
        if words(features) != self._features:
            raise AssertionError("The inherited backup changed its coefficient input")
        return self._coefficients

    def implicit_bernoulli(self, *args):
        self._ledger["actual_kernel_attempts"] += 1
        self._trace.emit("before_actual_kernel", ordinal=self._ordinal, ledger=dict(self._ledger))
        self.step = self._driver.implicit_bernoulli(*args)
        self._ledger["actual_kernel_completed"] += 1
        self._trace.emit("actual_kernel_returned", ordinal=self._ordinal, step=asdict(self.step),
                         ledger=dict(self._ledger))
        return self.step

    def subtract_current_fee(self, step, fee):
        return self._driver.subtract_current_fee(step, fee)


class NumericalCache:
    def __init__(self, execution, admitted, driver, ledger, trace):
        self._binding = (execution.key, admitted.model_id, ref.kernel.SHA, driver.PROFILE)
        self._admitted, self._driver = admitted, driver
        self._ledger, self._trace = ledger, trace
        self._entries, self._coefficients = {}, {}

    def backup(self, node_id, action, nominal, children, ordinal):
        history = self._admitted.histories[node_id]
        action_key = (node_id, action.action_id, words(action.features))
        if action_key not in self._coefficients:
            self._ledger["actual_coefficient_attempts"] += 1
            self._trace.emit("before_actual_coefficients", ordinal=ordinal, features=action.features)
            self._coefficients[action_key] = self._driver.coefficients_from_features(action.features)
            self._ledger["actual_coefficient_completed"] += 1
        coefficients = self._coefficients[action_key]
        values = tuple(None if p == 0 else child.utility for p, child in zip(nominal, children))
        key = numeric_key(self._binding, (node_id, history.path), action, nominal, values,
                          coefficients, self._driver.REFERENCE_BOX)
        digest = hashlib.sha256(repr(key).encode("utf-8")).hexdigest()
        if key in self._entries:
            entry = self._entries[key]
            self._ledger["cache_hits"] += 1
            self._trace.emit("numerical_cache_hit", ordinal=ordinal, key_sha256=digest,
                             first_successful_ordinal=entry.first_ordinal, ledger=dict(self._ledger))
            return entry.value, dict(entry.diagnostic)
        self._ledger["actual_backup_attempts"] += 1
        self._trace.emit("before_actual_backup", ordinal=ordinal, key_sha256=digest, key=key,
                         ledger=dict(self._ledger))
        invocation = _Invocation(self._driver, coefficients, words(action.features),
                                 self._ledger, self._trace, ordinal)
        value, diagnostic = ref.kernel.backup(invocation, action, nominal, children)
        self._ledger["actual_backup_completed"] += 1
        if invocation.step is None:
            raise AssertionError("A miss did not execute the inherited implicit kernel")
        # The caller still performs the original post-backup box guard on every logical row.
        if ref.admission.BOX[0] <= value <= ref.admission.BOX[1]:
            self._entries[key] = Entry(key, ordinal, value, tuple(diagnostic.items()), invocation.step)
            self._ledger["cache_entries"] += 1
        return value, diagnostic

    def snapshot(self):
        return tuple(self._entries.values())
