"""Replay archived HIA observations using exact Fraction oracles; no new native run."""
import argparse
import csv
from fractions import Fraction
import gzip
import hashlib
import json
from pathlib import Path


def require(condition, message):
    if not condition:
        raise ValueError(message)


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def completed(path):
    response = load(path)
    require(response["status"] == "completed", f"incomplete receipt: {path.name}")
    return response["result"]


def oracle(arguments):
    require(len(arguments) == 4, "wrong arity")
    require(all(type(x) is int and 0 <= x < 2**32 for x in arguments), "outside u32 domain")
    m0, m1, k0, k1 = arguments
    if max(k0, k1) > 2**24:
        return 2**64 - 1
    numerator = (Fraction(m0, 2**24) * Fraction(k0, 2**16)
                 + Fraction(m1, 2**24) * Fraction(k1, 2**16)) * 2**40
    require(numerator.denominator == 1 and 0 <= numerator < 2**57, "range/oracle failure")
    return numerator.numerator


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--attempt", type=Path,
                        default=Path(__file__).resolve().parent / "range_proved_wrap")
    parser.add_argument("--allow-unsupported-refinement", action="store_true",
                        help="Replay a historical attempt while retaining its unproved status")
    args = parser.parse_args()
    root, evidence = args.attempt, args.attempt / "evidence"
    manifest = load(root / "INPUT_MANIFEST.json")
    for name, pin in manifest["files"].items():
        data = (root / name).read_bytes()
        require(len(data) == pin["bytes"], f"length mismatch: {name}")
        require(hashlib.sha256(data).hexdigest() == pin["sha256"], f"digest mismatch: {name}")
    cases = load(root / "workload.json")["cases"]
    with (root / "oracle_cases.csv").open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    require(len(cases) == len(rows) == manifest["cases"] == 170, "case inventory changed")
    require(len({tuple(c["arguments"]) for c in cases}) == len(cases), "duplicate cases")
    expected = []
    for index, (case, row) in enumerate(zip(cases, rows, strict=True)):
        result = oracle(case["arguments"])
        require(case["function"] == manifest["function"], "wrong export")
        require(case["expected"] == {"status": "returned", "values": [result]}, "workload oracle mismatch")
        require(int(row["case"]) == index, "CSV order mismatch")
        require([int(row[k]) for k in ("m0", "m1", "k0", "k1")] == case["arguments"], "CSV input mismatch")
        require(int(row["expected_u64"]) == result, "CSV oracle mismatch")
        expected.append(result)
    candidate_request = load(evidence / "candidate_request.json")
    context_request = load(evidence / "context_request.json")
    require(candidate_request["change"]["source"]["sha256"] == manifest["files"]["risk_weighted_row.hia"]["sha256"],
            "source binding mismatch")
    require(context_request["workload"]["sha256"] == manifest["files"]["workload.json"]["sha256"],
            "workload binding mismatch")
    candidate = completed(evidence / "candidate_receipt.json")["candidate"]
    emitted = completed(evidence / "emit_receipt.json")
    require(emitted["candidate"] == candidate, "emission candidate mismatch")
    require(emitted["codegen_backend"] == "hia-direct", "unexpected backend")
    require(emitted["llvm_codegen_used"] is False and emitted["external_assembler_used"] is False,
            "unexpected code generation route")
    artifact = emitted["native_artifact"]
    core = completed(evidence / "core_verify_receipt.json")
    native = completed(evidence / "native_verify_receipt.json")
    require(core["candidate"] == native["candidate"] == candidate, "verification candidate mismatch")
    for check in native["checks"]:
        require(check["subject"]["candidate"] == candidate, "proof Core mismatch")
        require(check["subject"]["native_artifact"] == artifact, "proof ELF mismatch")
    statuses = {c["claim"]: c["status"] for c in core["checks"] + native["checks"]}
    require(statuses["core_admission"] == statuses["encoding_check"] == "proved", "admission/encoding unproved")
    if not args.allow_unsupported_refinement:
        require(statuses["lowering_refinement"] == "proved", "independent refinement unproved")
    evaluation = completed(evidence / "evaluate_response.json")
    for key in ("report_complete", "planned_workload_complete", "termination_confirmed"):
        require(evaluation[key] is True, f"evaluation lacks {key}")
    require(evaluation["baseline_artifact"] == evaluation["candidate_artifact"] == artifact,
            "evaluation artifact mismatch")
    require(evaluation["outcome"] == "unchanged", "unexpected qualification outcome")
    projection = load(evidence / "measurements_native_runs.json")
    require(projection["source_measurements"] == evaluation["measurements"], "measurement binding mismatch")
    observations = {}
    for side in ("baseline", "candidate"):
        run = projection["native_runs"][side]["normal"]
        require(run["started"] is True and run["termination_confirmed"] is True and run["returncode"] == 0,
                f"{side}: process lifecycle failed")
        report = run["report"]
        require(report["artifact_sha256"] == artifact["sha256"] and report["complete"] is True,
                f"{side}: wrong/incomplete native artifact observation")
        require(report["planned_cases"] == report["completed_cases"] == report["measured_calls"] == 170,
                f"{side}: skipped cases")
        obs = report["observations"]
        require(len(obs) == 170 and projection["native_runs"][side]["traps"] == [], f"{side}: incomplete/trapped")
        for index, (observed, value) in enumerate(zip(obs, expected, strict=True)):
            require(observed["status"] == "returned" and observed["mismatch"] is False,
                    f"{side}: failure at case {index}")
            require(all(type(v) is int for v in observed["values"]), "inexact integer transport")
            require(observed["values"] == [value], f"{side}: Fraction mismatch at case {index}")
        observations[side] = obs
    indices = {tuple(case["arguments"]): i for i, case in enumerate(cases)}
    def row(k0, k1):
        index = indices[(2**23, 2**23, k0, k1)]
        return Fraction(observations["candidate"][index]["values"][0], 2**40)
    vectors = [(row(2**15, 0), row(0, 2**13)), (row(2**13, 0), row(0, 2**15))]
    require(vectors == [(Fraction(1, 4), Fraction(1, 16)), (Fraction(1, 16), Fraction(1, 4))],
            "counterexample vectors differ")
    masses = [sum(v) for v in vectors]
    require(masses == [Fraction(5, 16)] * 2, "unnormalized mass lost")
    posteriors = [tuple(x / sum(v) for x in v) for v in vectors]
    require(posteriors == [(Fraction(4, 5), Fraction(1, 5)), (Fraction(1, 5), Fraction(4, 5))],
            "posterior orientation differs")
    packed = (evidence / "measurements.json.gz").read_bytes()
    raw = gzip.decompress(packed)
    pins = load(evidence / "measurements_hashes.json")
    require(hashlib.sha256(raw).hexdigest() == evaluation["measurements"]["sha256"] == pins["raw_sha256"],
            "full raw measurements digest differs")
    require(hashlib.sha256(packed).hexdigest() == pins["gzip_sha256"], "gzip digest differs")
    require(len(raw) == pins["raw_bytes"] and len(packed) == pins["gzip_bytes"], "archive size differs")
    require(json.loads(raw)["native_runs"] == projection["native_runs"], "projection differs from full archive")
    result = {
        "schema": "hepta.ndu.hia-risk-row-oracle-replay.v1", "status": "passed", "case_count": 170,
        "baseline_native_observations": 170, "candidate_native_observations": 170,
        "oracle": "Python Fraction with exact rational scales",
        "source_sha256": manifest["files"]["risk_weighted_row.hia"]["sha256"],
        "core_sha256": candidate["sha256"], "native_artifact_sha256": artifact["sha256"],
        "replay_script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "independent_lowering_refinement_required": not args.allow_unsupported_refinement,
        "proof_status": statuses, "vectors": [[str(x) for x in v] for v in vectors],
        "masses": [str(x) for x in masses],
        "posteriors_computed_only_in_oracle": [[str(x) for x in v] for v in posteriors],
        "maximum_valid_numerator": str(2 * (2**32 - 1) * 2**24), "sentinel": str(2**64 - 1),
        "new_native_execution_performed_by_this_replay": False,
        "speedup_or_net_optimization_benefit_claimed": False,
        "full_measurement_archive_verified": True,
    }
    (root / "ORACLE_REPLAY.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
