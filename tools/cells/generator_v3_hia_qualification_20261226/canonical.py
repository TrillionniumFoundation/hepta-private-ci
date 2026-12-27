"""Independent host encoding and policy checks; no Rust or HIA execution here."""
from copy import deepcopy
from hashlib import sha256
import json

ZERO = "00" * 32
ONE = 1 << 32
I64_MIN, I64_MAX, U128_MAX = -(1 << 63), (1 << 63) - 1, (1 << 128) - 1
SURFACES = ["LearnableParameter", "Authority", "Evaluator", "Deletion", "RuntimeTopology", "Credential"]
REASONS = ["MissingOwnerEvidence", "PolicyDisabled", "ProtectedSurface", "UnsupportedParameter"]
TERMINALS = ["UpdateCandidates", "ZeroEligibleSignals", "PolicyDisabledUpdates", "NoAdmissibleUpdate"]


class Rejected(Exception):
    pass


def reject(name, identifier=None, policy=False):
    value = name if identifier is None else f"{name}({json.dumps(identifier)})"
    raise Rejected(f"MutationPolicy({value})" if policy else value)


def uint(value, size=4):
    return int(value).to_bytes(size, "big")


def raw(value):
    return int(value).to_bytes(8, "big", signed=True)


def frame(value):
    encoded = value.encode("ascii")
    return uint(len(encoded)) + encoded


def digest(value):
    return bytes.fromhex(value)


def context(value):
    window = value["window"]
    return digest(value["selected_artifact_digest"]) + frame(window["window_id"]) + digest(window["window_digest"])


def domain(value):
    return ("hepta.plasticity." + value + "\0").encode("ascii")


def policy_hash(policy):
    data = domain("parameter-mutation-policy.v1") + frame(policy["policy_id"])
    data += digest(policy["mutation_grammar_digest"]) + context(policy) + uint(len(policy["rules"]))
    for rule in policy["rules"]:
        data += frame(rule["parameter_id"]) + frame(rule["layer_id"]) + bytes([SURFACES.index(rule["surface"])])
        data += raw(rule["minimum_delta"]) + raw(rule["maximum_delta"])
    return sha256(data).hexdigest()


def verify_policy(policy):
    for field, error in [("mutation_grammar_digest", "EmptyMutationGrammar"),
                         ("selected_artifact_digest", "EmptyArtifact")]:
        if policy[field] == ZERO:
            reject(error, policy=True)
    if policy["window"]["window_digest"] == ZERO:
        reject("EmptyWindow", policy=True)
    if len(policy["rules"]) > 4096:
        reject("RuleLimit", policy=True)
    rules, seen = sorted(policy["rules"], key=lambda x: x["parameter_id"]), set()
    for rule in rules:
        parameter = rule["parameter_id"]
        if parameter in seen:
            reject("DuplicateParameter", parameter, policy=True)
        seen.add(parameter)
        if int(rule["minimum_delta"]) > int(rule["maximum_delta"]):
            reject("InvertedBounds", parameter, policy=True)
    if rules != policy["rules"] or policy["policy_digest"] == ZERO or policy_hash(policy) != policy["policy_digest"]:
        reject("DigestMismatch", policy=True)


