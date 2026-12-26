"""Hard terminal scoring and explicitly proposal-only Gaussian score bars.

Source-only candidate. No C0 backup, RNG, model call, or optimizer lives here.
Callers retain every returned compose result before scoring or another call.
"""
from fractions import Fraction
from hashlib import sha256
import math
import numpy as np
import natural400_media as media
import memory_codec as memory
import neural_media_codecs as codec
from natural400_common import checked, owned, seal

ETA = Fraction(4)
UNIT_PRICE = Fraction(1, 2000)
SETUP = Fraction(1, 1024)
COPY_SAMPLE_PRICE = Fraction(1, 1 << 24)
COPY_STOP = Fraction(1, 256)
PROFILE = "natural400.actual15.dynamic16_34_52.proposal_gaussian.v1"


def _fraction(value, name):
    if type(value) is not Fraction:
        raise TypeError(name + " must be an exact Fraction")
    return value


def fees(packet, *, mode, depth=0):
    """Return totals only; nonlinear C0 fee timing remains the core's contract."""
    media.validate_packet(packet)
    if type(depth) is not int or not 0 <= depth <= 2:
        raise ValueError("Exact integer depth in 0..2")
    samples = sum(item.visible_count for item in packet.memories)
    observed_bytes = sum(len(item.raw) for item in packet.memories)
    if mode == "static" and depth == 0:
        units, operation, copy = 15, 15 * UNIT_PRICE, samples * COPY_SAMPLE_PRICE
    elif mode == "dynamic":
        units = 16 + 18 * depth
        operation, copy = units * UNIT_PRICE, samples * COPY_SAMPLE_PRICE
    elif mode == "copy" and depth == 0:
        units, operation, copy = None, COPY_STOP, observed_bytes * COPY_SAMPLE_PRICE
    else:
        raise ValueError("Static/copy have depth zero; dynamic uses cap52")
    return {"profile": PROFILE, "mode": mode, "depth": depth,
            "abstract_path_units": units, "operation_fee": operation,
            "setup_fee": SETUP, "copy_fee": copy,
            "visible_sample_count": samples, "observed_payload_bytes": observed_bytes,
            "external_total_fee": operation + SETUP + copy,
            "c0_fee_timing": "owned_by_core_no_backup_in_terminal"}


def _emission_id(packet, emitted):
    media.validate_packet(packet)
    if type(emitted) is not dict:
        raise TypeError("Explicit returned emission mapping")
    if emitted.get("observation_identity") != packet.identity:
        raise ValueError("Emission observation differs")
    payloads = emitted.get("payloads")
    if type(payloads) is not tuple or len(payloads) != 4:
        raise ValueError("Four complete payloads")
    h = sha256(("natural400.emission.v1:" + packet.identity).encode("ascii"))
    for raw in payloads:
        if type(raw) is not bytes:
            raise TypeError("Original immutable payload bytes")
        h.update(len(raw).to_bytes(8, "big")); h.update(raw)
    return h.hexdigest()


def copy_actual(packet):
    """Return four observed payloads; no head, QVI, actor, or encoder call."""
    media.validate_packet(packet)
    payloads = tuple(item.raw for item in packet.memories)
    decoded = tuple(codec.decode(m, raw) for m, raw in enumerate(payloads))
    for item, value in zip(packet.memories, decoded):
        memory.assert_visible(item, value)
    return {"payloads": payloads, "decoded": decoded,
            "observation_identity": packet.identity, "target_accesses": 0,
            "complete_heads_consumed": 0, "copy_only": True}


def score_leaf(packet, emitted, targets, *, mode, depth=0):
    """Targets enter only here, after a separate target-free generation return."""
    tariff = fees(packet, mode=mode, depth=depth)
    if (type(emitted.get("complete_heads_consumed")) is not int
            or emitted.get("complete_heads_consumed") != (0 if mode == "copy" else 4)):
        raise ValueError("Output producer and tariff disagree")
    emission = _emission_id(packet, emitted)
    quality = media.exact_reward(packet, emitted, targets)
    gross = quality["joint"]
    if type(gross) is not Fraction or not 0 <= gross <= 1:
        raise ValueError("Actual exact gross quality outside [0,1]")
    return {"observation_identity": packet.identity, "emission_identity": emission,
            "target_identity": sha256(repr(targets).encode("utf-8")).hexdigest(),
            "quality": quality, "gross_quality": gross, "fees": tariff,
            "external_net_reward": gross - tariff["external_total_fee"],
            "proposal_identity": emitted.get("proposal_identity"),
            "proposal_sign": emitted.get("proposal_sign"),
            "is_ndu_value": False, "hard_codec_gradient_claimed": False}


