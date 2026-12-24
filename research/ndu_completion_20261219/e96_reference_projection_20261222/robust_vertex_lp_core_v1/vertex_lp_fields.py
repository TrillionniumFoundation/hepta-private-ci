"""Admit all fixed rows without computing derivatives or imposing mean equalities."""
from vertex_lp_work import need

D, N, HARD, TOTAL = 96, 512, 1536, 2048
METRICS = ("negative_quality_delta", "pixel_delta", "MAC_delta")
ORDER = ("theta.image_refiner__2__bias[64]", "theta.image_refiner__0__bias[32]")


def admit(records, identifiers, coordinate_order, work, progress):
    need(type(identifiers) is list and len(identifiers) == N
         and all(type(i) is int for i in identifiers)
         and len(set(identifiers)) == N, "same_complete_512_identifiers")
    need(type(coordinate_order) is list and tuple(coordinate_order) == ORDER,
         "unchanged_96_coordinate_order")
    iterator, objective, hard, roots = iter(records), None, [], []
    seed = None
    common = {"kind", "coefficients", "seed", "row_number", "epsilon", "eta", "reference_only"}
    for index in range(TOTAL+1):
        work.checkpoint()
        raw = next(iterator)
        need(type(raw) is dict and type(raw.get("row_number")) is int
             and raw["row_number"] == index, "complete_canonical_row_order")
        need(type(raw["seed"]) is int and raw["seed"] in (7103, 8207, 9301),
             "fixed_seed")
        if seed is None:
            seed = raw["seed"]
        need(raw["seed"] == seed and raw["epsilon"] == [1, 512]
             and all(type(v) is int for v in raw["epsilon"])
             and type(raw["eta"]) is int and raw["eta"] == 5
             and raw["reference_only"] is True, "fixed_reference_domain")
        need(type(raw["coefficients"]) is list and len(raw["coefficients"]) == D,
             "complete_96_columns")
        values = tuple(work.read(item) for item in raw["coefficients"])
        if index == 0:
            need(set(raw) == common and raw["kind"] == "uniform_root_objective",
                 "original_uniform_root_objective")
            objective = values
        else:
            local = (index-1) % N
            need(type(raw["input_index"]) is int and raw["input_index"] == local
                 and type(raw["identifier"]) is int
                 and raw["identifier"] == identifiers[local], "same_input_alignment")
            extra = {"input_index", "identifier", "relation"}
            if index <= HARD:
                need(set(raw) == common | extra | {"metric"}
                     and raw["kind"] == "hard_constraint"
                     and raw["metric"] == METRICS[(index-1)//N]
                     and raw["relation"] == "<=0", "all_three_hard_groups_unchanged")
                hard.append(values)
            else:
                need(set(raw) == common | extra
                     and raw["kind"] == "root_improvement_constraint"
                     and raw["relation"] == ">0", "all_512_strict_root_rows_retained")
                roots.append(values)
        progress["admitted_records"] = index+1
    sentinel = object()
    need(next(iterator, sentinel) is sentinel, "no_extra_vertex_record")
    return {"seed": seed, "identifiers": tuple(identifiers), "g": objective,
            "H": tuple(hard), "R": tuple(roots), "coordinate_order": ORDER}


def row(matrix, index):
    need(type(index) is int and 0 <= index < TOTAL, "global_constraint_index")
    return matrix["H"][index] if index < HARD else matrix["R"][index-HARD]
