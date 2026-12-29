"""Exact finite-law hard-payload objective and its analytic real-arithmetic VJP.

This new terminal-law profile retains the saved B2 two-atom C0 operators and
fee locations. It does not differentiate the old deterministic argmax decoder,
reuse a native handle, or claim a pretrained encoder backward pass. Numeric
execution uses ordinary Python binary64, not outward interval arithmetic.
"""
from fractions import Fraction
from itertools import product
import hashlib
import json
import math


MODES = ("text", "image", "audio", "video")
PARAMETER_GROUPS = {"encoder": (0, 18), "generator": (18, 34), "controller": (34, 54)}


def sigmoid(x):
    if x >= 0:
        z = math.exp(-x)
        return 1 / (1 + z)
    z = math.exp(x)
    return z / (1 + z)


def softplus(x):
    return max(x, 0) + math.log1p(math.exp(-abs(x)))


def probabilities(logits):
    shift = max(logits)
    weights = [math.exp(v - shift) for v in logits]
    total = math.fsum(weights)
    return tuple(w / total for w in weights), shift + math.log(total)


def ce(values, logs, eta):
    """Explicitly normalized CE; fixed finite support, eta > 0."""
    if len(values) != len(logs) or not values or eta <= 0:
        raise ValueError("Nonempty paired finite support and positive risk coefficient")
    if not all(math.isfinite(x) for x in (*values, *logs, eta)):
        raise ValueError("Finite values, logs, and risk coefficient")
    prior, prior_lse = probabilities(logs)
    posterior, tilted_lse = probabilities(tuple(l - eta*v for l, v in zip(logs, values)))
    return {"value": (prior_lse - tilted_lse) / eta,
            "prior": prior, "posterior": posterior}


def fraction(record):
    return Fraction(int(record["numerator"]), int(record["denominator"]))


def flat(values):
    if isinstance(values, list):
        return tuple(x for v in values for x in flat(v))
    return (values,)


def edit_distance(a, b):
    previous = list(range(len(b) + 1))
    for i, left in enumerate(a, 1):
        current = [i]
        for j, right in enumerate(b, 1):
            current.append(min(current[-1] + 1, previous[j] + 1,
                               previous[j-1] + (left != right)))
        previous = current
    return previous[-1]


def quality(mode, payload, target):
    """Hard integer/UTF-8 test-fixture scores; no continuous score surrogate."""
    if mode == "text":
        a, b = payload.encode("utf-8"), target.encode("utf-8")
        return Fraction(1) - Fraction(edit_distance(a, b), max(1, len(a), len(b)))
    a, b = flat(payload), flat(target)
    if len(a) != len(b) or not a:
        raise ValueError("Aligned nonempty hard numeric fixture")
    scale = 65535 if mode == "audio" else 255
    return Fraction(1) - Fraction(sum(abs(x-y) for x, y in zip(a, b)), scale*len(a))


def make_banks(fixture):
    """Enumerate 32 unique hard bundles once, before any parameter evaluation."""
    banks = []
    for context, candidates in enumerate(fixture["candidates"]):
        records = []
        for bits in product((0, 1), repeat=4):
            payload = {m: candidates[m][b] for m, b in zip(MODES, bits)}
            wire = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
            restored = json.loads(wire)
            if restored != payload:
                raise ValueError("Hard payload round trip")
            qs = tuple(quality(m, restored[m], fixture["targets"][context][m]) for m in MODES)
            joint = sum(qs, Fraction()) / 8 + min(qs) / 2
            if not 0 <= joint <= 1:
                raise ValueError("Bounded exact joint hard score")
            records.append({"bits": bits, "payload": restored,
                            "sha256": hashlib.sha256(wire).hexdigest(),
                            "payload_bytes": len(wire),
                            "qualities": tuple(str(q) for q in qs),
                            "joint_fraction": str(joint), "joint": float(joint)})
        banks.append(tuple(records))
    return tuple(banks)


def initial_parameters():
    return tuple(0.3 * math.sin(0.7 * (i + 1)) for i in range(54))


def encode(theta, x):
    h = tuple(math.tanh(theta[15+j] + math.fsum(theta[5*j+k]*x[k] for k in range(5)))
              for j in range(3))
    return {"x": tuple(x), "h": h}


def encode_reverse(theta, tape, hbar, gradient):
    for j in range(3):
        prebar = hbar[j] * (1 - tape["h"][j]**2)
        gradient[15+j] += prebar
        for k in range(5):
            gradient[5*j+k] += prebar * tape["x"][k]


def terminal(theta, encoded, bank, eta, *, deterministic=False):
    h = encoded["h"]
    logits = tuple(theta[30+m] + math.fsum(theta[18+3*m+j]*h[j] for j in range(3))
                   for m in range(4))
    logs = tuple(math.fsum(b*l-softplus(l) for b, l in zip(record["bits"], logits))
                 for record in bank)
    result = ce(tuple(record["joint"] for record in bank), logs, eta)
    if deterministic:
        chosen = tuple(int(l > 0) for l in logits)
        result["value"] = next(r["joint"] for r in bank if r["bits"] == chosen)
    return dict(result, logits=logits, h=h, encoded=encoded,
                bits=tuple(r["bits"] for r in bank), deterministic=deterministic)


