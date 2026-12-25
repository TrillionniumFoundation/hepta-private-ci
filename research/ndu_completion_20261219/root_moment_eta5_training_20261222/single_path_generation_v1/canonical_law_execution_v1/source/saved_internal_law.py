"""Bounded saved-word law audit; no model, sampling, exp/log, or file I/O.
Reuses the frozen reserve-one node quantizer. Output is a table/law statement only.
"""
import math
import struct
from fractions import Fraction
import exact_law as law
import positive_midpoint as physical

BITS, SCALE, INTEGER_CAP = 160, 1 << 160, 16384
NODE_SHAPES = {"p0": (1, 10), "pt": (10, 10), "pit": (10, 10),
               "a0": (10, 3), "at": (100, 3), "ai": (10, 3)}
LEAF_NAMES = ("leaf_mass", "leaf_quality", "leaf_pixel", "leaf_exp", "leaf_argument")
METRICS = ("saved_exp_moment", "negative_quality", "pixel", "legacy_linear_MAC")
COSTS = (6080,) * 10 + (9568,) * 100 + (14496,) * 100 + (11296,) * 10 + (14496,) * 100
GRID_DEN = 1 << 160
ROW_WORDS = 2175
MAX_ROWS = 3 * 1078


def need(value, code):
    if not value:
        raise ValueError(code)


def new_work(row_limit=MAX_ROWS):
    need(type(row_limit) is int and 1 <= row_limit <= MAX_ROWS, "finite_row_limit")
    return dict(schema="hepta.saved-internal-law.work.v1", row_limit=row_limit,
        rows_attempted=0, rows_completed=0, words=0, node_calls=0, node_weights=0,
        compiler_calls=0, compiler_ratio_conversions=0, compiler_integer_divisions=0,
        leaf_paths=0, integer_law_products=0, integer_law_additions=0,
        rational_ops=0, grid_projections=0, active=None, first_error=None)


def charge(work, name, amount, per_row):
    need(type(amount) is int and amount >= 0, "work_increment")
    need(work[name] + amount <= work["row_limit"] * per_row, "work_cap:" + name)
    work[name] += amount


def bounded(value):
    need(type(value) is Fraction and value.numerator.bit_length() <= INTEGER_CAP
         and value.denominator.bit_length() <= INTEGER_CAP, "rational_bit_cap")
    return value


def binary(value, work):
    charge(work, "rational_ops", 1, 30000)
    need(type(value) is float and math.isfinite(value), "finite_saved_binary64")
    return bounded(Fraction.from_float(value))


def add(a, b, work):
    charge(work, "rational_ops", 1, 30000)
    return bounded(a + b)


def multiply(a, b, work):
    charge(work, "rational_ops", 1, 30000)
    return bounded(a * b)


def project(value, work):
    charge(work, "grid_projections", 1, 1600)
    value = bounded(value)
    numerator = value.numerator * SCALE
    need(numerator.bit_length() <= INTEGER_CAP, "projection_integer_cap")
    return numerator // value.denominator, -((-numerator) // value.denominator)


def unpack(payload, name, size, work):
    raw = payload[name]
    need(type(raw) is bytes and len(raw) == 8 * size, "exact_f64le_payload:" + name)
    charge(work, "words", size, ROW_WORDS)
    values = struct.unpack("<" + str(size) + "d", raw)
    need(all(math.isfinite(v) for v in values), "finite_payload:" + name)
    return values


