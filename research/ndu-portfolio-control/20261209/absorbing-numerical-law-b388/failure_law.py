"""Explicit NEW numerical-failure law; never reinterpret the old v5 results.

This pure interface creates tagged outcomes, not fabricated media. Actual
neural primitives and real media persistence require a separately qualified
adapter. Bounded primitive execution is an explicit mathematical contract.
"""

from dataclasses import dataclass, asdict
from fractions import Fraction as F
import hashlib
import json

from proper_kernel import Interval, rational


SCHEMA = "hepta.fixed-three-clock.numerical-absorbing-law.v1"
REGISTERED_CODES = ("nonfinite_numeric_value", "numeric_domain_rejection", "numeric_solver_exhausted", "algorithmic_fuel_exhausted")
FUEL_SITES = ("encode", "core1", "core2", "core3", "terminal")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


@dataclass(frozen=True)
class Profile:
    """Bounds on primitive WORK, not wall-clock deadlines or measured duration."""
    encode_fuel: int
    core_fuel: int
    terminal_fuel: int
    numerical_site_registry_sha256: str
    primitive_contract_sha256: str
    income: tuple = (F(1, 16),) * 3
    beta: tuple = (F(1),) * 3

    def __post_init__(self):
        require(all(type(n) is int and n >= 1 for n in (self.encode_fuel, self.core_fuel, self.terminal_fuel)),
                "Every registered primitive needs a finite positive operation-fuel bound")
        require(self.income == (F(1, 16),) * 3 and self.beta == (F(1),) * 3,
                "This profile has exactly three fixed logical preference clocks")
        for value in (self.numerical_site_registry_sha256, self.primitive_contract_sha256):
            require(isinstance(value, str) and len(value) == 64 and all(c in "0123456789abcdef" for c in value),
                    "Freeze every recognized numerical site and primitive totality contract")

    def specification(self):
        return {"schema": SCHEMA, "income": list(map(str, self.income)), "beta": list(map(str, self.beta)),
                "logical_clocks": 3, "encode_fuel": self.encode_fuel, "core_fuel": self.core_fuel,
                "terminal_fuel": self.terminal_fuel, "allowed_rejection_codes": list(REGISTERED_CODES),
                "required_algorithmic_fuel_sites": list(FUEL_SITES),
                "numerical_site_registry_sha256": self.numerical_site_registry_sha256,
                "primitive_contract_sha256": self.primitive_contract_sha256,
                "failure_terminal_inverse": "1", "target_failure_mass": "0",
                "absorbed_transition": "identity state, zero new generator calls, ORIGINAL remaining clock preference",
                "physical_IO_and_protocol_errors_are_measurement_aborts": True}


class NumericalRejection(Exception):
    """Only reviewed numerical sites may raise this typed outcome.

An adapter must NOT catch every ValueError/Exception and relabel it as this.
"""
    def __init__(self, code, site):
        self.code, self.site = code, site
        super().__init__(code + " at " + site)


class MeasurementAbort(Exception):
    """Persistence/identity/transport errors abort observation, not output law."""


class Fuel:
    def __init__(self, maximum, site):
        require(type(maximum) is int and maximum >= 1 and isinstance(site, str) and site,
                "A finite registered operation budget and site are required")
        self.maximum, self.used, self.site = maximum, 0, site

    def spend(self, units=1):
        require(type(units) is int and units >= 1, "Fuel units are positive registered integer work")
        if self.used + units > self.maximum:
            raise NumericalRejection("algorithmic_fuel_exhausted", self.site)
        self.used += units


@dataclass(frozen=True)
class Failure:
    code: str
    site: str
    primitive: str
    logical_clock: int
    fuel_used: int
    fuel_maximum: int
    model_sha256: str
    public_sha256: str
    profile_sha256: str


@dataclass(frozen=True)
class Outcome:
    """A mathematical generated outcome, not a claim that files were written."""
    kind: str
    observation: object = None
    failure: object = None

    def __post_init__(self):
        require(self.kind in ("normal", "numerical_failure"), "Unknown outcome tag")
        if self.kind == "normal":
            require(self.observation is not None and self.failure is None, "A normal outcome needs the true complete native payload")
        else:
            require(self.observation is None and isinstance(self.failure, Failure), "Failure has a record, never dummy media")


@dataclass(frozen=True)
class Generated:
    outcome: Outcome
    trace: tuple
    final_logical_clock: int
    primitive_attempts: tuple
    actual_primitive_fuel: int


