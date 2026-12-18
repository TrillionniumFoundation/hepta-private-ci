"""Only fixed design constants; no data, model, graph, entropy or CI analysis.

This does not import or execute the proposed paired_statistics module. It
certifies constant inequalities that explain a proposed experiment's possible
information content before choosing n. Runtime scientific admission is absent.
"""

from fractions import Fraction
import json
import sys


def rational(value):
    return {"numerator": str(value.numerator), "denominator": str(value.denominator)}


def upper_zero_bracket(n):
    # k=0 inversion: (1-u)^n=1/3600. Six decimal places suffice for
    # communication. These are outward rational endpoints checked by integers.
    scale = 10**6
    left, right = 0, scale
    while right - left > 1:
        midpoint = (left + right) // 2
        if 3600 * (scale - midpoint)**n <= scale**n:
            right = midpoint
        else:
            left = midpoint
    if not (3600 * (scale-left)**n > scale**n
            and 3600 * (scale-right)**n <= scale**n):
        raise ValueError("constant inversion bracket")
    return [rational(Fraction(left, scale)), rational(Fraction(right, scale))]


def ceil_fraction(value):
    return -(-value.numerator // value.denominator)


def main():
    minimum = (3600 * 19**160 <= 20**160
               and 3600 * 19**159 > 20**159)
    if not minimum:
        raise ValueError("minimum sample size identity")
    rows = []
    for n in (64, 128, 159, 160, 256):
        h_squared = Fraction(320, n)
        eb_floor = Fraction(560, 3*(n-1))
        rows.append({"n_per_domain": n,
                     "zero_event_CP_upper_bracket": upper_zero_bracket(n),
                     "width8_Hoeffding_radius_squared": rational(h_squared),
                     "width8_EB_minimum_radius": rational(eb_floor),
                     "zero_events_can_meet_five_percent_tail_target":
                         3600 * 19**n <= 20**n})
    thresholds = []
    for width in (8, 16):
        for epsilon in (Fraction(1,20), Fraction(1,100)):
            h_n = ceil_fraction(Fraction(5*width*width, 1)/(epsilon*epsilon))
            eb_n = 1 + ceil_fraction(Fraction(70*width, 3)/epsilon)
            thresholds.append({"range_width": width,
                               "target_radius": rational(epsilon),
                               "Hoeffding_n_for_radius_at_most_target": h_n,
                               "EB_necessary_n_even_if_sample_variance_zero": eb_n,
                               "not_a_statistical_power_guarantee": True})
    result = {"schema":"hepta.fresh18.design-information.constant-proof.v1",
              "status":"FIXED_CONSTANT_ARITHMETIC_ONLY",
              "frozen_comparison_family_unchanged":True,
              "tail_alpha":"1/3600", "tail_target":"1/20",
              "minimum_zero_event_n_per_domain":160,
              "exact_integer_minimum_certificate":minimum,
              "rows":rows, "mean_radius_thresholds":thresholds,
              "sample_size_selected":None, "population_CI_enabled":False,
              "sampled_worlds":0,"entropy_draws":0,"model_forward_rows":0,
              "optimizer_steps":0,"scientific_statistics_module_imported":False,
              "global_sampling_law_support_completion_proved_here":False}
    json.dump(result,sys.stdout,indent=2,sort_keys=True)
    sys.stdout.write("\n")


if __name__ == "__main__":
    main()