def canonical_profile(profile):
    p = deepcopy(profile)
    if p["selected_artifact_digest"] == ZERO:
        reject("EmptyDigest", "selected artifact")
    if p["window"]["window_digest"] == ZERO:
        reject("EmptyDigest", "window")
    if not 1 <= len(p["norm_layers"]) <= 256:
        reject("NormLayerCountOutOfRange")
    if len(p["update_scales"]) > 31:
        reject("ScaleCountOutOfRange")
    if len(p["signals"]) * max(1, len(p["update_scales"])) > 4096:
        reject("SignalLimitExceeded")
    policy = p["mutation_policy"]
    verify_policy(policy)
    p["norm_layers"].sort(key=lambda x: x["layer_id"])
    layers = set()
    for layer in p["norm_layers"]:
        if layer["layer_id"] in layers:
            reject("DuplicateNormLayer", layer["layer_id"])
        layers.add(layer["layer_id"])
        if int(layer["baseline_squared_l2_raw_q64"]) == 0:
            reject("ZeroNormDenominator", layer["layer_id"])
    p["update_scales"].sort(key=int)
    scales = list(map(int, p["update_scales"]))
    if len(set(scales)) != len(scales):
        reject("DuplicateScale")
    if any(not 0 < value <= ONE for value in scales):
        reject("InvalidScale")
    p["signals"].sort(key=lambda x: (x["layer_id"], x["parameter_id"]))
    rules = {r["parameter_id"]: r for r in policy["rules"]}
    seen = set()
    # Policy was verified once against this private immutable copy. Rechecking
    # identical bytes per signal has the same result; the actual Rust does so.
    for signal in p["signals"]:
        parameter = signal["parameter_id"]
        if parameter in seen:
            reject("DuplicateParameter", parameter)
        seen.add(parameter)
        if signal["layer_id"] not in layers:
            reject("MissingNormLayer", signal["layer_id"])
        if signal["evidence_digest"] == ZERO:
            reject("EmptySignalEvidence", parameter)
        if int(signal["lower_bound"]) > int(signal["upper_bound"]):
            reject("InvertedBounds", parameter)
        if policy["selected_artifact_digest"] != p["selected_artifact_digest"]:
            reject("ArtifactMismatch", policy=True)
        if policy["window"] != p["window"]:
            reject("WindowMismatch", policy=True)
        if parameter not in rules:
            reject("MissingRule", parameter, policy=True)
        rule = rules[parameter]
        if rule["layer_id"] != signal["layer_id"]:
            reject("LayerMismatch", parameter, policy=True)
        if rule["surface"] != "LearnableParameter":
            reject("ProtectedSurface", parameter, policy=True)
        if int(signal["lower_bound"]) < int(rule["minimum_delta"]) or int(signal["upper_bound"]) > int(rule["maximum_delta"]):
            reject("BoundsEscape", parameter, policy=True)
    return p


def encoded_deltas(deltas):
    data = uint(len(deltas))
    for delta in deltas:
        data += frame(delta["layer_id"]) + frame(delta["parameter_id"])
        data += b"".join(raw(delta[key]) for key in ["delta", "lower_bound", "upper_bound"])
        data += digest(delta["evidence_digest"])
    return data


def generated_hash(p, candidates):
    data = domain("parameter-generator-profile.v3") + context(p) + uint(len(p["norm_layers"]))
    for layer in p["norm_layers"]:
        data += frame(layer["layer_id"]) + uint(layer["baseline_squared_l2_raw_q64"], 16)
    data += digest(p["mutation_policy"]["policy_digest"]) + uint(len(p["update_scales"]))
    data += b"".join(map(raw, p["update_scales"])) + uint(len(p["signals"]))
    for signal in p["signals"]:
        data += frame(signal["layer_id"]) + frame(signal["parameter_id"])
        data += b"".join(raw(signal[key]) for key in ["eligibility", "modulator", "learning_rate", "lower_bound", "upper_bound"])
        data += digest(signal["evidence_digest"])
    data += uint(len(candidates))
    for candidate in candidates:
        data += frame(candidate["candidate_id"]) + bytes([candidate["kind"] == "Update"])
        data += encoded_deltas(candidate["parameter_deltas"])
    return sha256(data).hexdigest()


def checked(value):
    if not 0 <= value <= U128_MAX:
        reject("Arithmetic")
    return value


def scalar_oracle(arguments):
    """Only diagnostic for a returned/trapped native call; never supplies its value."""
    e, m, eta, scale, lo, hi = arguments
    value = e
    for factor in [m, eta, scale]:
        product = value * factor
        value = abs(product) // ONE * (-1 if product < 0 else 1)
        if not I64_MIN <= value <= I64_MAX:
            raise OverflowError("sequential Q32 overflow")
    if lo > hi:
        raise ValueError("bounds")
    return min(hi, max(lo, value))