def execute(profile, model_sha256, public_sha256, public, streams, encode, core, terminal, allowed_sites):
    """One new tagged path; no target is passed anywhere into generation.

encode(public, streams, fuel)->initial complete state
core(state, logical_clock, streams, fuel)->next complete state
terminal(state, streams, fuel)->complete canonical native observation

The terminal callback bundles the original STOP/decoder/emission/canonical
codec operation after core3. It does not write files. All three callbacks must
be total within their registered fuel contract, returning a value or raising a
recognized NumericalRejection. Arbitrary Python callbacks are NOT made total
by this function; an unregistered exception propagates and invalidates a run.
"""
    require(isinstance(profile, Profile), "Freeze the new profile")
    require(all(isinstance(x, str) and len(x) == 64 and all(c in "0123456789abcdef" for c in x)
                for x in (model_sha256, public_sha256)), "Model/public bindings required")
    require(isinstance(allowed_sites, tuple) and allowed_sites
            and all(isinstance(x, str) and x for x in allowed_sites)
            and len(set(allowed_sites)) == len(allowed_sites), "Exact numerical sites must be frozen")
    require(set(FUEL_SITES) <= set(allowed_sites),
            "Register every built-in algorithmic-fuel site before any scientific primitive executes")
    require(digest({"allowed_sites": list(allowed_sites), "codes": list(REGISTERED_CODES)})
            == profile.numerical_site_registry_sha256, "Numerical site registry differs")
    profile_sha = digest(profile.specification())
    trace, attempts = [], []
    failure, state, outcome, fuel_total = None, None, None, 0

    def invoke(primitive, clock, maximum, function):
        nonlocal failure, fuel_total
        budget = Fuel(maximum, primitive)
        attempts.append(primitive)
        try:
            result = function(budget)
            trace.append({"primitive": primitive, "clock": clock, "status": "returned", "fuel": budget.used})
            return result
        except NumericalRejection as error:
            require(error.code in REGISTERED_CODES and error.site in allowed_sites,
                    "Unregistered exception/site cannot be reclassified as a model failure outcome")
            failure = Failure(error.code, error.site, primitive, clock, budget.used, maximum,
                              model_sha256, public_sha256, profile_sha)
            trace.append({"primitive": primitive, "clock": clock, "status": "registered_numerical_failure",
                          "failure": asdict(failure)})
            return None
        finally:
            fuel_total += budget.used

    state = invoke("encode", 0, profile.encode_fuel, lambda fuel: encode(public, streams, fuel))
    require(failure is not None or state is not None, "A successful encoder must return its complete state")
    for clock in range(1, 4):
        if failure is not None:
            trace.append({"primitive": "absorbed_identity", "clock": clock,
                          "new_generator_calls": 0, "preference_clock_still_applies": True})
            continue
        state = invoke("core" + str(clock), clock, profile.core_fuel,
                       lambda fuel, c=clock: core(state, c, streams, fuel))
        require(failure is not None or state is not None, "A successful core must return its complete state")
        if clock == 3 and failure is None:
            observation = invoke("terminal", 3, profile.terminal_fuel,
                                 lambda fuel: terminal(state, streams, fuel))
            if failure is None:
                outcome = Outcome("normal", observation=observation)
    if failure is not None:
        outcome = Outcome("numerical_failure", failure=failure)
    require(outcome is not None, "The registered finite logical program did not produce an outcome")
    return Generated(outcome, tuple(trace), 3, tuple(attempts), fuel_total)


def persist(generated, write_normal, write_failure):
    """No fallback: measurement failure propagates, without relabeling the law.

write_normal must write/read back all four real media and return its receipt.
write_failure records ONLY the typed failure; no four-modality placeholders.
This helper does not implement either operation and creates no files itself.
"""
    outcome = generated.outcome
    receipt = write_normal(outcome.observation) if outcome.kind == "normal" else write_failure(asdict(outcome.failure))
    require(isinstance(receipt, dict), "A real persistence receipt is required")
    if outcome.kind == "numerical_failure":
        require(receipt.get("status") == "numerical_failure_reported" and receipt.get("media_files") == 0,
                "A failure record cannot masquerade as complete media")
    else:
        require(receipt.get("status") == "delivered" and receipt.get("media_files") == 4,
                "All four real normal media are required")
    return receipt


def extended_kernel(left, right, native_kernel):
    """RKHS direct sum: normal k unchanged, cross zero, failure/failure one."""
    require(isinstance(left, Outcome) and isinstance(right, Outcome), "Tagged outcomes required")
    if left.kind == "numerical_failure" or right.kind == "numerical_failure":
        return Interval.point(int(left.kind == right.kind == "numerical_failure"))
    value = native_kernel(left.observation, right.observation)
    require(isinstance(value, Interval) and 0 <= value.lower <= value.upper <= 1, "Native kernel interval violated")
    return value