def conditional_actual(scores, probabilities):
    """One emission, explicit joint target law; no inferred posterior or C0 leaf."""
    if type(scores) is not tuple or not scores or type(probabilities) is not tuple:
        raise ValueError("Explicit nonempty finite conditional target law")
    if len(scores) != len(probabilities):
        raise ValueError("One probability per retained hard score")
    for p in probabilities:
        _fraction(p, "Target probability")
        if p < 0:
            raise ValueError("Negative target mass")
    if sum(probabilities, Fraction()) != 1:
        raise ValueError("Target law must already sum to one exactly")
    first = scores[0]
    identity = (first["observation_identity"], first["emission_identity"],
                first["fees"], first["proposal_identity"], first["proposal_sign"])
    quality_mean = Fraction()
    terms, converted_probabilities = [], []
    for p, item in zip(probabilities, scores):
        current = (item["observation_identity"], item["emission_identity"],
                   item["fees"], item["proposal_identity"], item["proposal_sign"])
        if current != identity:
            raise ValueError("Conditional targets must score the same emission and fee")
        gross = _fraction(item["gross_quality"], "Gross quality")
        fee = _fraction(item["fees"]["external_total_fee"], "Path fee")
        net = _fraction(item["external_net_reward"], "External net reward")
        if not 0 <= gross <= 1 or not 0 <= fee <= 1 or net != gross - fee:
            raise ValueError("Exact hard score/fee mismatch")
        pf = float(p)
        if p > 0 and (not math.isfinite(pf) or pf <= 0):
            raise FloatingPointError("Positive target mass lost during F64 conversion")
        term = math.exp(-float(ETA) * float(net))
        if not math.isfinite(term) or term <= 0:
            raise FloatingPointError("Nonpositive/nonfinite external moment term")
        terms.append(term); converted_probabilities.append(pf)
        quality_mean += p * gross
    products = tuple(p * term for p, term in zip(converted_probabilities, terms))
    if any(p > 0 and value == 0 for p, value in zip(probabilities, products)):
        raise FloatingPointError("Positive target-moment product underflow")
    moment = math.fsum(products)
    if not math.isfinite(moment) or moment <= 0:
        raise FloatingPointError("Invalid finite conditional external moment")
    return {"gross_quality_mean_exact": quality_mean,
            "external_moment_f64": moment, "external_log_moment_f64": math.log(moment),
            "probabilities_exact": probabilities,
            "probability_mass_after_f64_conversion": math.fsum(converted_probabilities),
            "exponential_terms_f64": tuple(terms), "weighted_terms_f64": products,
            "eta_exact": ETA, "moment_is_outward_interval": False,
            "is_ndu_leaf_definition": False}


def score_tree(tree, emitted, targets):
    """Consume core.emit_all(tree); targets are one complete quartet per row."""
    tree.validate()
    paths = set(tree.nodes); n = len(tree.packets)
    if type(emitted) is not dict or set(emitted) != paths:
        raise ValueError("Every retained node must have its actual complete emissions")
    if type(targets) is not tuple or len(targets) != n:
        raise ValueError("One explicit reward target quartet per observation")
    if any(type(row) is not tuple or len(row) != 4 for row in targets):
        raise ValueError("Four target modalities per observation")
    scores, gross, moments = {}, {}, {}
    for path in sorted(paths, key=lambda p: (len(p), p)):
        rows = emitted[path]
        if type(rows) is not tuple or len(rows) != n:
            raise ValueError("Complete per-node batch of returned emissions")
        if any(item.get("proposal_identity") is not None for item in rows):
            raise ValueError("Proposal emissions cannot enter the actual acceptance graph")
        mode = "static" if tree.static else "dynamic"
        returned = tuple(score_leaf(packet, item, target, mode=mode, depth=len(path))
                         for packet, item, target in zip(tree.packets, rows, targets))
        scores[path] = returned
        gross[path] = owned(np.array([float(item["gross_quality"]) for item in returned],
                                     dtype="<f8"))
        moments[path] = tuple(conditional_actual((item,), (Fraction(1),))
                              for item in returned)
    binding = {"core_tree_identity": tree.identity,
               "owner_identity": tree.owner.identity,
               "input_identity": tree.input_tape.identity,
               "nodes": tuple((path, tree.nodes[path].identity)
                              for path in sorted(paths, key=lambda p: (len(p), p)))}
    return {"tree_binding": binding, "exact_hard_scores": scores, "gross_quality_f64": gross,
            "singleton_target_external_moments": moments,
            "target_law_scope": "supplied_scoring_targets_not_learned_posterior",
            "c0_backup_performed": False, "physical_path_probabilities_applied": False}


