"""Research-only admission for the pinned HCSN Q24 two-state operator.

The edited parameters are drive/time preactivations, not dense network weights.
A state transition updates both coordinates from explicitly aged old states.
This owner is in-process; it does not adopt a HeptaRuntime slot.
"""
from dataclasses import dataclass, replace
from fractions import Fraction
from threading import Lock

from research.cell_federation.circuit_admission.affine_admission import (
    AffineContract, AffineMap, admit_affine_edit,
)
from .native_renewal import Q, prepare, quantize


def profile_contract():
    """Units: normalized b/ready fractions; centered box [-1/2,1/2]^2."""
    return AffineContract(
        name="hcsn-preactivation-q24-transition-v1",
        coordinates=("centered_boundary_fraction", "centered_ready_fraction"),
        weights=(1, 1), radius=Fraction(1, 2),
        gain_upper=((Fraction(7, 10), Fraction(1, 20)), (0, Fraction(3, 4))),
        H=1, D=2, P=2, epsilon=Fraction(1, 2*Q), error_budget=Fraction(1, 16),
    )


@dataclass(frozen=True)
class RenewalVersion:
    parameters: tuple
    coefficients: tuple
    affine: AffineMap


def prepared_version(contract, drive, time_pre, parent=None):
    """Use the repository's real scalar preparation, then its exact floor rule."""
    controls = (drive, time_pre)
    if any(type(x) not in (int, float) or not -32 <= x <= 32 for x in controls):
        raise ValueError("finite preactivations in [-32,32] required")
    controls = tuple(float(x) for x in controls)
    words = quantize(prepare(*controls))
    db, g, rb, da, ra = (Fraction(x, Q) for x in words)
    affine = AffineMap(
        contract_identity=contract.identity, coordinates=contract.coordinates,
        generation=0 if parent is None else parent.affine.generation+1,
        parent_identity=None if parent is None else parent.affine.identity,
        matrix=((db, g), (0, da)),
        bias=(rb+(db+g-1)/2, ra+(da-1)/2),
    )
    return RenewalVersion(controls, words, affine)


@dataclass(frozen=True)
class SessionSnapshot:
    transition: int
    active: RenewalVersion
    staged: object
    state: tuple
    poisoned: bool


@dataclass(frozen=True)
class Transition:
    index: int
    logical: RenewalVersion
    executed: RenewalVersion
    parameter_transition: int
    state_indices: tuple
    prestate: tuple
    read_state: tuple
    next_state: tuple
    rounding_errors: tuple


class RenewalEditSession:
    """Serialize staging and transitions under one fixed, bounded contract.

    At next transition k, active is the last completed map F_(k-1), or the
    initial anchor at k=0. Every staged endpoint is checked against that anchor.
    Replacing a staged proposal never creates another exposed generation.
    A rejected proposal retains both the active and the previous staged map.

    advance chooses logical F_k, but executes F_(k-P_age) on x_(k-D_age).
    P_age and D_age count transitions, regardless of generation equality.
    The native provider must retain its raw returns before returning here.
    """
    def __init__(self, backend, initial=(3*Q//8, 5*Q//8), drive=0., time_pre=0.):
        self._lock = Lock()
        self._contract = profile_contract()
        self._backend = backend
        if (type(initial) is not tuple or len(initial) != 2
                or any(type(x) is not int or not 0 <= x <= Q for x in initial)):
            raise ValueError("two integer Q24 initial states required")
        self._active = prepared_version(self.contract, drive, time_pre)
        check = replace(self._active.affine, generation=1,
                        parent_identity=self._active.affine.identity)
        verdict = admit_affine_edit(self.contract, self._active.affine, check)
        if not verdict.accepted:
            raise ValueError("initial map outside contract: "+",".join(verdict.rejection_codes))
        self._staged = None
        self._clock = 0
        self._states = {0: initial}
        self._maps = {}
        self._poisoned = False

    @property
    def contract(self):
        return self._contract

    def _snapshot(self):
        return SessionSnapshot(self._clock, self._active, self._staged,
                               self._states[self._clock], self._poisoned)

    def snapshot(self):
        with self._lock:
            return self._snapshot()

    def _check_snapshot(self, expected):
        if self._poisoned:
            raise RuntimeError("session_poisoned")
        if type(expected) is not SessionSnapshot or expected != self._snapshot():
            raise ValueError("stale_session_snapshot")

    def stage(self, drive, time_pre, *, expected):
        """Admit the complete next endpoint; a verdict alone never advances k."""
        with self._lock:
            self._check_snapshot(expected)
            proposed = prepared_version(self.contract, drive, time_pre, self._active)
            verdict = admit_affine_edit(self.contract, self._active.affine, proposed.affine)
            if verdict.accepted:
                self._staged = proposed
            return verdict

    def advance(self, *, state_ages, parameter_age, expected):
        """Commit one complete transition, or latch a failed backend permanently."""
        with self._lock:
            self._check_snapshot(expected)
            k = self._clock
            if (type(state_ages) is not tuple or len(state_ages) != 2
                    or any(type(age) is not int or not 0 <= age <= min(k, self.contract.D)
                           for age in state_ages)):
                raise ValueError("state_age_outside_transition_contract")
            if (type(parameter_age) is not int
                    or not 0 <= parameter_age <= min(k, self.contract.P)):
                raise ValueError("parameter_age_outside_transition_contract")
            logical = self._staged or self._active
            parameter_transition = k-parameter_age
            executed = logical if parameter_age == 0 else self._maps[parameter_transition]
            indices = tuple(k-age for age in state_ages)
            reads = tuple(self._states[indices[i]][i] for i in range(2))
            location = dict(transition=k, logical_generation=logical.affine.generation,
                            executed_generation=executed.affine.generation,
                            parameter_transition=parameter_transition, state_indices=indices)
            try:
                result = self._backend.step(reads, executed.coefficients, location=location)
                if (type(result) is not tuple or len(result) != 2
                        or any(type(x) is not int or not 0 <= x <= Q for x in result)):
                    raise ArithmeticError("backend_state_domain")
                db, g, rb, da, ra = executed.coefficients
                numerators = (db*reads[0]+g*reads[1]+rb*Q, da*reads[1]+ra*Q)
                errors = tuple(Fraction(result[i], Q)-Fraction(numerators[i], Q*Q)
                               for i in range(2))
                if any(abs(e) > self.contract.epsilon for e in errors):
                    raise ArithmeticError("backend_rounding_error_budget")
                if result != tuple((n+Q//2)//Q for n in numerators):
                    raise ArithmeticError("backend_rounding_rule")
                step = Transition(k, logical, executed, parameter_transition, indices,
                                  self._states[k], reads, result, errors)
                # The complete result is validated before publishing either state or map.
                self._maps[k] = logical
                self._states[k+1] = result
                self._active, self._staged, self._clock = logical, None, k+1
                self._states = {t: x for t, x in self._states.items()
                                if t >= self._clock-self.contract.D}
                self._maps = {t: f for t, f in self._maps.items()
                              if t >= self._clock-self.contract.P}
                return step
            except BaseException:
                self._poisoned = True
                raise
