"""Enumerate sampling designs over already observed labels; never execute code."""
import hashlib
import itertools
import json
from fractions import Fraction
from pathlib import Path


ROOT = Path(__file__).parent
EXPECTED_PROTOCOL = "c654975724b9e13bb07236da2aa4ff1210879bc705fa7c72f6746dd9abf485c6"


def read(name):
    data = (ROOT / name).read_bytes()
    return json.loads(data), hashlib.sha256(data).hexdigest()


def main():
    protocol, protocol_sha = read("originals/PROTOCOL.json")
    assert protocol_sha == EXPECTED_PROTOCOL
    domain = [-333333334, 0, 1, 2]
    designs = {
        "one_uniform_check": [(i,) for i in range(4)],
        "four_iid_with_replacement": list(itertools.product(range(4), repeat=4)),
        "one_draw_repeated_four_times": [(i,) * 4 for i in range(4)],
        "four_uniform_without_replacement": list(itertools.permutations(range(4))),
    }
    expected = [Fraction(1, 4), Fraction(175, 256), Fraction(1, 4), Fraction(1)]
    results = []
    for case_number in (3, 4):
        case = protocol["cases"][case_number]
        original, source_sha = read(f"originals/{case_number:02d}-RESULT.json")
        assert original["case_id"] == case["id"]
        assert original["completed"] and original["actual_solve_invocations"] == 18
        assert original["verdict"]["status"] == "UNKNOWN"
        indices = [case["inputs"].index([value]) for value in domain]
        errors = [original["per_input_error"][i] for i in indices]
        assert errors == [True, False, False, False]
        for i, error in zip(indices, errors):
            assert error == (original["child"]["outputs"][i] != original["expected"][i])
        rows = []
        for (name, samples), target in zip(designs.items(), expected):
            failures = sum(any(errors[i] for i in sample) for sample in samples)
            risk = Fraction(failures, len(samples))
            assert risk == target
            rows.append(dict(design=name, sample_count=len(samples),
                             failure_combinations=failures,
                             risk_numerator=risk.numerator, risk_denominator=risk.denominator))
        results.append(dict(case_id=case["id"], original_result_sha256=source_sha,
                            original_indices=indices, error_vector=errors, designs=rows))
    record = dict(schema="hepta.finite-suite-identifiability.v1", protocol_sha256=protocol_sha,
                  domain=domain, case_results=results, new_candidate_executions=0,
                  new_model_forwards=0, new_training_fits=0,
                  independent_confirmation_samples=0,
                  status="EXACT_READ_ONLY_DERIVATION", native_authority=False,
                  conditional_claim="finite suite any-failure probabilities under stated sampling laws")
    target = ROOT / "RESULT.json"
    with target.open("x", encoding="utf-8") as stream:
        json.dump(record, stream, sort_keys=True, ensure_ascii=True, indent=2)
        stream.write("\n")
    print(json.dumps(dict(result_sha256=hashlib.sha256(target.read_bytes()).hexdigest(),
                         cases=len(results), indexed_label_combinations=576,
                         new_candidate_executions=0), sort_keys=True))


if __name__ == "__main__":
    main()