def node_registry(payload, work):
    registry = {}
    for name, (count, width) in NODE_SHAPES.items():
        flat = unpack(payload, name, count * width, work)
        rows = []
        for offset in range(0, len(flat), width):
            values = flat[offset:offset + width]
            charge(work, "node_calls", 1, 141)
            charge(work, "node_weights", width, 570)
            # Frozen reference_node validates [0,1], total, support, and Q cells.
            node = law.reference_node(values)
            charge(work, "compiler_calls", 1, 141)
            charge(work, "compiler_ratio_conversions", width, 570)
            charge(work, "compiler_integer_divisions", width, 570)
            compiled = physical.compile_positive_midpoint(values, law.Q)
            need(compiled["counts"] == node.counts and compiled["grid_size"] == law.Q,
                 "independent_reference_matches_physical_compiler")
            need(all(v.numerator.bit_length() <= 1088 and v.denominator.bit_length() <= 1088
                     for v in node.p), "normalized_node_bit_bound")
            rows.append(node)
        registry[name] = rows
    need(all(n.p[1] == n.counts[1] == 0 for n in registry["at"])
         and all(n.p[2] == n.counts[2] == 0 for n in registry["ai"]), "used_action_zero")
    return registry


def paths(registry):
    p0 = registry["p0"][0]
    for i in range(10):
        root = ((p0, i), (registry["a0"][i], 0))
        yield i, root
        for j in range(10):
            text = ((p0, i), (registry["a0"][i], 1), (registry["pt"][i], j))
            yield 10 + 10 * i + j, text + ((registry["at"][10 * i + j], 0),)
            yield 110 + 10 * i + j, text + ((registry["at"][10 * i + j], 2),)
        image = ((p0, i), (registry["a0"][i], 2))
        yield 210 + i, image + ((registry["ai"][i], 0),)
        for j in range(10):
            yield 220 + 10 * i + j, image + ((registry["ai"][i], 1), (registry["pit"][i], j))


