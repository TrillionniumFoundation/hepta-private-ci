"""Explicit research prior profile; no production allowlist or owner admission.

Keep the original p axis and a normalized degree-one h density. Model identities
belong to this research profile, never to the original uniform-rule allowlist.
"""
from fractions import Fraction
from hashlib import sha256
import json
import math
import struct

PROFILE = "gaussian33-separable-hazard-prior.research.r0"
BASE_SHA = "49527fd80942777109b922a5168c85e4375a3e8a1cf5a543ea0aaece2c643525"
ENGINE_SHA = "a1446d70fd47a09c8da5c4168ad84ead395b4f7669a4c21e2932dcfa221bb263"
MIXTURES = (Fraction(1, 4), Fraction(1, 2), Fraction(3, 4))
FRAME_BYTES = 17584
N = 33
K = N*N


def canonical(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True,
                       separators=(",", ":"), allow_nan=False)+"\n").encode()


def word(data, offset):
    return struct.unpack_from("<Q", data, offset)[0]


def number(data, offset):
    return struct.unpack_from("<d", data, offset)[0]


def axis(model, offset):
    return struct.unpack_from("<33d", model, offset)


def density(h, mixture):
    h = h if isinstance(h, Fraction) else Fraction(h)
    if mixture not in MIXTURES or not 0 <= h <= Fraction(1, 2):
        raise ValueError("frozen prior parameter and half-interval required")
    return 2*(1-mixture)*(1-2*h)+4*mixture*h


def make_model(base, mixture):
    if sha256(base).hexdigest() != BASE_SHA or len(base) != 1712:
        raise ValueError("exact original rule model required")
    if mixture not in MIXTURES:
        raise ValueError("frozen mixture required")
    hs, original = axis(base, 656), axis(base, 1448)
    weights = tuple(float(Fraction(w)*density(h, mixture)) for h, w in zip(hs, original))
    if not all(math.isfinite(w) and 2**-20 <= w <= 1 for w in weights):
        raise ValueError("existing engine numeric weight domain")
    rule = canonical({
        "schema": "hepta.hazard-prior.axis.research.r0", "profile": PROFILE,
        "mixture": [mixture.numerator, mixture.denominator],
        "base_model_sha256": BASE_SHA,
        "base_h_rule_digest": base[96:128].hex(),
        "base_p_rule_digest": base[64:96].hex(),
        "nodes_binary64_hex": [h.hex() for h in hs],
        "weights_binary64_hex": [w.hex() for w in weights],
        "weight_rounding": "one RNE of exact baseline-binary64 weight times exact polynomial at baseline-binary64 node",
        "renormalized_by_packer": False, "production_admission": False,
    })
    model = bytearray(base)
    model[32:64] = bytes(32)
    model[96:128] = sha256(rule).digest()
    struct.pack_into("<33d", model, 1448, *weights)
    model[32:64] = sha256(b"hepta.gaussian33.hazard-prior.model.r0\0"+PROFILE.encode()+b"\0"
                          +bytes.fromhex(ENGINE_SHA)+sha256(rule).digest()+model).digest()
    if mixture == Fraction(1, 2) and model[128:] != base[128:]:
        raise AssertionError("uniform control must retain every numeric input byte")
    return bytes(model), rule


def request(model, previous=None, observation=None, generation=17):
    if len(model) != 1712 or model[:8] != b"GPMODR00":
        raise ValueError("model structure")
    seed = previous is None
    if seed and observation is not None:
        raise ValueError("seed has no observation")
    if not seed and (len(previous) != FRAME_BYTES or observation not in (-1, 1)):
        raise ValueError("complete previous frame and binary observation")
    data = bytearray(1872)
    data[:8] = b"GPACKV1\0"
    struct.pack_into("<QQ", data, 8, 1, int(not seed))
    data[32:1744] = model
    ctl = 1744
    data[ctl:ctl+8] = b"GPOBSR00"
    cursor, sequence = (0, 0) if seed else (word(previous, 16), word(previous, 80))
    gen = generation if seed else word(previous, 72)
    struct.pack_into("<5Q", data, ctl+8, 1, cursor, 2 if seed else int(observation == 1), gen, sequence)
    data[ctl+48:ctl+80] = model[32:64]
    if not seed:
        data[ctl+80:ctl+112] = sha256(previous).digest()
        data.extend(previous)
    return bytes(data)


def decode(frame):
    if (len(frame) != FRAME_BYTES or frame[:8] != b"GPSTATR0"
            or word(frame, 8) != 1 or word(frame, 24) != 64
            or word(frame, 120) != 1 or word(frame, 152) != 0):
        raise ValueError("complete output header")
    t = word(frame, 16)
    if t > 64 or (t < 64 and word(frame, 64) >> t):
        raise ValueError("complete history range")
    values = struct.unpack_from("<2178d", frame, 160)
    if not all(math.isfinite(v) and 0 < v <= 1 for v in values):
        raise ValueError("positive finite full joint state")
    return values