def terminal_reverse(theta, tape, seed, eta, gradient):
    hbar = [0.0]*3
    if tape["deterministic"]:
        return hbar
    for m, logit in enumerate(tape["logits"]):
        tilted = math.fsum(p*bits[m] for p, bits in zip(tape["posterior"], tape["bits"]))
        logitbar = seed * (sigmoid(logit) - tilted) / eta
        gradient[30+m] += logitbar
        for j in range(3):
            gradient[18+3*m+j] += logitbar * tape["h"][j]
            hbar[j] += logitbar * theta[18+3*m+j]
    return hbar


def c0(children, law):
    w0, w1 = law["weights"]
    x0, x1 = law["increments"]
    rho, kappa, amplitude = law["coefficients"]
    if min(w0, w1) <= 0 or x1 <= x0 or min(rho, kappa, amplitude) < 0:
        raise ValueError("Positive two-atom law and monotone implicit driver")
    q, p = w0/(w0+w1), w1/(w0+w1)
    mean = q*children[0] + p*children[1]
    z = (children[1]-children[0])/(x1-x0)
    t = math.tanh(z)
    rhs = mean - amplitude*t*t
    lo, hi = -2.0, 2.0
    for _ in range(96):
        y = (lo + hi)/2
        if (1+rho)*y + kappa*y**3 <= rhs:
            lo = y
        else:
            hi = y
    y = (lo + hi)/2
    denominator = 1+rho+3*kappa*y*y
    zbar = -amplitude*2*t*(1-t*t)/denominator
    dv = (q/denominator-zbar/(x1-x0), p/denominator+zbar/(x1-x0))
    residual = (1+rho)*y+kappa*y**3-rhs
    if abs(residual) > 1e-13:
        raise ArithmeticError("Implicit scalar solve did not meet fixed residual bound")
    return {"value": y, "children": children, "child_partials": dv,
            "physical_weights": (q, p), "denominator": denominator,
            "z": z, "residual": residual}


def paid_input(x, modality, sign):
    """Declared synthetic visible state transition, independent of targets."""
    out = list(x)
    out[modality] += 0.12*(modality+1)
    out[4] += 0.35*sign
    return tuple(out)


def forward(theta, fixture, banks, *, deterministic=False):
    if len(theta) != 54 or not all(math.isfinite(v) for v in theta):
        raise ValueError("Exactly 54 finite shared model parameters")
    eta, rows = fixture["eta"], []
    for i, row in enumerate(fixture["rows"]):
        x, fees = fixture["inputs"][i], row["fees"]
        root = encode(theta, x)
        stop = terminal(theta, root, banks[i], eta, deterministic=deterministic)
        action_values = [stop["value"] - float(fraction(fees["static_total"][15]))]
        continuations = []
        for m, law in enumerate(row["laws"]):
            leaves = tuple(terminal(theta, encode(theta, paid_input(x, m, sign)), banks[i], eta,
                                    deterministic=deterministic) for sign in (-1, 1))
            children = tuple(leaf["value"] - float(fraction(fees["terminal"][m])) for leaf in leaves)
            step = c0(children, law)
            action_values.append(step["value"] - float(fraction(fees["current"][m]))
                                 - float(fraction(fees["dynamic_root"])))
            continuations.append({"leaves": leaves, "c0": step})
        actor_pre = tuple(theta[49+a]+math.fsum(theta[34+3*a+j]*root["h"][j] for j in range(3))
                          for a in range(5))
        actor_sigmoid = tuple(sigmoid(v) for v in actor_pre)
        action = ce(tuple(action_values), tuple(4*v for v in actor_sigmoid), eta)
        rows.append({"root": root, "stop": stop, "continuations": tuple(continuations),
                     "action": action, "action_values": tuple(action_values),
                     "actor_sigmoid": actor_sigmoid,
                     "value": action["value"] - float(fraction(fees["critic"]))})
    context = ce(tuple(row["value"] for row in rows), (0.0, 0.0), eta)
    return {"value": context["value"], "rows": tuple(rows), "context": context}


def reverse(theta, tape, eta, *, mean_context=False, physical_credit=False, detach_terminal=False):
    """Analytic full VJP; optional omissions are explicit qualification controls."""
    gradient = [0.0]*54
    context_weights = (0.5, 0.5) if mean_context else tape["context"]["posterior"]
    for row, context_seed in zip(tape["rows"], context_weights):
        action = row["action"]
        qbar = tuple(context_seed*p for p in action["posterior"])
        root_hbar = [0.0]*3
        if not detach_terminal:
            root_hbar = terminal_reverse(theta, row["stop"], qbar[0], eta, gradient)
        for a in range(5):
            s = row["actor_sigmoid"][a]
            prebar = context_seed*(action["prior"][a]-action["posterior"][a])/eta*4*s*(1-s)
            gradient[49+a] += prebar
            for j in range(3):
                gradient[34+3*a+j] += prebar*row["root"]["h"][j]
                root_hbar[j] += prebar*theta[34+3*a+j]
        if not detach_terminal:
            for m, continuation in enumerate(row["continuations"]):
                key = "physical_weights" if physical_credit else "child_partials"
                for leaf, partial in zip(continuation["leaves"], continuation["c0"][key]):
                    hbar = terminal_reverse(theta, leaf, qbar[m+1]*partial, eta, gradient)
                    encode_reverse(theta, leaf["encoded"], hbar, gradient)
        encode_reverse(theta, row["root"], root_hbar, gradient)
    return tuple(gradient)
