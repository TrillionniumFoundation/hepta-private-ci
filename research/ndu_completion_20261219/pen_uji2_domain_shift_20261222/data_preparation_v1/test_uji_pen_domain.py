"""Twelve fixed data-only source qualifications; not yet executed.

Oracles use rational straight-line geometry. They do not contain UJI data,
model outputs, fitted weights, or a claim of domain accuracy.
"""
from uji_pen_domain import pen8, records, need


def run_cases(checkpoint):
    results = []

    def geometry(strokes):
        work = dict(edge_checks=0, zero_edges=0, sqrt_calls=0, arc_additions=0,
                    sampled_positions=0, quantized_coordinates=0)
        payload, info = pen8(strokes, checkpoint, work)
        need(len(payload) == 16 and work["sampled_positions"] == 8
             and work["quantized_coordinates"] == 16, "case_geometry_account")
        return list(payload), info, work

    def packed(xs, ys):
        return [v for pair in zip(xs, ys) for v in pair]

    def accept(name, action):
        action()
        results.append(dict(name=name, expected="return", observed="return"))

    def reject(name, expected, action):
        try:
            action()
        except ValueError as error:
            need(str(error) == expected, "case_exact_rejection")
            results.append(dict(name=name, expected=expected, observed=str(error)))
        else:
            raise ValueError("case_missing_rejection")

    h = packed([0, 14, 29, 43, 57, 71, 86, 100], [0]*8)
    accept("horizontal_rational_positions",
           lambda: need(geometry([[(0, 0), (7, 0)]])[0] == h, "horizontal"))
    accept("vertical_explicit_y_flip",
           lambda: need(geometry([[(0, 0), (0, 7)]])[0] ==
                        packed([0]*8, [100, 86, 71, 57, 43, 29, 14, 0]), "vertical"))
    def scale_and_endpoints():
        need(geometry([[(-13, 17), (1, 17)]])[0] == h
             and geometry([[(0, 0), (14, 0)]])[0] == h, "invariance")
        diagonal, _, _ = geometry([[(0, 0), (1, 3), (7, 7)]])
        need(diagonal[:2] == [0, 100] and diagonal[-2:] == [100, 0],
             "irrational_arc_exact_endpoints")
    accept("translation_scale_and_exact_endpoints", scale_and_endpoints)

    def duplicates():
        payload, _, work = geometry([[(0, 0), (0, 0), (7, 0), (7, 0)]])
        need(payload == h and work["edge_checks"] == 3 and work["zero_edges"] == 2
             and work["sqrt_calls"] == 1, "duplicate_edge_account")
    accept("repeated_points_have_no_arc", duplicates)
    accept("pen_up_gap_has_no_interpolation",
           lambda: need(geometry([[(0, 0), (7, 0)], [(700, 0), (707, 0)]])[0] ==
                        packed([0, 0, 1, 1, 99, 99, 100, 100], [0]*8), "pen_up"))
    accept("exact_arc_boundary_uses_preceding_segment",
           lambda: need(geometry([[(0, 0), (3, 0)], [(30, 0), (34, 0)]])[0] ==
                        packed([0, 3, 6, 9, 91, 94, 97, 100], [0]*8), "boundary"))
    accept("nearest_even_and_singleton_bbox",
           lambda: need(geometry([[(0, 0), (7, 0)], [(200, 0)]])[0] ==
                        packed([0, 0, 1, 2, 2, 2, 3, 4], [0]*8), "half_even"))
    reject("zero_extent", "positive_bbox_extent", lambda: geometry([[(1, 1), (1, 1)]]))
    reject("no_drawn_segment", "positive_drawn_arc", lambda: geometry([[(0, 0)], [(7, 0)]]))

    def parse(text):
        work = dict(samples=0, points=0)
        rows = list(records(text.encode("utf-8"), checkpoint, work))
        return rows, work

    def characters():
        rows, work = parse("WORD 0 tst_UJI_W01-01\nNUMSTROKES 1\nPOINTS 2 # 0 0 7 0\n"
                           "WORD O tst_UJI_W01-01\nNUMSTROKES 1\nPOINTS 2 # 0 0 7 0\n")
        need([r["character"] for r in rows] == ["0", "O"] and work["samples"] == 2
             and work["points"] == 4
             and len([r for r in rows if r["character"] in "0123456789"]) == 1,
             "literal_digit_not_letter")
    accept("literal_zero_is_not_capital_O", characters)
    reject("declared_point_count", "complete_declared_points",
           lambda: parse("WORD 0 tst_UJI_W01-01\nNUMSTROKES 1\nPOINTS 2 # 0 0\n"))
    reject("coordinate_overflow", "bounded_coordinate",
           lambda: parse("WORD 0 tst_UJI_W01-01\nNUMSTROKES 1\nPOINTS 1 # 2147483648 0\n"))
    need(len(results) == 12, "exact_twelve_cases")
    return dict(schema="hepta.uji2.pen-domain.cases.v1", passed=True, cases=results,
                real_UJI_records_read=0, model_calls=0, fit_calls=0, exp_calls=0)
