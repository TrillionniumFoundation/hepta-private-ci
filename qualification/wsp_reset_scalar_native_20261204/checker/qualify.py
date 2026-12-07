"""Run the independent Rust checker and meaningful certificate corruptions.

No producer search is invoked. The actual precommitted certificate and exact
four-byte files are read once, bound by their identities, and never modified.
"""

import argparse
import copy
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import time


NAMES = ["Cargo.toml", "Cargo.lock", "rustfmt.toml", "src/main.rs", "src/rational.rs",
         "src/schema.rs", "src/verifier.rs", "src/source_identity.rs", "src/contract.json"]
CERT_SHA = "c1ceb52331b086d438691ebc7c02c70070424908a29819ae9b0fa5466c2b4a55"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def rational_add(value, amount):
    result = Fraction(*map(int, value)) + amount
    return [str(result.numerator), str(result.denominator)]


def run(binary, raw):
    start = time.perf_counter()
    p = subprocess.run([str(binary)], input=raw, stdout=subprocess.PIPE,
                       stderr=subprocess.PIPE, timeout=35, check=False)
    return p, time.perf_counter() - start


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--inputs", type=Path, required=True)
    parser.add_argument("--binary", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    source, inputs, binary = args.source.resolve(), args.inputs.resolve(), args.binary.resolve()
    args.output.mkdir(mode=0o700, exist_ok=False)
    frozen_names = ["PLAN.json", "CERTIFICATE.json", "candidate.f32", "baseline.f32",
                    "generate.py", "THEOREM.md"]
    frozen = {name: (inputs / name).read_bytes() for name in frozen_names}
    assert sha(frozen["CERTIFICATE.json"]) == CERT_SHA
    assert frozen["candidate.f32"].hex() == "3767bd3f" and frozen["baseline.f32"].hex() == "0000003f"
    identity = json.loads(subprocess.check_output([str(binary), "--source-identity"], timeout=5))
    source_digest = hashlib.sha256(b"hepta-reset-checker-named-source-v1\0")
    source_files = {}
    for name in NAMES:
        raw = (source / name).read_bytes()
        source_files[name] = {"bytes": len(raw), "sha256": sha(raw)}
        source_digest.update(name.encode() + b"\0" + len(raw).to_bytes(8, "big") + raw)
    assert identity["checker_source_sha256"] == source_digest.hexdigest()
    envelope = {
        "plan_json": frozen["PLAN.json"].decode(), "expected_plan_sha256": sha(frozen["PLAN.json"]),
        "certificate_json": frozen["CERTIFICATE.json"].decode(), "expected_certificate_sha256": CERT_SHA,
        "expected_checker_source_sha256": source_digest.hexdigest(),
        "candidate_f32_le_hex": frozen["candidate.f32"].hex(),
        "baseline_f32_le_hex": frozen["baseline.f32"].hex(),
        "source_files": [{"path": name, "utf8_contents": frozen[name].decode()}
                         for name in ["generate.py", "THEOREM.md"]],
    }
    raw = json.dumps(envelope, allow_nan=False).encode()
    p, elapsed = run(binary, raw)
    (args.output / "positive-envelope.json").write_bytes(raw)
    (args.output / "positive.stdout").write_bytes(p.stdout)
    (args.output / "positive.stderr").write_bytes(p.stderr)
    assert p.returncode == 0, p.stderr.decode(errors="replace")
    positive = json.loads(p.stdout)
    assert positive["status"] == "exact_fixed_contract_global_gap_verified"
    assert positive["leaf_count"] == 108 and positive["complete_original_domain_coverage"]
    assert positive["production_admission"] is False and positive["effect_authority"] is False
    reports = [{"case": "original_positive", "exit_code": p.returncode,
                "elapsed_seconds": elapsed, "stdout_sha256": sha(p.stdout), "input_sha256": sha(raw)}]

    def negative(name, mutate, expected_error):
        e = copy.deepcopy(envelope)
        c = json.loads(e["certificate_json"])
        plan = json.loads(e["plan_json"])
        mutate(e, c, plan)
        if plan != json.loads(envelope["plan_json"]):
            e["plan_json"] = json.dumps(plan, separators=(",", ":"))
            e["expected_plan_sha256"] = sha(e["plan_json"].encode())
            c["plan_sha256"] = e["expected_plan_sha256"]
        e["certificate_json"] = json.dumps(c, separators=(",", ":"))
        e["expected_certificate_sha256"] = sha(e["certificate_json"].encode())
        if name == "duplicate_certificate_key":
            e["certificate_json"] = e["certificate_json"].replace("{", '{"profile":"duplicate",', 1)
            e["expected_certificate_sha256"] = sha(e["certificate_json"].encode())
        p, duration = run(binary, json.dumps(e, allow_nan=False).encode())
        error = p.stderr.decode(errors="replace")
        assert p.returncode != 0 and expected_error in error, (name, p.returncode, error)
        reports.append({"case": name, "exit_code": p.returncode, "expected_error": expected_error,
                        "observed_error": error, "elapsed_seconds": duration})

    def set_c(key, value):
        return lambda e, c, p: c.__setitem__(key, value)

    negative("wrong_profile", set_c("profile", "hepta.reset.other"), "unsupported certificate profile")
    negative("wrong_taylor_order", set_c("taylor_order", 31), "Taylor order")
    negative("forged_zero_gap", set_c("global_gap_upper", ["0", "1"]), "global gap upper differs")
    negative("looser_gap_target", set_c("epsilon", ["1", "1000"]), "fixed global gap target")
    negative("wrong_global_upper", lambda e, c, p: c.__setitem__("global_upper", rational_add(c["global_upper"], 1)), "global objective upper differs")
    negative("forged_leaf_upper", lambda e, c, p: c["leaves"][0].__setitem__("upper", rational_add(c["leaves"][0]["upper"], -1)), "leaf objective upper bound differs")
    negative("unproved_derivative_label", lambda e, c, p: c["leaves"][0].__setitem__("bound_kind", "decreasing"), "derivative label")

    def remove_leaf(e, c, p, index):
        c["leaves"].pop(index)
        c["statistics"]["leaves"] -= 1
        c["statistics"]["partition_splits"] -= 1
    negative("missing_first_coverage", lambda e, c, p: remove_leaf(e, c, p, 0), "partition has a gap")
    negative("missing_last_coverage", lambda e, c, p: remove_leaf(e, c, p, -1), "final original endpoint")
    negative("duplicated_overlap", lambda e, c, p: c["leaves"][1].__setitem__("left", c["leaves"][0]["left"]), "partition has a gap")
    negative("nondyadic_endpoint", lambda e, c, p: c["leaves"][0].__setitem__("right", ["1", "3"]), "bounded dyadic representations")
    negative("over_budget_dyadic_endpoint", lambda e, c, p: c["leaves"][0].__setitem__("right", rational_add(c["leaves"][0]["left"], Fraction(1, 2**61))), "bounded dyadic representations")
    negative("unreduced_rational", lambda e, c, p: c["candidate"].__setitem__("r", [str(2*int(s)) for s in c["candidate"]["r"]]), "already be reduced")
    negative("oversized_rational", lambda e, c, p: c["candidate"].__setitem__("r", ["1"*4097, "1"]), "bounded canonical")

    def wrong_word(e, c, p, word):
        e["candidate_f32_le_hex"] = word.hex()
        c["candidate"]["f32_le_hex"] = word.hex()
        c["candidate"]["sha256"] = sha(word)
    original_word = int.from_bytes(frozen["candidate.f32"], "little")
    negative("different_serialized_f32", lambda e, c, p: wrong_word(e, c, p, (original_word+1).to_bytes(4,"little")), "serialized F32 rational differs")
    negative("nonfinite_serialized_f32", lambda e, c, p: wrong_word(e, c, p, bytes.fromhex("0000807f")), "positive normal finite F32")
    negative("signed_zero_parameter", lambda e, c, p: wrong_word(e, c, p, bytes.fromhex("00000080")), "positive normal finite F32")

    def change_baseline(e, c, p):
        c["baseline"] = copy.deepcopy(c["candidate"])
        e["baseline_f32_le_hex"] = e["candidate_f32_le_hex"]
    negative("changed_unedited_baseline", change_baseline, "unedited baseline changed")
    negative("forged_belief_mass", lambda e, c, p: c["belief_h_band"].__setitem__(0, ["0", "1"]), "initial belief Laplace mass differs")
    negative("wrong_edit_fee", set_c("assumed_edit_fee", ["0", "1"]), "one-time edit fee differs")
    negative("forged_net_gain", lambda e, c, p: c["fixture_net_gain_band"].__setitem__(0, rational_add(c["fixture_net_gain_band"][0], 1)), "fixture net value gain differs")
    negative("unbounded_all_state_net_claim", set_c("all_unbounded_states_net_improvement_with_positive_fee", True), "scope claims exceed")
    negative("production_authority_claim", set_c("production_adoption_eligible", True), "scope claims exceed")
    negative("foreign_source_content", lambda e, c, p: e["source_files"][0].__setitem__("utf8_contents", e["source_files"][0]["utf8_contents"]+"\n"), "source bytes differ")
    negative("wrong_checker_identity", lambda e, c, p: e.__setitem__("expected_checker_source_sha256", "0"*64), "checker source identity differs")
    negative("unknown_certificate_field", set_c("PASS", True), "unknown field")
    negative("duplicate_certificate_key", lambda e, c, p: None, "duplicate field")

    def changed_law(e, c, p):
        p["contract"]["drift"] = ["0", "1"]
        c["contract"]["drift"] = ["0", "1"]
    negative("coherently_rebound_wrong_physics", changed_law, "fixed physical, reward, fee or belief contract")
    negative("changed_plan_resource_contract", lambda e, c, p: p.__setitem__("maximum_splits", 8192), "resource/order contract changed")
    assert all((inputs/name).read_bytes() == raw for name, raw in frozen.items())
    assert all(sha((source/name).read_bytes()) == pin["sha256"] for name,pin in source_files.items())
    record = {"schema":"hepta.reset-scalar-independent-rust-qualification.v1",
              "passed": True, "cases": reports, "positive_cases":1, "negative_cases":len(reports)-1,
              "binary": {"path":str(binary),"bytes":binary.stat().st_size,"sha256":sha(binary.read_bytes())},
              "checker_source_sha256":source_digest.hexdigest(),"source_files":source_files,
              "inputs":{name:{"bytes":len(raw),"sha256":sha(raw)} for name,raw in frozen.items()},
              "frozen_sources_and_inputs_unchanged":True,"producer_search_invoked":False,
              "effect_authority":False,"production_admission":False}
    (args.output/"QUALIFICATION.json").write_text(json.dumps(record,indent=2,allow_nan=False)+"\n")
    print(json.dumps({"passed":True,"cases":len(reports),"positive_seconds":elapsed,
                      "qualification_sha256":sha((args.output/"QUALIFICATION.json").read_bytes())}))


if __name__ == "__main__":
    main()
