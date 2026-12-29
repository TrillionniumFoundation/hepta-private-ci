"""Post-run exact filtering of retained certificates; never solve or evaluate a policy."""
import argparse
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import struct
import zipfile

PINS = {
    "eta_results": {"bytes": 211708, "sha256": "6e9afe587a976495c70c8731d7e5e3f6fb0266d1110f60c5153abdacb18ee026"},
    "q1_result": {"bytes": 88569, "sha256": "ba504d9cecdab5afe5c868b91042d51630d2ed16b78e6a40263443484b716c77"},
    "q1_fractions": {"bytes": 74807, "sha256": "acaaff57743ba9f4f22be33d4fe4c8914dc5ac2b225ebb2ae0c0c9fcf9407929"},
    "support_archive": {"bytes": 727420, "sha256": "fc1072463d66ab1a85eddde2353db431b0dc0f5c6756c58c92caec577cd31a94"},
    "constrained_source": {"bytes": 45232, "sha256": "3cfd20f6e31ba7ec4f6c59f91e0f9f5eaa291ce0033e614492309ab633d7f76b"},
}


def pin(raw):
    return {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}


def fraction_record(q):
    n = abs(q.numerator).to_bytes(max(1, (abs(q.numerator).bit_length() + 7) // 8), "big")
    d = q.denominator.to_bytes(max(1, (q.denominator.bit_length() + 7) // 8), "big")
    raw = struct.pack(">BII", int(q < 0), len(n), len(d)) + n + d
    scaled = q * (1 << 64)
    return {"negative": q < 0, "numerator_hex": format(abs(q.numerator), "x"),
            "denominator_hex": format(q.denominator, "x"), "sha256": sha256(raw).hexdigest(),
            "Q64": [scaled.numerator // scaled.denominator, -((-scaled.numerator) // scaled.denominator)],
            "display": float(q)}


def decode(ref, dictionary):
    row = dictionary[ref["sha256"]]
    q = F((-1 if row["negative"] else 1) * int(row["numerator_hex"], 16), int(row["denominator_hex"], 16))
    actual = fraction_record(q)
    assert actual["sha256"] == ref["sha256"] and actual["Q64"] == ref["Q64"]
    assert {key: actual[key] for key in ("negative", "numerator_hex", "denominator_hex")} == row
    return q


def run(args):
    raw = {}
    for name, expected in PINS.items():
        raw[name] = Path(getattr(args, name)).read_bytes()
        assert pin(raw[name]) == expected, name
    eta_results = json.loads(raw["eta_results"])
    q1 = json.loads(raw["q1_result"])
    dictionary = json.loads(raw["q1_fractions"])["fractions"]
    baseline = decode(q1["baselines"][0]["root_SUBMIT0"]["J"], dictionary)
    risk = decode(q1["baselines"][0]["E6_budgets"]["CVaR"], dictionary)
    secondary_risk = decode(q1["baselines"][1]["E6_budgets"]["CVaR"], dictionary)
    with zipfile.ZipFile(args.support_archive) as z:
        manifest_raw = z.read("MANIFEST.json")
        assert pin(manifest_raw) == {"bytes": 3387, "sha256": "f3c5d98e15e487ca3a4c2dd668b08f24d505e9142296e1fbc23dd4c551d37ff5"}
        manifest = json.loads(manifest_raw)["files"]
        members = {}
        member_pins = {}
        for name in ("POLICIES.private.json", "CLOSURE_LAYOUT.private.json", "PREVIOUS_RESULT.private.json", "PROVENANCE.json"):
            body = z.read(name)
            expected = {key: manifest[name][key] for key in ("bytes", "sha256")}
            assert pin(body) == expected
            members[name], member_pins[name] = json.loads(body), expected
    family, previous = members["POLICIES.private.json"], members["PREVIOUS_RESULT.private.json"]
    assert family["completed"] and family["all_eta_complete_before_selection"]
    assert previous["completed"] and previous["global_eta_unconstrained_optimality_verified"]
    assert previous["completed_eta_count"] == eta_results["completed_eta_count"] == 276
    assert {key: previous["frozen_policy_family"][key] for key in ("bytes", "sha256")} == member_pins["POLICIES.private.json"]
    assert members["PROVENANCE.json"]["previous_result"] == member_pins["PREVIOUS_RESULT.private.json"]
    nodes = members["CLOSURE_LAYOUT.private.json"]["nodes"]
    assert len(nodes) == 396
    etas = sorted({F(node["fee"]) + offset for node in nodes for offset in (-1, 0, 1)})
    rows, origins, statuses, classifications = [], Counter(), Counter(), Counter()
    assert len(etas) == len(family["eta_policies"]) == len(previous["eta_records"]) == len(eta_results["rows"]) == 276
    for ordinal, (eta, stored, prior, original) in enumerate(zip(etas, eta_results["rows"], family["eta_policies"], previous["eta_records"])):
        assert ordinal == stored["ordinal"] == prior["ordinal"] == original["ordinal"]
        assert eta == F(stored["eta"]) == F(prior["eta"]) == F(original["eta"])
        assert prior["score"] == original["score"]
        inherited = F(prior["score"]["Q48"][1], 1 << 48)
        inherited_record = fraction_record(inherited)
        old_inherited = stored["inherited_unconstrained_upper"]
        assert inherited_record["sha256"] == old_inherited["sha256"] and inherited_record["Q64"] == old_inherited["Q64"]
        bound_record = stored["rigorous_upper"]
        if bound_record["sha256"] == old_inherited["sha256"]:
            origin = "retained_unconstrained_Bellman_Q48_upper"
            assert bound_record == old_inherited
        else:
            origin = "retained_exact_repaired_constrained_dual_upper"
            assert stored["status"] == 0 and stored["solver_success"]
            assert bound_record == stored["rigorous_repaired_dual_upper"]
            assert bound_record["Q64"][1] <= old_inherited["Q64"][1]
        if stored["status"] != 0:
            assert origin == "retained_unconstrained_Bellman_Q48_upper"
            if eta <= risk and stored["status"] == 2:
                assert stored["numerical_infeasible_is_not_a_proof"] is True
        assert stored["excluded_from_global_upper_by_exact_eta_bound"] == (eta > risk)
        bound = F(bound_record["Q64"][1], 1 << 64)
        difference = bound - baseline
        if eta > risk:
            classification, reason = "excluded_eta_above_risk_cap", "H_eta >= eta > original risk cap; no use of numerical infeasible"
        elif difference <= 0:
            classification, reason = "excluded_no_strict_primary_gain", "retained rigorous primary upper Q64 ceiling <= exact own-law SUBMIT0 J"
        else:
            classification, reason = "retained_primary_eta", "the retained upper does not rule out strict primary gain"
        origins[origin] += 1
        statuses[str(stored["status"])] += 1
        classifications[classification] += 1
        rows.append({"ordinal": ordinal, "eta": str(eta), "eta_exact": fraction_record(eta),
                     "original_upper": bound_record, "original_upper_json_pointer": "/rows/" + str(ordinal) + "/rigorous_upper",
                     "upper_origin": origin, "original_numerical_status": stored["status"],
                     "original_numerical_status_used_as_proof": False,
                     "upstream_family_score": prior["score"], "upstream_inherited_upper": old_inherited,
                     "upper_ceiling_minus_exact_primary_baseline": fraction_record(difference),
                     "eta_minus_risk_cap": fraction_record(eta - risk),
                     "classification": classification, "reason": reason})
    retained = [row["ordinal"] for row in rows if row["classification"] == "retained_primary_eta"]
    secondary = [{"ordinal": i, "eta": str(eta)} for i, eta in enumerate(etas) if eta <= secondary_risk]
    result = {"schema": "hepta-saved-eta-readonly-screen-v1", "completed": True,
              "input_pins": PINS, "support_member_pins": member_pins,
              "inherited_certificates_not_recomputed": True,
              "origin_contract": "Original run() retains prior_upper from the upstream Bellman Q48 ceiling when a numerical solve is unresolved; success may replace it with a verified repaired dual. This analysis binds each saved source and does not use status2 as a proof.",
              "primary_baseline_J": fraction_record(baseline), "primary_risk_cap": fraction_record(risk),
              "secondary_risk_cap": fraction_record(secondary_risk), "classifications": dict(classifications),
              "upper_origins": dict(origins), "original_numerical_statuses": dict(statuses),
              "retained_primary_ordinals": retained, "secondary_eta_grid_after_exact_risk_bound": secondary,
              "secondary_eta_screened_by_new_dual_or_LP": False,
              "logical_scope": "Any strictly positive true-CVaR shared gain must use one of the retained primary optimizing eta values; this is necessary, not sufficient.",
              "new_LPs": 0, "new_DPs": 0, "new_PMFS": 0, "new_policies": 0, "model_calls": 0,
              "original_scientific_files_changed": False, "rows": rows}
    output = Path(args.output)
    with output.open("xb") as f:
        f.write((json.dumps(result, sort_keys=True, indent=2) + "\n").encode())
    print(json.dumps({"result": pin(output.read_bytes()), "classifications": dict(classifications),
                      "upper_origins": dict(origins), "retained_primary_ordinals": retained,
                      "secondary_eta_count": len(secondary), "new_LPs": 0, "new_PMFS": 0}, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in PINS:
        parser.add_argument("--" + name.replace("_", "-"), required=True)
    parser.add_argument("--output", required=True)
    run(parser.parse_args())