def terminal_inverse(outcome, targets, weights, native_kernel):
    require(isinstance(outcome, Outcome), "A tagged model outcome is required")
    weights = tuple(map(rational, weights))
    require(targets and len(targets) == len(weights) and min(weights) > 0 and sum(weights) == 1
            and all(isinstance(t, Outcome) and t.kind == "normal" for t in targets),
            "Fixed target law has complete normal outputs and zero failure mass")
    if outcome.kind == "numerical_failure":
        return Interval.point(1)
    lo = hi = F()
    for target, weight in zip(targets, weights, strict=True):
        value = extended_kernel(outcome, target, native_kernel)
        lo += weight / (1 + value.upper)
        hi += weight / (1 + value.lower)
    return Interval(lo, hi).intersect(F(1, 2), F(1))


def absorbed_inverse(profile, clock):
    """Known failure still traverses the remaining FIXED preference clocks."""
    require(type(clock) is int and 0 <= clock <= 3, "Unknown logical clock")
    value = F(1)
    for t in range(2, clock - 1, -1):
        value = value / (profile.beta[t] + profile.income[t] * value)
    return value


def tagged_four_particle_risk(students, targets, weights, native_kernel):
    """Full proper U4 risk of the NEW law, with real normal or failure tags.

Four distinct root streams remain necessary. The caller must retain a real
normal-media receipt OR a typed failure receipt for each outcome, and may not
replace the old four-delivered-media guard in place. Independence and real
receipts are contracts for the future neural adapter, not facts proved here.
"""
    weights = tuple(map(rational, weights))
    require(isinstance(students, tuple) and len(students) == 4
            and all(isinstance(y, Outcome) for y in students), "Four tagged model outcomes are required")
    require(targets and len(targets) == len(weights) and min(weights) > 0 and sum(weights) == 1
            and all(isinstance(y, Outcome) and y.kind == "normal" for y in targets),
            "The full frozen target law has no failure atom")
    pp, pq, qq = Interval.point(0), Interval.point(0), Interval.point(0)
    calls = 0
    for i, student in enumerate(students):
        for j in range(i + 1, 4):
            pp = pp + extended_kernel(student, students[j], native_kernel).scale(F(1, 6))
            calls += 1
        for target, mass in zip(targets, weights, strict=True):
            pq = pq + extended_kernel(student, target, native_kernel).scale(mass / 4)
            calls += 1
    for i, left in enumerate(targets):
        for j, right in enumerate(targets):
            qq = qq + extended_kernel(left, right, native_kernel).scale(weights[i] * weights[j])
            calls += 1
    result = (pp - pq.scale(2) + qq).intersect(F(-1, 4), 1 + qq.upper)
    normal = sum(y.kind == "normal" for y in students)
    return result, {"schema": SCHEMA, "PP": pp.json(), "PQ": pq.json(), "QQ": qq.json(),
                    "risk": result.json(), "normal_outcomes": normal, "failure_outcomes": 4 - normal,
                    "four_conditionally_independent_tagged_outputs_required": True,
                    "statistical_input_blocks": 1, "kernel_evaluation_requests": calls,
                    "normal_media_files_if_all_persisted": 4 * normal,
                    "failure_media_placeholders": 0}


def known_tagged_law_risk(outputs, masses, targets, weights, native_kernel):
    """Population risk only for a complete KNOWN law, not sample frequencies."""
    masses, weights = tuple(map(rational, masses)), tuple(map(rational, weights))
    require(outputs and len(outputs) == len(masses) and min(masses) > 0 and sum(masses) == 1
            and all(isinstance(y, Outcome) for y in outputs), "A complete known tagged law is required")
    require(targets and len(targets) == len(weights) and min(weights) > 0 and sum(weights) == 1
            and all(isinstance(y, Outcome) and y.kind == "normal" for y in targets),
            "The full target law has no failure mass")

    def inner(left, left_mass, right, right_mass):
        value = Interval.point(0)
        for a, pa in zip(left, left_mass, strict=True):
            for b, pb in zip(right, right_mass, strict=True):
                value = value + extended_kernel(a, b, native_kernel).scale(pa * pb)
        return value
    pp, pq, qq = inner(outputs, masses, outputs, masses), inner(outputs, masses, targets, weights), inner(targets, weights, targets, weights)
    failure_mass = sum(p for y, p in zip(outputs, masses, strict=True) if y.kind == "numerical_failure")
    value = (pp - pq.scale(2) + qq).intersect(failure_mass ** 2, 2)
    return value, {"failure_probability": str(failure_mass), "PP": pp.json(), "PQ": pq.json(),
                   "QQ": qq.json(), "population_risk": value.json(),
                   "requires_entire_known_population_law": True}
