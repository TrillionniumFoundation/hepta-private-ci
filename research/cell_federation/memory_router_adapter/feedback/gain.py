"""Pure source-bound advisory limits for a proposed Memory feedback profile.

No model prediction, authority grant, state publication or training occurs here.
The function identity describes mathematical bytes, not serving permission.
"""
from dataclasses import dataclass
from fractions import Fraction as F
import hashlib
import json
import struct

S, Q, DIM = 4096, 1 << 24, 8
KAPPA, ALPHA, EPSILON = F(3, 64), F(15, 16), F(773, 67108864)
NU_H4 = F(261371, 6442450944)
MAX_ARTIFACT_BYTES = 24+2*((512+1)*1024+(1024+1)*32)
API_COMMIT = "02690b6b74aa445ff540759b8cbbbbdf504adf5b"
INNER_QUERY_PROFILE = (b"hepta.memory-router.identity-i16le-q12.v1:raw=encoded;"
                       b"order=little;range=[-4096,4096];dimension=artifact")
OUTER_PROFILE = (b"hepta.memory-feedback.centered-state.v1:state=8*uQ24;"
                 b"q=floor((2*X-Q+2048)/4096);query=i16le;heads=0,1,2,3;"
                 b"u=clip(raw,-Q,Q)/Q;bias=+lambda*u/8,-lambda*u/8;"
                 b"lambda=p/q;0<=p<=q<2^32;temperature=1")
LOCAL_COEFFICIENTS = (
    (11316612, 170811, 1120286, 11930877, 3731867),
    (11316612, 205473, 1252426, 11733238, 3702624),
    (11316612, 245937, 1430280, 11502410, 3668249),
    (11316612, 292715, 1660989, 11235433, 3628184))
SUPPORTS = ((1, 2), (2, 3), (3, 0), (0, 1))


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def _identity(value):
    return digest(json.dumps(value, sort_keys=True, separators=(",", ":"),
                             ensure_ascii=True, allow_nan=False).encode())


def _coupling(value):
    require(type(value) is F and 0 <= value <= 1, "nonnegative_coupling")
    require(value.numerator < 2**32 and value.denominator < 2**32,
            "coupling_word_budget")
    return value


def affine_domain(matrix, bias):
    """Exact C -> [-1,1]^d check; execution below still fixes the centered map."""
    require(type(matrix) is tuple and type(bias) is tuple
            and 1 <= len(matrix) <= 512 and len(matrix) == len(bias),
            "affine_encoder_shape")
    for row, offset in zip(matrix, bias):
        require(type(row) is tuple and len(row) == DIM, "affine_encoder_row")
        require(all(type(x) is F and x.numerator.bit_length() <= 64
                    and x.denominator.bit_length() <= 64 for x in (*row, offset)),
                "bounded_affine_fraction")
        radius = abs(offset+sum(row, F(0))/2)+sum(map(abs, row), F(0))/2
        require(radius <= 1, "affine_encoder_domain")