def saved_row(payload, label, work):
    """Eleven snapshot slices plus same-capture metric/raw-MAC slices; no decoder claim."""
    need(type(work) is dict and work.get("first_error") is None and work.get("active") is None,
         "usable_work_state")
    need(work["rows_attempted"] < work["row_limit"], "row_limit")
    work["active"] = dict(index=work["rows_attempted"], phase="input")
    work["rows_attempted"] += 1
    try:
        need(type(payload) is dict and set(payload) == set(NODE_SHAPES) | set(LEAF_NAMES) | {"table_metrics", "table_raw_MAC"},
             "complete_snapshot_fields")
        need(type(label) is int and 0 <= label < 10, "saved_terminal_label")
        registry = node_registry(payload, work)
        leaves = {name: unpack(payload, name, 320, work) for name in LEAF_NAMES}
        table = tuple(binary(v, work) for v in unpack(payload, "table_metrics", 4, work))
        raw_mac = binary(unpack(payload, "table_raw_MAC", 1, work)[0], work)
        table_values = (table[0], table[1], table[2], raw_mac)
        need(table[0] > 0 and 0 <= raw_mac <= 18000, "same_capture_table_domain")
        tol = Fraction(1, 5_000_000_000_000)
        mass = [binary(v, work) for v in leaves["leaf_mass"]]
        quality = [binary(v, work) for v in leaves["leaf_quality"]]
        pixel = [binary(v, work) for v in leaves["leaf_pixel"]]
        exponentials = [binary(v, work) for v in leaves["leaf_exp"]]
        arguments = [binary(v, work) for v in leaves["leaf_argument"]]
        need(all(v >= 0 for v in mass) and abs(sum(mass) - 1) <= tol, "saved_mass_domain")
        need(all(-tol <= v <= 1 + tol for v in quality + pixel)
             and all(0 < v < 2 for v in exponentials), "saved_payoff_range")
        need(all(-6 <= v <= 1 for v in arguments), "saved_exp_argument_range")
        for k in range(320):
            terminal_token = k if k < 10 else (k - 210 if 210 <= k < 220 else k % 10)
            need(terminal_token == label or quality[k] == 0, "incorrect_token_has_zero_quality")
        argument_residual = Fraction(0)
        quality_pixel_residual = Fraction(0)
        for k in range(320):
            intended = multiply(Fraction(-5), add(quality[k], -Fraction(COSTS[k], 200000), work), work)
            argument_residual = max(argument_residual, abs(add(arguments[k], -intended, work)))
            token = k if k < 10 else (k - 210 if 210 <= k < 220 else k % 10)
            if token == label:
                quality_pixel_residual = max(quality_pixel_residual,
                    abs(add(quality[k], add(pixel[k], Fraction(-1), work), work)))
        values = (exponentials, [-v for v in quality], pixel, [Fraction(v) for v in COSTS])
        exact_q = [Fraction(0) for _ in METRICS]
        exact_legacy = [Fraction(0) for _ in METRICS]
        reference = [[0, 0] for _ in METRICS]
        tv_grid, numerator_total, visited = [0, 0], 0, set()
        expected_tickets = Fraction(0)
        work["active"]["phase"] = "320_paths"
        for k, steps in paths(registry):
            need(k not in visited and 2 <= len(steps) <= 4, "unique_complete_leaf")
            visited.add(k)
            charge(work, "leaf_paths", 1, 320)
            charge(work, "integer_law_products", len(steps), 1250)
            charge(work, "integer_law_additions", 1, 320)
            p, n = Fraction(1), law.Q ** (4 - len(steps))
            for node, choice in steps:
                p = multiply(p, node.p[choice], work)
                n *= node.counts[choice]
            need(0 <= n <= law.DENOMINATOR and (p > 0) == (n > 0), "positive_leaf_support")
            q = Fraction(n, law.DENOMINATOR)
            numerator_total += n
            expected_tickets = add(expected_tickets, multiply(q, Fraction(len(steps)), work), work)
            lo, hi = project(abs(q - p), work)
            tv_grid[0] += lo; tv_grid[1] += hi
            for j, metric in enumerate(values):
                exact_q[j] = add(exact_q[j], multiply(q, metric[k], work), work)
                exact_legacy[j] = add(exact_legacy[j], multiply(mass[k], metric[k], work), work)
                lo, hi = project(multiply(p, metric[k], work), work)
                reference[j][0] += lo; reference[j][1] += hi
        need(visited == set(range(320)) and numerator_total == law.DENOMINATOR,
             "complete_integer_path_law")
        # P* is normalized by the fixed disjoint tree, not a large cross-node Fraction sum.
        tv_upper = Fraction(tv_grid[1], 2 * SCALE)
        need(tv_upper <= Fraction(63, 2 * law.Q) + Fraction(160, SCALE),
             "finite_tree_TV_bound_with_projection")
        result = dict(schema="hepta.saved-internal-law.row.v1", label=label,
            qplus=tuple(exact_q), legacy_exact_products=tuple(exact_legacy),
            pstar_interval=tuple((Fraction(a, SCALE), Fraction(b, SCALE)) for a, b in reference),
            qplus_normalized_MAC=exact_q[3] / 18000,
            same_capture_table=table_values,
            saved_normalized_MAC=table[3],
            legacy_products_minus_table=tuple(bounded(a - b) for a, b in zip(exact_legacy, table_values)),
            qplus_minus_table=tuple(bounded(a - b) for a, b in zip(exact_q, table_values)),
            normalized_qplus_minus_saved=bounded(exact_q[3] / 18000 - table[3]),
            saved_mass_defect=sum(mass) - 1,
            max_argument_minus_exact_fee_argument=argument_residual,
            max_correct_quality_minus_one_plus_pixel=quality_pixel_residual,
            ranges=tuple((min(v), max(v)) for v in values),
            tv_interval=(Fraction(tv_grid[0], 2 * SCALE), tv_upper),
            universal_tv_bound=Fraction(63, 2 * law.Q),
            expected_internal_tickets=expected_tickets, internal_ticket_range=(2, 4),
            physical_status="unresolved: saved leaf values, exp accuracy, selected-path machine and full costs")
        work["rows_completed"] += 1
        work["active"] = None
        return result
    except BaseException as error:
        work["first_error"] = dict(type=type(error).__name__, message=str(error)[:1000],
                                  row=work["rows_attempted"] - 1, phase=work["active"]["phase"])
        raise