_PAIR_ARRAYS = ("means", "epsilon", "preclip_plus", "preclip_minus", "plus", "minus")


def _row_shape(mode):
    return (64, 257) if mode == 0 else (codec.LENGTHS[mode],)


def _active_shape(packet, mode):
    count = len(packet.memories[mode].missing)
    return (count, 94) if mode == 0 else (count,)


def _selected(array, indices, mode):
    return array[indices, 33:127] if mode == 0 else array[indices]


def _put_selected(array, indices, mode, values):
    if mode == 0:
        array[indices, 33:127] = values
    else:
        array[indices] = values


def _pair_identity(pair):
    arrays = [("scales", pair["scales"])]
    for key in _PAIR_ARRAYS:
        arrays.extend((key + "_" + str(m), pair[key][m]) for m in range(4))
    return seal("natural400.proposal.pair.v1:" + pair["observation_identity"], arrays)


def make_proposal_pair(packet, means, epsilon, sigmas):
    """No RNG/target access. epsilon has ONLY the consumed missing coordinates."""
    media.validate_packet(packet)
    if any(type(items) is not tuple or len(items) != 4 for items in (means, epsilon, sigmas)):
        raise ValueError("Four explicit mean, Gaussian draw, and fixed-scale blocks")
    if any(type(x) is not float or not math.isfinite(x) or x <= 0 for x in sigmas):
        raise ValueError("Four finite strictly positive predeclared float scales")
    for m in range(4):
        checked(means[m], _row_shape(m), "complete proposal mean")
        checked(epsilon[m], _active_shape(packet, m), "explicit missing-coordinate noise")
        if m and np.any(np.abs(means[m]) > 1):
            raise ValueError("Original numeric mean must satisfy the head output domain")
    pair = {"observation_identity": packet.identity, "proposal_only": True,
            "means": tuple(owned(x) for x in means),
            "epsilon": tuple(owned(x) for x in epsilon),
            "scales": owned(np.array(sigmas, dtype="<f8"))}
    plus, minus, preplus, preminus = [], [], [], []
    for m in range(4):
        indices = np.array(packet.memories[m].missing, dtype=np.intp)
        active = _selected(pair["means"][m], indices, m)
        with np.errstate(over="raise", invalid="raise"):
            delta = pair["scales"][m] * pair["epsilon"][m]
            up, down = active + delta, active - delta
        if not np.isfinite(up).all() or not np.isfinite(down).all():
            raise FloatingPointError("Nonfinite proposal; no automatic resampling")
        a, b = pair["means"][m].copy(), pair["means"][m].copy()
        _put_selected(a, indices, m, np.clip(up, -1, 1) if m else up)
        _put_selected(b, indices, m, np.clip(down, -1, 1) if m else down)
        preplus.append(owned(up)); preminus.append(owned(down))
        plus.append(owned(a)); minus.append(owned(b))
    pair.update(preclip_plus=tuple(preplus), preclip_minus=tuple(preminus),
                plus=tuple(plus), minus=tuple(minus))
    pair["identity"] = _pair_identity(pair)
    return pair


def _validate_pair(packet, pair):
    media.validate_packet(packet)
    if pair.get("observation_identity") != packet.identity or pair.get("proposal_only") is not True:
        raise ValueError("Proposal observation/profile differs")
    checked(pair["scales"], (4,), "proposal scales")
    if np.any(pair["scales"] <= 0):
        raise ValueError("Positive proposal scales")
    for key in _PAIR_ARRAYS:
        if type(pair[key]) is not tuple or len(pair[key]) != 4:
            raise ValueError("Complete retained proposal array tuple")
        for m in range(4):
            shape = _row_shape(m) if key in ("means", "plus", "minus") else _active_shape(packet, m)
            checked(pair[key][m], shape, "proposal " + key)
    if _pair_identity(pair) != pair["identity"]:
        raise ValueError("Proposal words changed")
    return pair


def compose_proposal(packet, pair, sign):
    """One call at a time: retain this return before the other sign or scoring."""
    _validate_pair(packet, pair)
    if type(sign) is not int or sign not in (-1, 1):
        raise ValueError("Explicit antithetic sign")
    result = media.compose(packet, pair["plus" if sign == 1 else "minus"])
    return {**result, "proposal_identity": pair["identity"], "proposal_sign": sign}