def encode_state(state):
    require(type(state) is tuple and len(state) == DIM, "eight_state_words")
    require(all(type(x) is int and 0 <= x <= Q for x in state),
            "q24_state_domain")
    words = tuple((2*x-Q+S//2)//S for x in state)
    require(all(-S <= x <= S for x in words), "encoded_word_domain")
    return words, struct.pack("<8h", *words)


@dataclass(frozen=True)
class Artifact:
    raw: bytes
    hidden: int
    heads: int
    weights: tuple
    identity: str

    @property
    def second(self):
        return (DIM+1)*self.hidden

    def head_word(self, hidden_row, head):
        return self.weights[self.second+hidden_row*self.heads+head]


def decode(raw):
    require(type(raw) is bytes and 24 <= len(raw) <= MAX_ARTIFACT_BYTES,
            "bounded_artifact_bytes")
    require(raw[:8] == b"HMCELL3\0", "artifact_magic")
    version, dimension, hidden, heads, scale, count = struct.unpack_from("<HHHHII", raw, 8)
    require(version == 1 and 1 <= dimension <= 512 and 1 <= hidden <= 1024
            and 1 <= heads <= 32 and scale == S, "artifact_header")
    expected = (dimension+1)*hidden+(hidden+1)*heads
    require(count == expected and len(raw) == 24+2*expected, "complete_artifact")
    require(dimension == DIM, "registered_feedback_input_dimension")
    require(heads >= 4, "four_real_feedback_heads")
    words = tuple(pair[0] for pair in struct.iter_unpack("<h", raw[24:]))
    return Artifact(raw, hidden, heads, words, digest(raw))


@dataclass(frozen=True)
class Function:
    artifact: bytes
    coupling: F

    def __post_init__(self):
        decode(self.artifact)
        _coupling(self.coupling)

    @property
    def identity(self):
        return _identity(dict(schema="hepta.memory-feedback.function.v1",
            artifact=digest(self.artifact), api_commit=API_COMMIT,
            inner_query=digest(INNER_QUERY_PROFILE), outer_profile=digest(OUTER_PROFILE),
            coupling=(self.coupling.numerator, self.coupling.denominator),
            local_coefficients=LOCAL_COEFFICIENTS, supports=SUPPORTS,
            own_ready_feature_pair=("1/4", "-1/4"), temperature=1))


@dataclass(frozen=True)
class GainBound:
    function_identity: str
    row_absolute_sums: tuple
    gain_integers: tuple
    noise_integers: tuple
    head_lipschitz: tuple
    head_noise: tuple
    coupled_lipschitz: F
    coupled_noise: F
    alpha: F
    epsilon: F
    gain_guards: tuple
    noise_guards: tuple
    admitted: bool
    reason: str


def bound(function):
    require(type(function) is Function, "feedback_function_type")
    artifact = decode(function.artifact)
    coupling = _coupling(function.coupling)
    for db, g, rb, da, ra in LOCAL_COEFFICIENTS:
        require(min(db, g, rb, da, ra) >= 0 and db+g+rb <= Q and da+ra <= Q
                and 4*(db+g) <= 3*Q and 4*da <= 3*Q, "local_profile_domain")
    rows = tuple(sum(abs(artifact.weights[a*artifact.hidden+j]) for a in range(DIM))
                 for j in range(artifact.hidden))
    gain, noise, lipschitz, errors = [], [], [], []
    for k in range(4):
        absolute = tuple(abs(artifact.head_word(j, k)) for j in range(artifact.hidden))
        g = sum(word*row for word, row in zip(absolute, rows))
        n = sum(word*(row+S) for word, row in zip(absolute, rows))
        eta = min(F(2), sum((F(word, S)*min(F(2), F(row+S, 2*Q))
                            for word, row in zip(absolute, rows)), F(0)))
        gain.append(g)
        noise.append(n)
        lipschitz.append(F(2*g, Q))
        errors.append(eta)
    gain_guards = tuple(coupling*g <= Q for g in gain)
    noise_guards = tuple(coupling*n <= 2*Q for n in noise)
    admitted = all(gain_guards) and all(noise_guards)
    coupled_lipschitz, coupled_noise = coupling*max(lipschitz), coupling*max(errors)
    alpha = F(27, 32)+KAPPA*coupled_lipschitz
    epsilon = F(5, 4*Q)+KAPPA*coupled_noise
    if admitted and not (alpha <= ALPHA and epsilon <= EPSILON):
        raise ArithmeticError("integer_guards_did_not_imply_declared_bounds")
    reason = ("admitted" if admitted else
              "feedback_gain_budget" if not all(gain_guards) else "feedback_rounding_budget")
    return GainBound(function.identity, rows, tuple(gain), tuple(noise),
        tuple(lipschitz), tuple(errors), coupled_lipschitz, coupled_noise,
        alpha, epsilon, gain_guards, noise_guards, admitted, reason)


def verify_bound(function, observed):
    require(type(function) is Function, "feedback_function_type")
    require(type(observed) is GainBound and observed.function_identity == function.identity,
            "gain_function_identity")
    require(observed == bound(function), "gain_recomputation_differs")
    return observed


def uniform_drive_drift(active, candidate):
    """Same complete input encoder and frozen first layer; no point-readout shortcut."""
    require(type(active) is Function and type(candidate) is Function, "feedback_endpoints")
    old, new = decode(active.artifact), decode(candidate.artifact)
    require(old.hidden == new.hidden and old.heads == new.heads,
            "frozen_head_dimensions")
    require(old.weights[:old.second] == new.weights[:new.second],
            "frozen_first_layer")
    per_head = tuple(min(F(2), F(sum(abs(new.head_word(j, k)-old.head_word(j, k))
                                     for j in range(old.hidden+1)), S))
                     for k in range(4))
    return per_head


def functional_drift(active, candidate):
    """Uniform ideal function drift on independent v/f/m, not fixed-point drift."""
    drive = max(uniform_drive_drift(active, candidate))
    before, after = _coupling(active.coupling), _coupling(candidate.coupling)
    return KAPPA*(min(before, after)*drive+abs(after-before))


@dataclass(frozen=True)
class Decision:
    accepted: bool
    reason: str
    active_identity: str
    candidate_identity: str
    drift: object
    budget: F


def decision(active, candidate):
    require(bound(active).admitted, "active_feedback_profile_not_admitted")
    checked = bound(candidate)
    if not checked.admitted:
        return Decision(False, checked.reason, active.identity, candidate.identity, None, NU_H4)
    drift = functional_drift(active, candidate)
    accepted = 0 < drift <= NU_H4
    reason = ("admitted" if accepted else "uniform_zero_function_drift" if drift == 0
              else "active_aggregate_functional_drift")
    return Decision(accepted, reason, active.identity, candidate.identity, drift, NU_H4)


def stage(active, pending, candidate):
    """Pure advisory result; does not create a generation, execute, or publish."""
    require(bound(active).admitted and bound(pending).admitted,
            "active_and_pending_gain_required")
    require(functional_drift(active, pending) <= NU_H4, "pending_exceeds_active_budget")
    verdict = decision(active, candidate)
    return (candidate if verdict.accepted else pending), verdict
