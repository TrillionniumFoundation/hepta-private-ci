"""Exact joint-moment cache and terminal-weight comparison.
New source-only extension; no IO, RNG, model, optimizer, SDK or native invocation.
A cache certifies a supplied fixed Markov-reward law, not a deployed financial law.
"""
from fractions import Fraction as Q
import struct
import hashlib
import json

MAX_STATES = 8
MAX_ABSORBING = 4
MAX_WEIGHTS = 12
MAX_INPUT_BITS = 2048
MAX_WORK_BITS = 65536

class ContractError(ValueError):
    pass

def need(ok, reason):
    if not ok:
        raise ContractError(reason)

def bounded(x, input_value=False):
    need(type(x) is Q, "EXACT_FRACTION_REQUIRED")
    cap = MAX_INPUT_BITS if input_value else MAX_WORK_BITS
    need(abs(x.numerator).bit_length() <= cap and x.denominator.bit_length() <= cap,
         "RATIONAL_SIZE_BOUND")
    return x

def plus(x, y):
    return bounded(x + y)

def times(x, y):
    return bounded(x * y)

def total(xs):
    out = Q()
    for x in xs:
        out = plus(out, x)
    return out

def dot(x, y):
    need(len(x) == len(y), "DOT_SHAPE")
    return total(times(a, b) for a, b in zip(x, y))

def vector(x, n):
    need(type(x) is tuple and len(x) == n, "VECTOR_SHAPE")
    return tuple(bounded(a, True) for a in x)

def matrix(x, n, m):
    need(type(x) is tuple and len(x) == n, "MATRIX_SHAPE")
    return tuple(vector(row, m) for row in x)

def mv(a, x):
    return tuple(dot(row, x) for row in a)

def mm(a, b):
    need(a and b and len(a[0]) == len(b), "MATMUL_SHAPE")
    return tuple(tuple(dot(row, tuple(b[k][j] for k in range(len(b))))
                       for j in range(len(b[0]))) for row in a)

def left(x, a):
    return tuple(dot(x, tuple(a[i][j] for i in range(len(x))))
                 for j in range(len(a[0])))


IDENTITY_KEYS = (
    "policy_sha256", "state_schema_sha256", "observation_law_sha256",
    "transition_law_sha256", "reward_definition_sha256", "termination_reset_sha256",
    "terminal_channels_sha256", "terminal_payoff_semantics_sha256",
    "payoff_intervention_contract_sha256", "units_profile_sha256",
)

