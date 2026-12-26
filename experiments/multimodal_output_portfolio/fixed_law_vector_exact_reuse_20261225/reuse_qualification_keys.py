"""Exact rational tails, F64 sign words and source/history-specific key probes."""
from dataclasses import replace
from fractions import Fraction as F
from reuse_cache import numeric_key
from reuse_dependencies import reference

ref = reference()


def run(root, owners):
    owner = owners["duplicates"][1]
    action = owner.admitted.nodes["r"].actions[0]
    driver = ref.kernel.load_driver()
    coefficients = driver.coefficients_from_features(action.features)
    args = (owner.execution.key, ("r", ()), action, (F(1, 2), F(1, 2)),
            (.0, .2), coefficients, driver.REFERENCE_BOX)
    base = numeric_key(*args)

    def key(**changes):
        names = ("binding", "history", "action", "nominal", "values", "coefficients", "bounds")
        return numeric_key(*(changes.get(k, v) for k, v in zip(names, args)))

    tiny, tinier = F(1, 10**300), F(1, 10**301)
    tests = (
        ("identical", base == key()),
        ("positive_tails_float_collision", float(1-tiny) == float(1-tinier)
            and key(nominal=(tiny, 1-tiny)) != key(nominal=(tinier, 1-tinier))),
        ("signed_child_zero", base != key(values=(-.0, .2))),
        ("signed_feature_zero", base != key(action=replace(action, features=(-.0,) + (0.,) * 7))),
        ("history", base != key(history=("other", ()))),
        ("action_identity", base != key(action=replace(action, action_id="different"))),
        ("source_binding", base != key(binding=("different",))),
        ("current_fee", base != key(action=replace(action, current_ndu_fee=.01))),
        ("box_words", base != key(bounds=driver.ContinuationBox(-.34, 1.))),
        ("coefficient_words", base != key(coefficients=driver.Coefficients(.1, .04, .2))),
    )
    ref.recording.write(root / "KEY_PROBES.json", {"tests": tests,
        "direct_coefficient_map_calls": 1, "direct_implicit_kernel_calls": 0})
    if len(tests) != 10 or not all(ok for _, ok in tests):
        raise AssertionError("An exact key mechanism probe failed")
    zero = owners["nominal_zero"][1]
    entries = zero.cache_entries
    if (len(entries) != 2 or len(zero.records) != 9
            or len({r.moments[1] for r in zero.records}) != 3
            or not zero.admitted.histories["p"].zero_nominal_extension):
        raise AssertionError("Numerical null-branch reuse dropped a risk-possible witness coordinate")
    return {"key_probes": len(tests), "nominal_zero_root_witnesses": 9,
            "direct_coefficient_map_calls": 1, "direct_implicit_kernel_calls": 0}
