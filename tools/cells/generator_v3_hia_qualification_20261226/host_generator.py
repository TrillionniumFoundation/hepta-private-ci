"""Research differential host. Only the injected delta function executes HIA."""
from hashlib import sha256
from canonical import (REASONS, TERMINALS, ZERO, Rejected, canonical_profile, checked,
                       context, digest, domain, encoded_deltas, frame, generated_hash,
                       raw, reject, uint)


def generate(profile, native_delta):
    p = canonical_profile(profile)
    norms = {x["layer_id"]: int(x["baseline_squared_l2_raw_q64"]) for x in p["norm_layers"]}
    baseline = 0
    for value in norms.values():
        baseline = checked(baseline + value)
    no_change_id = "candidate:no-change:" + sha256(domain("parameter-candidate.no-change.v3") + context(p)).hexdigest()
    candidates = [{"candidate_id": no_change_id, "kind": "NoChange", "parameter_deltas": []}]
    seen = {no_change_id}
    for scale in p["update_scales"]:
        deltas = []
        for signal in p["signals"]:
            arguments = [int(signal[key]) for key in ["eligibility", "modulator", "learning_rate"]]
            arguments += [int(scale), int(signal["lower_bound"]), int(signal["upper_bound"])]
            value = native_delta(arguments)
            if value:
                item = {key: signal[key] for key in ["layer_id", "parameter_id", "lower_bound", "upper_bound", "evidence_digest"]}
                deltas.append({**item, "delta": str(value)})
        if not deltas:
            continue
        layer_delta, total = {}, 0
        for item in deltas:
            squared = int(item["delta"]) ** 2
            layer = item["layer_id"]
            layer_delta[layer] = checked(layer_delta.get(layer, 0) + squared)
            total = checked(total + squared)
        admitted = True
        for layer, squared in sorted(layer_delta.items()):
            if checked(squared * 10**12) > checked(norms[layer] * 5000**2):
                admitted = False
                break
        if not admitted or checked(total * 10**12) > checked(baseline * 2500**2):
            continue
        candidate_id = "candidate:update:" + sha256(domain("parameter-candidate.update.v3") + context(p) + encoded_deltas(deltas)).hexdigest()
        if candidate_id not in seen:
            seen.add(candidate_id)
            candidates.append({"candidate_id": candidate_id, "kind": "Update", "parameter_deltas": deltas})
    candidates.sort(key=lambda x: x["candidate_id"])
    return {"selected_artifact_digest": p["selected_artifact_digest"], "window": p["window"],
            "norm_layers": p["norm_layers"], "candidates": candidates,
            "generator_digest": generated_hash(p, candidates)}


def coverage(profile, generated, request):
    expected = sorted(request["expected_parameters"])
    if not expected:
        reject("EmptyExpectedParameterSet")
    if request["owner_frontier_digest"] == ZERO:
        reject("EmptyOwnerFrontier")
    for first, second in zip(expected, expected[1:]):
        if first == second:
            reject("DuplicateExpectedParameter", first)
    actual = sorted(signal["parameter_id"] for signal in profile["signals"])
    for parameter in actual:
        if parameter not in expected:
            reject("UnexpectedSignal", parameter)
    gaps = sorted(request["gaps"], key=lambda x: (x["parameter_id"], REASONS.index(x["reason"]), x["evidence_digest"]))
    for gap in gaps:
        parameter = gap["parameter_id"]
        if gap["evidence_digest"] == ZERO:
            reject("CoverageGapEvidenceMissing", parameter)
        if parameter in actual or parameter not in expected:
            reject("UnexpectedCoverageGap", parameter)
    for first, second in zip(gaps, gaps[1:]):
        if first["parameter_id"] == second["parameter_id"]:
            reject("DuplicateCoverageGap", first["parameter_id"])
    for parameter in expected:
        if parameter not in actual and not any(gap["parameter_id"] == parameter for gap in gaps):
            reject("MissingCoverageGap", parameter)
    expected_digest = sha256(domain("expected-parameter-set.v1") + uint(len(expected)) + b"".join(map(frame, expected))).hexdigest()
    actual_digest = sha256(domain("actual-signal-set.v1") + uint(len(actual)) + b"".join(map(frame, actual))).hexdigest()
    scales = sorted(profile["update_scales"], key=int)
    scale_digest = sha256(domain("scale-policy.v1") + uint(len(scales)) + b"".join(map(raw, scales))).hexdigest()
    terminal = ("UpdateCandidates" if any(x["kind"] == "Update" for x in generated["candidates"])
                else "ZeroEligibleSignals" if not profile["signals"]
                else "PolicyDisabledUpdates" if not scales else "NoAdmissibleUpdate")
    result = {"expected_parameter_set_digest": expected_digest, "actual_signal_set_digest": actual_digest,
              "gaps": gaps, "scale_policy_digest": scale_digest,
              "mutation_grammar_digest": profile["mutation_policy"]["mutation_grammar_digest"],
              "selected_artifact_digest": profile["selected_artifact_digest"], "window": profile["window"],
              "owner_frontier_digest": request["owner_frontier_digest"], "terminal": terminal}
    data = domain("generator-coverage-receipt.v1")
    data += b"".join(digest(result[key]) for key in ["expected_parameter_set_digest", "actual_signal_set_digest", "scale_policy_digest", "mutation_grammar_digest"])
    data += context(result) + digest(result["owner_frontier_digest"]) + bytes([TERMINALS.index(terminal)]) + uint(len(gaps))
    for gap in gaps:
        data += frame(gap["parameter_id"]) + bytes([REASONS.index(gap["reason"])]) + digest(gap["evidence_digest"])
    result["coverage_digest"] = sha256(data).hexdigest()
    return result


def error(value):
    return {"status": "error", "error": str(value)}


def empty_result(name):
    return {"name": name, "coverage": {"status": "not_run"}, "generator_verify": None,
            "coverage_verify": None, "tamper_checks": {}}


def run_case(case, native_delta):
    result = empty_result(case["name"])
    try:
        generated = generate(case["profile"], native_delta)
    except Rejected as exc:
        result["generation"] = error(exc)
        return result
    result["generation"] = {"status": "ok", "value": generated,
                            "signing_payload_hex": (domain("parameter-generator.v3") + digest(generated["generator_digest"])).hex()}
    # These are specified whole-object mismatch expectations. Only the Rust side
    # actually invokes the production verifier for each tampered object.
    result["generator_verify"] = {"status": "ok"}
    for key in ["generator_digest", "candidate_identity", "candidate_omission"]:
        result["tamper_checks"][key] = error("GeneratorDigestMismatch")
    if len(generated["candidates"]) > 1:
        result["tamper_checks"]["candidate_order"] = error("GeneratorDigestMismatch")
    try:
        receipt = coverage(case["profile"], generated, case["coverage"])
    except Rejected as exc:
        result["coverage"] = error(exc)
        return result
    result["coverage"] = {"status": "ok", "value": receipt,
                          "signing_payload_hex": (domain("generator-coverage.v1") + digest(receipt["coverage_digest"])).hex()}
    result["coverage_verify"] = {"status": "ok"}
    for key in ["coverage_digest", "coverage_terminal"]:
        result["tamper_checks"][key] = error("CoverageDigestMismatch")
    return result