def canonical_hash(value):
    def encode(x):
        if type(x) is Q:
            return {"n": str(x.numerator), "d": str(x.denominator)}
        if type(x) is tuple:
            return [encode(y) for y in x]
        if type(x) is dict:
            return {k: encode(v) for k, v in sorted(x.items())}
        need(type(x) in (str, int, bool) or x is None, "HASH_VALUE_TYPE")
        return x
    raw = json.dumps(encode(value), sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(raw.encode("ascii")).hexdigest()

def exact_identity(value):
    need(type(value) is dict and set(value) == set(IDENTITY_KEYS), "FIXED_LAW_IDENTITY_KEYS")
    for x in value.values():
        need(type(x) is str and len(x) == 64 and all(c in "0123456789abcdef" for c in x),
             "FIXED_LAW_IDENTITY_SHA256")
    return dict(value)

def check_fixed_law(cache, expected_identity, expected_law_digest):
    need(exact_identity(expected_identity) == exact_identity(cache["semantic_identity"]),
         "FIXED_KERNEL_VERSION_CHANGED")
    need(type(expected_law_digest) is str and len(expected_law_digest) == 64
         and all(c in "0123456789abcdef" for c in expected_law_digest),
         "EXPECTED_LAW_DIGEST")
    need(cache["fixed_law_digest"] == expected_law_digest, "FIXED_LAW_DATA_CHANGED")
    validate_cache(cache)

def validate_cache(cache):
    need(type(cache) is dict, "CACHE_DICT")
    exact_identity(cache["semantic_identity"])
    need(cache.get("cache_digest") == canonical_hash({k: v for k, v in cache.items()
                                                      if k != "cache_digest"}),
         "CACHE_CONTENT_CHANGED")
    p, q = cache["p"], cache["reward_absorption_cross"]
    need(type(p) is tuple and 1 <= len(p) <= MAX_ABSORBING, "ABSORPTION_SIZE")
    need(type(q) is tuple and len(q) == len(p), "CROSS_SHAPE")
    mu, nu = bounded(cache["reward_mean"]), bounded(cache["reward_second"])
    for x in p + q:
        bounded(x)
    need(all(x >= 0 for x in p) and total(p) == 1, "ABSORPTION_DISTRIBUTION")
    need(total(q) == mu, "CROSS_SUM_MEAN")
    minimum_second = Q()
    for prob, cross in zip(p, q):
        if not prob:
            need(cross == 0, "ZERO_MASS_NONZERO_CROSS")
        else:
            minimum_second = plus(minimum_second, bounded(times(cross, cross) / prob))
    need(nu >= minimum_second, "JOINT_REWARD_ABSORPTION_REALIZABILITY")
    return p, q, mu, nu

def compile_joint_cache(kernel, fundamental, initial, identity):
    """Validate and compress supplied moments; does not invert or search.
    The two-sided inverse verification is exact. Every row must describe
    realizable joint one-step first/second reward moments.
    """
    identity = exact_identity(identity)
    need(type(kernel) is dict and set(kernel) == {"P", "B", "K", "L", "c", "d"},
         "KERNEL_KEYS")
    need(type(kernel["P"]) is tuple, "KERNEL_SHAPE")
    n = len(kernel["P"])
    need(1 <= n <= MAX_STATES, "STATE_BOUND")
    need(type(kernel["B"]) is tuple and len(kernel["B"]) == n
         and type(kernel["B"][0]) is tuple, "ABSORPTION_SHAPE")
    m = len(kernel["B"][0])
    need(1 <= m <= MAX_ABSORBING, "ABSORPTION_BOUND")
    P, K = matrix(kernel["P"], n, n), matrix(kernel["K"], n, n)
    B, L = matrix(kernel["B"], n, m), matrix(kernel["L"], n, m)
    c, d = vector(kernel["c"], n), vector(kernel["d"], n)
    N, alpha = matrix(fundamental, n, n), vector(initial, n)
    need(all(x >= 0 for x in alpha) and total(alpha) == 1, "INITIAL_LAW")
    need(all(x >= 0 for row in N for x in row), "NONNEGATIVE_INVERSE")
    for i in range(n):
        probs, crosses = P[i] + B[i], K[i] + L[i]
        need(all(x >= 0 for x in probs) and total(probs) == 1, "ROW_PROBABILITY")
        need(total(crosses) == c[i], "ROW_REWARD_MEAN")
        lower = Q()
        for prob, cross in zip(probs, crosses):
            if not prob:
                need(cross == 0, "IMPOSSIBLE_EDGE_CROSS")
            else:
                lower = plus(lower, bounded(times(cross, cross) / prob))
        need(d[i] >= lower, "ROW_JOINT_SECOND_MOMENT")
    A = tuple(tuple(plus(Q(i == j), -P[i][j]) for j in range(n)) for i in range(n))
    identity = tuple(tuple(Q(i == j) for j in range(n)) for i in range(n))
    need(mm(A, N) == identity and mm(N, A) == identity, "INVERSE_RESIDUAL")
    H = mm(N, B)
    vc = mv(N, c)
    Kv = mv(K, vc)
    uc = mv(N, tuple(plus(d[i], times(Q(2), Kv[i])) for i in range(n)))
    KH = mm(K, H)
    Z = mm(N, tuple(tuple(plus(KH[i][j], L[i][j]) for j in range(m))
                    for i in range(n)))
    cache = {
        "p": left(alpha, H),
        "reward_absorption_cross": left(alpha, Z),
        "reward_mean": dot(alpha, vc),
        "reward_second": dot(alpha, uc),
        "state_absorption": H,
        "state_reward_mean": vc,
        "state_reward_second": uc,
        "state_reward_absorption_cross": Z,
        "conditional_scope": "FIXED_SUFFICIENT_MARKOV_REWARD_LAW",
        "semantic_identity": identity,
        "fixed_law_digest": canonical_hash({"semantic_identity": identity,
            "kernel": kernel, "fundamental": N, "initial": alpha}),
    }
    cache['cache_digest'] = canonical_hash(cache)
    validate_cache(cache)
    return cache

def terminal_moments(cache, terminal):
    p, cross, mc, nc = validate_cache(cache)
    g = vector(terminal, len(p))
    mu = plus(mc, dot(p, g))
    nu = total((nc, times(Q(2), dot(cross, g)), dot(p, tuple(times(x, x) for x in g))))
    variance = plus(nu, -times(mu, mu))
    need(variance >= 0, "NEGATIVE_VARIANCE")
    return {"mean": mu, "second": nu, "variance": variance}

def affine_moment_map(cache, terminal_base, terminal_weights):
    """g(h)=terminal_base+terminal_weights*h. Kernel and costs remain fixed."""
    p, cross, mc, _ = validate_cache(cache)
    g0 = vector(terminal_base, len(p))
    need(type(terminal_weights) is tuple and len(terminal_weights) == len(p)
         and type(terminal_weights[0]) is tuple, "TERMINAL_WEIGHT_SHAPE")
    k = len(terminal_weights[0])
    need(1 <= k <= MAX_WEIGHTS, "WEIGHT_BOUND")
    F = matrix(terminal_weights, len(p), k)
    sigma = tuple(tuple(plus(p[i] if i == j else Q(), -times(p[i], p[j]))
                        for j in range(len(p))) for i in range(len(p)))
    r = tuple(plus(cross[i], -times(mc, p[i])) for i in range(len(p)))
    covariance_with_base = tuple(plus(r[i], x) for i, x in enumerate(mv(sigma, g0)))
    a = left(p, F)
    b = left(covariance_with_base, F)
    SF = mm(sigma, F)
    C = tuple(tuple(dot(tuple(F[i][j] for i in range(len(p))),
                        tuple(SF[i][ell] for i in range(len(p))))
                    for ell in range(k)) for j in range(k))
    base = terminal_moments(cache, g0)
    return {"base": base, "mean_linear": a, "variance_linear_half": b,
            "variance_quadratic": C, "terminal_base": g0, "terminal_weights": F}

def sign(x):
    return (x > 0) - (x < 0)

def compare_ndu_delta(mean_increment, variance0, variance1, beta=Q(1), delta=Q(1)):
    """Return exact sign of J1-J0, without a square root or interval tolerance."""
    for x in (mean_increment, variance0, variance1, beta, delta):
        bounded(x, True)
    need(variance0 >= 0 and variance1 >= 0 and beta >= 0 and delta > 0, "NDU_DOMAIN")
    if beta == 0:
        return sign(mean_increment)
    if mean_increment == 0:
        return sign(variance0 - variance1)
    A0 = plus(Q(1), bounded(variance0 / delta))
    A1 = plus(Q(1), bounded(variance1 / delta))
    k = bounded(mean_increment / times(beta, delta))
    k2 = times(k, k)
    if k > 0:
        T = total((A1, -A0, -k2))
        if T <= 0:
            return 1
        return sign(plus(times(times(Q(4), k2), A0), -times(T, T)))
    T = total((A0, -A1, -k2))
    if T <= 0:
        return -1
    return sign(plus(times(T, T), -times(times(Q(4), k2), A1)))

def evaluate_terminal_edit(cache, terminal_base, terminal_weights, edit,
                           expected_identity, expected_law_digest,
                           beta=Q(1), delta=Q(1), edit_kind='TERMINAL_PAYOFF_MODEL'):
    """One fixed edit, no candidate search; returns both exact moment evaluations."""
    need(edit_kind in ("TERMINAL_PAYOFF_MODEL", "ACCOUNTING_REVALUATION"), "EDIT_KIND")
    check_fixed_law(cache, expected_identity, expected_law_digest)
    mapping = affine_moment_map(cache, terminal_base, terminal_weights)
    h = vector(edit, len(mapping["mean_linear"]))
    candidate = tuple(plus(x, y) for x, y in
                      zip(mapping["terminal_base"], mv(mapping["terminal_weights"], h)))
    before = mapping["base"]
    after = terminal_moments(cache, candidate)
    ell = dot(mapping["mean_linear"], h)
    variance_increment = plus(times(Q(2), dot(mapping["variance_linear_half"], h)),
                              dot(h, mv(mapping["variance_quadratic"], h)))
    need(after["mean"] == plus(before["mean"], ell), "AFFINE_MEAN_RESIDUAL")
    need(after["variance"] == plus(before["variance"], variance_increment),
         "QUADRATIC_VARIANCE_RESIDUAL")
    relation = compare_ndu_delta(ell, before["variance"], after["variance"], beta, delta)
    return {"before": before, "after": after, "mean_increment": ell,
            "variance_increment": variance_increment, "exact_ndu_relation": relation,
            "mapping": mapping, "terminal_candidate": candidate,
            "scope": "FIXED_LAW_TERMINAL_EDIT_ONLY", "edit_kind": edit_kind,
            "fixed_law_digest": expected_law_digest,
            "economic_improvement_claim": False}

MAGIC_IN = 0x3144474E
MAGIC_OUT = 0x314F474E
NATIVE_WIDTH = 2432
NATIVE_INPUT_BYTES = 120
NATIVE_OUTPUT_BYTES = 4096

def pack_native_comparison(mean_increment, variance0, variance1, beta=Q(1), delta=Q(1)):
    """Encode rational endpoint moments into the new conditional native subdomain.
    This encoder does not prove where the moments came from.
    """
    for x in (mean_increment, variance0, variance1, beta, delta):
        bounded(x, True)
    need(variance0 >= 0 and variance1 >= 0 and beta >= 0 and delta > 0, "NDU_DOMAIN")
    fields = (int(mean_increment < 0), abs(mean_increment.numerator),
              mean_increment.denominator, beta.numerator, beta.denominator,
              delta.numerator, delta.denominator, variance0.numerator,
              variance0.denominator, variance1.numerator, variance1.denominator)
    need(all(type(x) is int and 0 <= x < 1 << 64 for x in fields), "NATIVE_Q64_SUBDOMAIN")
    return struct.pack("<15Q", MAGIC_IN, 1, NATIVE_WIDTH, 11, *fields)

def native_polynomial_reference(packet):
    """Independent integer products for the proposed Core comparator; not a VM.
    Valid-domain products and banks have a strict 1028-bit bound, below 2432.
    """
    need(type(packet) is bytes and len(packet) == NATIVE_INPUT_BYTES, "PACKET_LENGTH")
    header = struct.unpack_from("<4Q", packet)
    need(header == (MAGIC_IN, 1, NATIVE_WIDTH, 11), "PACKET_HEADER")
    s, a, b, c, d, e, f, v0, w0, v1, w1 = struct.unpack_from("<11Q", packet, 32)
    need(s in (0, 1) and not (s == 1 and a == 0), "GAIN_SIGN")
    need(all(x > 0 for x in (b, d, e, f, w0, w1)), "POSITIVE_DENOMINATORS")
    maximum_bits = 0
    def product(factors):
        nonlocal maximum_bits
        out = 1
        for x in factors:
            out *= x
            need(out < 1 << NATIVE_WIDTH, "WIDE_OVERFLOW")
            maximum_bits = max(maximum_bits, out.bit_length())
        return out
    def add_int(x, y):
        nonlocal maximum_bits
        out = x + y
        need(out < 1 << NATIVE_WIDTH, "WIDE_OVERFLOW")
        maximum_bits = max(maximum_bits, out.bit_length())
        return out
    if c == 0:
        relation, branch = (-1 if s else sign(a)), 0
    elif a == 0:
        relation = sign(product((v0, w1)) - product((v1, w0)))
        branch = 1
    else:
        base = (f, b, b, c, c, e)
        U_fields = base + ((v0, w1) if s else (v1, w0))
        V_fields = base + ((v1, w0) if s else (v0, w1))
        W_fields = (a, a, d, d, f, f, w0, w1)
        U, V, W = product(U_fields), product(V_fields), product(W_fields)
        if U <= V or U - V <= W:
            relation, branch = (-1 if s else 1), 2
        else:
            P = 0
            for factors, multiplier in (
                (U_fields + U_fields, 1), (V_fields + V_fields, 1),
                (W_fields + W_fields, 1), (V_fields + W_fields, 2)):
                P = add_int(P, product(factors + (multiplier,)))
            N = 0
            # T^2 = P-(2UV+2UW). The two additional positive terms are
            # 4*k^2*A0 (s=0) or 4*k^2*A1 (s=1), with all denominators cleared.
            for factors in (U_fields + V_fields + (2,), U_fields + W_fields + (2,)):
                N = add_int(N, product(factors))
            R1 = (a, a, d, d, f, f, b, b, c, c, e, e, w0, w0, w1, w1, 4)
            if s:
                R2 = (a, a, d, d, f, f, f, b, b, c, c, e, w1, w0, w0, v1, 4)
            else:
                R2 = (a, a, d, d, f, f, f, b, b, c, c, e, w0, w1, w1, v0, 4)
            N = add_int(add_int(N, product(R1)), product(R2))
            relation, branch = sign(P - N) if s else sign(N - P), 3
    output = bytearray(NATIVE_OUTPUT_BYTES)
    relation_code = {0: 0, 1: 1, -1: 2}[relation]
    struct.pack_into("<8Q", output, 0, MAGIC_OUT, 1, NATIVE_WIDTH, 1,
                     relation_code, branch, 0, 0)
    return {"relation": relation, "branch": branch, "status": 0,
            "maximum_reference_bits": maximum_bits, "output_bytes": bytes(output),
            "scope": "CONDITIONAL_EXACT_ENDPOINT_NDU_COMPARISON_NOT_NATIVE_EXECUTION"}
