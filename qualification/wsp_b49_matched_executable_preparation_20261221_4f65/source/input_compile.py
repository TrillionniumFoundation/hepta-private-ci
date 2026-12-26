"""Compile saved shared inputs only; no solver, head, gradient or new intervals."""
from fractions import Fraction as F
import json
import math
from pathlib import Path
import struct
import time
import exact_numeric as exact
import f32_box_projection as grid
import matched_core as core
import matched_io as io
import storage_margin


def compile_inputs(root):
    root = Path(root).resolve()
    manifest = json.loads((root / "RETAINED_INPUT_MANIFEST.json").read_bytes())
    raw = {role: io.checked(item) for role, item in manifest.items()}
    old = json.loads(raw["OLD_PROTECTED_PROTOCOL"])
    data = {role: raw[role] for role in old["files"]}
    for role, frozen in old["files"].items():
        io.need(io.pin(data[role]) == {k: frozen[k] for k in ("bytes", "sha256")}, "original twelve-role pin")
    started_cpu, started_wall = time.process_time(), time.monotonic()

    def preparation_budget():
        io.need(time.process_time()-started_cpu < 120 and time.monotonic()-started_wall < 180, "preparation budget")

    namespace = dict(vars(exact))
    namespace.update(__name__="retained_pure_input_validator", N=2288, P=2271,
                     SAME50=tuple(old["same50_positions"]), budget=preparation_budget)
    helper = root / "source/retained_input_validation.py"
    exec(compile(helper.read_bytes(), str(helper), "exec"), namespace)
    head, reference, rows, selection = namespace["validate"](data, old)
    positions = selection["selected_positions"]
    io.need(len(rows) == 2271 and [x["state_position"] for x in rows] == positions, "unaltered training support")
    lines = raw["INNER_ROWS"].splitlines()
    inner = [json.loads(line) for line in lines]
    io.need(len(inner) == 2271 and [x["s"] for x in inner] == positions, "retained interval row join")
    summary = json.loads(raw["INNER_SUMMARY"])
    io.need(exact.rat(summary["ETA"]) == F(1,2) and exact.rat(summary["MU"]) == F(1,65536)
            and summary["N"] == 24 and summary["dyadic_scale_exponent"] == 80
            and summary["inner_failure_count"] == 0, "unchanged interval construction")
    frozen_result = json.loads(raw["OLD_RESULT"])
    io.need(frozen_result["scientific_completed"] is True, "completed original interval construction")
    members = {x["path"]: x for x in json.loads(raw["OLD_COMPLETE_MANIFEST"])["files"]}
    suffix = "actual_execution/wsp601614-belief49-protected2271-20261220-v1/scientific/"
    for role, name in (("INNER_ROWS","INNER_ROWS.jsonl"),("INNER_SUMMARY","INNER_PROTOCOL_SUMMARY.json"),
                       ("OLD_GEOMETRY","GEOMETRY_PREFLIGHT.json"),("OLD_RESULT","RESULT.json")):
        io.need(io.pin(raw[role]) == {k:members[suffix+name][k] for k in ("bytes","sha256")}, "completed member pin")
    lower, upper, joins = [], [], []
    for index, (row, record) in enumerate(zip(rows, inner, strict=True)):
        preparation_budget()
        io.need(set(record) == {"s","L80","U80","RN32_reserve","z0"}, "retained interval schema")
        reserve = F(int(record["RN32_reserve"][0]), int(record["RN32_reserve"][1]))
        io.need(reserve >= 0, "nonnegative retained storage reserve")
        lo = F(int(record["L80"]), 1 << 80) + reserve
        hi = F(int(record["U80"]), 1 << 80) - reserve
        io.need(lo <= hi, "retained nonempty inner target")
        l64, u64 = core.directed_float(lo, upward=True), core.directed_float(hi, upward=False)
        io.need(F.from_float(l64) <= F.from_float(u64), "nonempty shared F64 target")
        lower.append(l64); upper.append(u64)
        joins.append({"training_row":index,"state_position":record["s"],"H48_sha256":io.pin(row["hraw"])["sha256"],
                      "old_interval_line_sha256":io.pin(lines[index])["sha256"],
                      "lower_hex":struct.pack("<d",l64).hex(),"upper_hex":struct.pack("<d",u64).hex()})
    cq = sum(((a-b)**2 for first,second in zip(head[:3],reference[:3],strict=True)
              for a,b in zip(first,second,strict=True)), F(0))
    available = F(16)-cq
    geometry = json.loads(raw["OLD_GEOMETRY"])
    io.need(cq == exact.rat(geometry["fixed_Q147_to_R_squared"])
            and available == exact.rat(geometry["available_B49_radius_squared"]) and available >= 0,
            "independent full196 R-reference geometry")
    parent = head[3]
    old_radius = math.sqrt(float(available))
    while F.from_float(old_radius)**2 > available:
        old_radius = math.nextafter(old_radius,-math.inf)
    radius,storage_allowance=storage_margin.common_radius(parent,F(1,2),available)
    io.need(storage_allowance["epsilon49_exact"]==[str(exact.rat(x)) for x in summary["epsilon49"]],
            "same original coordinate RN32 error envelope")
    storage_allowance.update(previous_no_storage_margin_radius_f64le_hex=struct.pack("<d",old_radius).hex(),
                            previous_no_storage_margin_radius=old_radius,
                            fixed_radius_decrease_exact=str(F.from_float(old_radius)-F.from_float(radius)))
    box_low = [grid.ceil_word(x-F(1,2)) for x in parent]
    box_high = [grid.floor_word(x+F(1,2)) for x in parent]
    io.need(all(grid.exact_value(lo) <= x <= grid.exact_value(hi)
                for x,lo,hi in zip(parent,box_low,box_high,strict=True)), "box contains original F32 parent")
    io.need(sum(((x-y)**2 for x,y in zip(parent,reference[3],strict=True)),F(0)) <= F.from_float(radius)**2,
            "same BP4 initial point in common continuous domain")
    arrays = {
        "H.f64le":b"".join(row["hraw"]+struct.pack("<d",1.) for row in rows),
        "LOWER.f64le":struct.pack("<2271d",*lower), "UPPER.f64le":struct.pack("<2271d",*upper),
        "START.f64le":struct.pack("<49d",*map(float,parent)),
        "CENTER_R.f64le":struct.pack("<49d",*map(float,reference[3])),
        "BOX_LOWER.f64le":struct.pack("<49d",*(float(grid.exact_value(x)) for x in box_low)),
        "BOX_UPPER.f64le":struct.pack("<49d",*(float(grid.exact_value(x)) for x in box_high)),
        "BOX_LOWER.f32le":struct.pack("<49I",*box_low), "BOX_UPPER.f32le":struct.pack("<49I",*box_high),
    }
    out = root/"common_inputs_v2"; out.mkdir(); io.sync_dir(out.parent)
    pins = {}
    for name,value in arrays.items():
        result = io.write(out/name,value)
        pins[name] = {"path":str(out/name),"bytes":result["bytes"],"sha256":result["sha256"]}
    io.save(out/"ROW_JOIN.private.json",joins)
    io.save(out/"STORAGE_ALLOWANCE.json",storage_allowance)
    metadata = {"schema":"b49.matched.interval.common-input.v1","training_shape":[2271,49],
        "radius":radius,"radius_f64le_hex":struct.pack("<d",radius).hex(),
        "radius_squared_exact":str(F.from_float(radius)**2),"fixed_Q147_to_R_squared":str(cq),
        "original_available_B49_R_radius_squared":str(available),"original_full196_R4_squared_limit":"16","eta":"1/2",
        "common_domain_is_inward_continuous_subset":True,"same_original_interval_rows":True,
        "storage_allowance":storage_allowance,
        "old_MU":"1/65536","old_RN32_reserve_retained":True,"training_support_positions":positions,
        "baseline_correct_count":2267,"same50_overlap":46,"unconstrained_exposed_count":17,
        "old_selected_competitor_comparisons":7515,
        "per_arm_all2288_target_comparisons":sum(sum(data["MASKS"][6*i:6*(i+1)])-1 for i in range(2288)),
        "same50_positions":selection["same50_positions"],"arrays":pins,
        "objective":"sum relu(lower-H*b)^2 + relu(H*b-upper)^2 divided by 2*2271",
        "new_intervals_or_labels_generated":False,"preparation_only":True,
        "model_head_calls":0,"solver_calls":0,"backward_calls":0,
        "CPU_seconds":time.process_time()-started_cpu,"wall_seconds":time.monotonic()-started_wall}
    io.save(out/"COMMON_INPUTS.json",metadata)
    return metadata


if __name__ == "__main__":
    import sys
    result = compile_inputs(Path(sys.argv[1]))
    print(json.dumps({"status":"COMMON_INPUT_PREPARATION_COMPLETE","training_shape":result["training_shape"],
                      "model_solver_backward_calls":0,"CPU_seconds":result["CPU_seconds"]},sort_keys=True))
