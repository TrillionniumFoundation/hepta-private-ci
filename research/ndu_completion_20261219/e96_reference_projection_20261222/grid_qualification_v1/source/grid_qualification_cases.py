"""Twenty synthetic cases, with no actual model, gradient, matrix or result input."""
from saved_error_budget import need, record

GRID = 1048576
KINDS = ("quality_improvement", "negative_pixel_change", "negative_MAC_change", "root")
CASES = (
    "positive_weak", "positive_strict", "negative_weak", "negative_strict",
    "zero_weak_equal", "zero_strict_equal", "conflicting_bounds", "outside_grid",
    "negative_threshold", "constant_objective", "input_4097_rejected", "planned_checkpoint",
    "numerator_4096_allowed", "denominator_4096_allowed", "returned_16384_allowed",
    "returned_16385_rejected", "missing_last_row", "wrong_signed_kind", "boolean_k",
    "late_extra_field")
EXPECTED = {
    "positive_weak": ([524288,1048576],1048576),
    "positive_strict": ([524289,1048576],1048576),
    "negative_weak": ([0,524288],524288),
    "negative_strict": ([0,524287],524287),
    "zero_weak_equal": ([0,1048576],1048576),
    "zero_strict_equal": ([1048577,-1],None),
    "conflicting_bounds": ([786432,262144],None),
    "outside_grid": ([1048577,1048576],None),
    "negative_threshold": ([0,1048576],1048576),
    "constant_objective": ([524288,1048576],524288),
    "numerator_4096_allowed": ([0,1048576],0),
    "denominator_4096_allowed": ([0,1048576],1048576)}
ERRORS = {
    "input_4097_rejected": ("ValueError","checked_integer_bit_cap:",0),
    "planned_checkpoint": ("PlannedStop","after_seven_complete_rows",7),
    "returned_16385_rejected": ("ValueError","fraction_bit_cap:",None),
    "missing_last_row": ("ValueError","all_conditional_rows",0),
    "wrong_signed_kind": ("ValueError","complete_original_row_order",0),
    "boolean_k": ("ValueError","original_eight_k",0),
    "late_extra_field": ("ValueError","row_fields",7)}
DIRECT = ("returned_16384_allowed", "returned_16385_rejected")


class PlannedStop(Exception):
    pass


def fixture(name, work):
    need(name in CASES and name not in DIRECT, "fixed_intersect_case")
    zero, one, half = work.ratio(0), work.ratio(1), work.ratio(1,2)
    rows = [{"index":i, "kind":KINDS[i//512] if i<2048 else "uniform_armijo_affine",
        "start_lower":one if 1536<=i<2048 else zero,
        "end_lower":one if 1536<=i<2048 else zero, "required":zero}
        for i in range(2049)]
    changes = []
    def setrow(index, start, end, required):
        rows[index].update(start_lower=start,end_lower=end,required=required)
        changes.append({"index":index,"start":record(start),"end":record(end),
                        "required":record(required)})
    objective, k = (zero,one), 0
    if name in ("positive_weak","positive_strict","constant_objective"):
        setrow(1536 if name=="positive_strict" else 0,zero,one,half)
    elif name in ("negative_weak","negative_strict"):
        setrow(1536 if name=="negative_strict" else 0,one,zero,half)
    elif name=="zero_weak_equal":setrow(0,zero,zero,zero)
    elif name=="zero_strict_equal":setrow(1536,one,one,one)
    elif name=="conflicting_bounds":
        q=work.ratio(3,4);setrow(0,zero,one,q);setrow(1,one,zero,q)
    elif name=="outside_grid":setrow(0,zero,one,work.ratio(2))
    elif name=="negative_threshold":setrow(1536,zero,one,work.ratio(-1,2))
    elif name=="input_4097_rejected":
        setrow(0,work.ratio(work.iop("shl",1,4096)),zero,zero)
    elif name=="numerator_4096_allowed":
        n=work.iop("sub",work.iop("shl",1,4096),1)
        value=work.ratio(n);setrow(0,value,value,value)
    elif name=="denominator_4096_allowed":
        d=work.iop("sub",work.iop("shl",1,4096),1)
        setrow(0,work.ratio(1,d),work.ratio(2,d),work.ratio(1,d))
    elif name=="missing_last_row":rows.pop()
    elif name=="wrong_signed_kind":rows[0]["kind"]="negative_quality_delta"
    elif name=="boolean_k":k=False
    elif name=="late_extra_field":rows[7]["extra"]=None
    if name=="constant_objective":objective=(one,one)
    if name=="numerator_4096_allowed":objective=(one,zero)
    return rows,objective,k,{"changes":changes,"rows":len(rows),"k":k,
        "objective_start":record(objective[0]),"objective_end":record(objective[1]),
        "synthetic_margin_profile_not_a_real_2048_by_96_matrix":True}
