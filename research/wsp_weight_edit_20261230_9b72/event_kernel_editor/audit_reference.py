"""Independent one-state closed-form moment checks; no neural or HIA execution."""
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path

from editor import coefficients, edit_one_event_row, ndu_interval


HERE = Path(__file__).resolve().parent


def main():
    old = [[(0, F(1, 2), F(1, 2), F(1)), (None, F(1, 2), F(0), F(0))]]
    replacement = [(0, F(3, 4), F(1, 2), F(1)), (None, F(1, 4), F(0), F(0))]
    before, after, _, denominators = edit_one_event_row(old, 0, replacement)
    # Independent geometric stopping derivation: G=2*(1-2^-N), P(N=n)=(1-p)*p^n.
    def geometric(p):
        a = (1 - p) / (1 - p / 2)
        b = (1 - p) / (1 - p / 4)
        return 2 * (1 - a), 4 * (1 - 2 * a + b)
    for p, observed in ((F(1, 2), before), (F(3, 4), after)):
        mean, second = geometric(p)
        assert observed["mean"] == [mean] and observed["second"] == [second]
    assert before["mean"] == [F(2, 3)] and before["second"] == [F(20, 21)]
    assert after["mean"] == [F(6, 5)] and after["second"] == [F(132, 65)]
    assert denominators == (F(5, 6), F(13, 14))
    exact = ndu_interval(before, [F(1)], beta=F(0), epsilon=F(4))
    assert exact["interval"] == (F(2, 3), F(2, 3)) and exact["variance"] == F(32, 63)
    rejected = []
    for name, edges in (
        ("noncontractive_unit_self_loop", [[(0, F(1), F(1), F(0))]]),
        ("negative_probability", [[(0, F(-1), F(0), F(0)), (None, F(2), F(0), F(0))]]),
        ("terminal_continuation", [[(None, F(1), F(1, 2), F(0))]]),
        ("unnormalized_law", [[(None, F(1, 2), F(0), F(0))]]),
    ):
        try:
            coefficients(edges)
        except ValueError:
            rejected.append(name)
        else:
            raise AssertionError("invalid law admitted: " + name)
    saved = json.loads((HERE / "RESULT.reference.json").read_bytes())
    assert saved["status"] == "PASSED" and saved["exact_synthetic_row_edits"] == 128
    identities = {name: hashlib.sha256((HERE / name).read_bytes()).hexdigest()
                  for name in ("editor.py", "verify_reference.py")}
    assert identities == saved["sources"]
    report = {"schema": "hepta.finite-event-moment-editor.independent-review.v1", "status": "PASSED",
              "source_hashes_match_saved_128_case_result": True, "sources": identities,
              "new_analytic_geometric_cases": 2, "independent_rank_one_denominators": ["5/6", "13/14"],
              "zero_beta_exact_NDU_checked": True, "invalid_laws_rejected": rejected,
              "original_128_case_matrix_rerun": False, "new_neural_checkpoint_calls": 0, "HIA_execution": False,
              "scope": "finite fixed-policy Markov reward law; no neural weight-to-edge mapping or model-quality claim"}
    with (HERE / "INDEPENDENT_REVIEW.json").open("x") as stream:
        json.dump(report, stream, sort_keys=True, indent=2)
        stream.write("\n")
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    main()