def floating_seed(model):
    wp, wh = axis(model, 1184), axis(model, 1448)
    products = [p*h for p in wp for h in wh]
    normalizer = math.fsum(products)
    half = [0.5*v/normalizer for v in products]
    return tuple(half+half), 1.0


def floating_step(model, state, evidence, observation, cursor):
    ps, hs = axis(model, 128), axis(model, 656)
    raw_minus, raw_plus = [], []
    for i, p in enumerate(ps):
        for j, h in enumerate(hs):
            k = i*N+j
            a, b = state[k], state[K+k]
            if cursor:
                a, b = a*(1-h)+b*h, b*(1-h)+a*h
            raw_minus.append(a*(p if observation == -1 else 1-p))
            raw_plus.append(b*(p if observation == 1 else 1-p))
    total = math.fsum(raw_minus+raw_plus)
    return tuple(v/total for v in raw_minus+raw_plus), evidence*total


def state_summary(model, state, cursor):
    ps, hs = axis(model, 128), axis(model, 656)
    terms = {k: [] for k in ("sign", "p", "h", "p_sign", "h_sign", "ph_sign")}
    for i, p in enumerate(ps):
        for j, h in enumerate(hs):
            k = i*N+j
            a, b = state[k], state[K+k]
            mass, signed = a+b, b-a
            for key, v in (("sign", signed), ("p", p*mass), ("h", h*mass),
                           ("p_sign", p*signed), ("h_sign", h*signed), ("ph_sign", p*h*signed)):
                terms[key].append(v)
    result = {k: math.fsum(v) for k, v in terms.items()}
    result["posterior_plus"] = (1+result["sign"])/2
    result["forecast_plus"] = 0.5+result["p_sign"]-result["sign"]/2
    if cursor:
        result["forecast_plus"] += result["h_sign"]-2*result["ph_sign"]
    return result


def component_posterior(model, state, mixture):
    """Read the high-hazard component responsibility from the complete joint.

    At the ideal rule the density denominator cancels the current polynomial
    prior. This is a host readout, not a newly implemented native instruction.
    """
    ratios = [float(mixture*4*Fraction(h)/density(h, mixture))
              for h in axis(model, 656)]
    return math.fsum((state[k]+state[K+k])*ratios[k % N] for k in range(K))


def exact_rne(value, scale=1 << 24):
    quotient, remainder = divmod(value.numerator*scale, value.denominator)
    return quotient+int(2*remainder > value.denominator
                        or (2*remainder == value.denominator and quotient % 2 != 0))


def exact_components(count, integral):
    """Integrate frozen integer path counts against the two normalized h bases.

    Densities 2(1-2h) and 4h are relative to U(0,1/2). Gaussian nodes and native
    frames never enter this oracle.
    """
    count.validate_structure()
    t, ht = count.cursor, max(0, count.cursor-1)
    keys = ("evidence", "sign", "p", "h", "p_sign", "h_sign", "ph_sign")
    result = [{k: Fraction() for k in keys} for _ in range(2)]
    for s, r, c, n in count.rows:
        p0, p1 = integral(c, t-c, True), integral(c+1, t-c, True)
        h0, h1, h2 = (integral(r+j, ht-r, False) for j in range(3))
        component = ((2*h0-4*h1, 2*h1-4*h2), (4*h1, 4*h2))
        for out, (hm, hx) in zip(result, component):
            factor = Fraction(n, 2)
            mass, pm, hm1, ph = factor*p0*hm, factor*p1*hm, factor*p0*hx, factor*p1*hx
            for key, value in (("evidence", mass), ("sign", s*mass), ("p", pm),
                               ("h", hm1), ("p_sign", s*pm), ("h_sign", s*hm1), ("ph_sign", s*ph)):
                out[key] += value
    return result


def exact_summary(components, mixture, cursor):
    raw = {k: (1-mixture)*components[0][k]+mixture*components[1][k] for k in components[0]}
    z = raw["evidence"]
    if z <= 0:
        raise ArithmeticError("positive evidence")
    result = {k: v/z for k, v in raw.items() if k != "evidence"}
    result["evidence"] = z
    result["posterior_plus"] = (1+result["sign"])/2
    result["forecast_plus"] = Fraction(1, 2)+result["p_sign"]-result["sign"]/2
    if cursor:
        result["forecast_plus"] += result["h_sign"]-2*result["ph_sign"]
    return result