def proposal_output_bars(packet, pair, plus_scores, minus_scores, probabilities):
    """Two separate UNNORMALIZED score bars; neither is a hard-codec derivative."""
    _validate_pair(packet, pair)
    for sign, scores in ((1, plus_scores), (-1, minus_scores)):
        if type(scores) is not tuple or not scores:
            raise ValueError("Complete post-generation conditional score tuple")
        for item in scores:
            if (item["observation_identity"] != packet.identity
                    or item["proposal_identity"] != pair["identity"]
                    or item["proposal_sign"] != sign):
                raise ValueError("Scores belong to another proposal pair/sign")
    if len(plus_scores) != len(minus_scores):
        raise ValueError("Same complete target law for both signs")
    if any(a["target_identity"] != b["target_identity"] or a["fees"] != b["fees"]
           for a, b in zip(plus_scores, minus_scores)):
        raise ValueError("Antithetic target order or fees differ")
    plus = conditional_actual(plus_scores, probabilities)
    minus = conditional_actual(minus_scores, probabilities)
    quality_delta = float((plus["gross_quality_mean_exact"] -
                           minus["gross_quality_mean_exact"]) / 2)
    moment_delta = (plus["external_moment_f64"] - minus["external_moment_f64"]) / 2
    quality_bars, moment_bars = [], []
    for m in range(4):
        indices = np.array(packet.memories[m].missing, dtype=np.intp)
        with np.errstate(over="raise", invalid="raise", divide="raise"):
            score = pair["epsilon"][m] / pair["scales"][m]
            qb, mb = quality_delta * score, moment_delta * score
        if not np.isfinite(qb).all() or not np.isfinite(mb).all():
            raise FloatingPointError("Nonfinite Gaussian score proposal bar")
        quality = np.zeros(_row_shape(m), dtype="<f8")
        moment = np.zeros(_row_shape(m), dtype="<f8")
        _put_selected(quality, indices, m, qb)
        _put_selected(moment, indices, m, mb)
        quality_bars.append(owned(quality)); moment_bars.append(owned(moment))
    return {"proposal_identity": pair["identity"], "proposal_only": True,
            "observation_identity": packet.identity,
            "fees": dict(plus_scores[0]["fees"]),
            "probabilities_exact": probabilities,
            "target_identities": tuple(item["target_identity"] for item in plus_scores),
            "gross_quality_output_bars": tuple(quality_bars),
            "external_moment_output_bars": tuple(moment_bars),
            "plus_conditional": plus, "minus_conditional": minus,
            "pair_gross_quality_mean_exact":
                (plus["gross_quality_mean_exact"] + minus["gross_quality_mean_exact"]) / 2,
            "pair_external_moment_mean_f64":
                (plus["external_moment_f64"] + minus["external_moment_f64"]) / 2,
            "bar_wrt": "head_outputs_numeric_tanh_means_and_text_logits",
            "finite_sample_c0_or_ce_unbiased_gradient_claimed": False}


def retention_view(value):
    """Lossless typed snapshot view, NOT a call to json.dumps on raw results.

    Arrays stay arrays for Store.snapshot; bytes/Fraction become explicit
    primitives. No arbitrary owner/tree/dataclass is silently stringified.
    """
    if type(value) is np.ndarray:
        if value.dtype.hasobject:
            raise TypeError("No object arrays in terminal originals")
        return value
    if type(value) is Fraction:
        return {"terminal_kind": "fraction",
                "numerator_decimal": str(value.numerator),
                "denominator_decimal": str(value.denominator)}
    if type(value) is bytes:
        return {"terminal_kind": "bytes", "size": len(value),
                "sha256": sha256(value).hexdigest(), "complete_hex": value.hex()}
    if type(value) is tuple:
        return tuple(retention_view(x) for x in value)
    if type(value) is list:
        return [retention_view(x) for x in value]
    if type(value) is dict:
        if all(type(k) is str and k.isascii() and k.replace("_", "").isalnum() for k in value):
            return {k: retention_view(v) for k, v in value.items()}
        return {"terminal_kind": "ordered_mapping",
                "items": tuple((retention_view(k), retention_view(v))
                               for k, v in value.items())}
    if value is None or type(value) in (int, str, bool, float):
        return value
    raise TypeError("Unsupported terminal retention value: " + type(value).__name__)
