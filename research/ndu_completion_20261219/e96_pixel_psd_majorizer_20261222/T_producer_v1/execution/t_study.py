"""One bounded baseline-only T extraction using the original closed physical lineage."""
import json
import math
from pixel_exact import need, DEN
from pixel_row import SHAPES, integers, float_pairs, law
from pixel_npz import data, INVENTORY
from pixel_study import Inputs as OriginalInputs, admit, identical, pin, SELECTIONS, ORDER
from t_checkpoint import weight
from t_diagonal import weight_geometry, target_weights, coefficients, VertexFold, grid_record

COUNTS = {name + "_counts": ("<i8", shape) for name, shape in SHAPES.items()}
COUNTS["qplus_numerators_u64"] = ("<u8", (320, 4))
LAYOUTS = {"ids.npy": ("<i8", (32,)), "input_index.npy": ("<i8", (32,))}
LAYOUTS.update({"baseline_" + name + ".npy": (dtype, (32,) + shape)
               for name, (dtype, shape) in COUNTS.items()})


class Inputs(OriginalInputs):
    def __init__(self, plan, reads, checkpoint):
        need(plan["schema"] == "hepta.e96.pixel-T.input-plan.v1"
             and plan["selections"] == [dict(seed=s, k=k) for s, k in SELECTIONS]
             and plan["coordinate_order"] == ORDER and plan["rows_per_seed"] == 512
             and plan["eta"] == 5 and plan["epsilon"] == [1, 512] and plan["radius"] == [1, 16],
             "fixed_T_domain_original_order")
        self.pins, self.reads, self.checkpoint = plan["inputs"], reads, checkpoint
        need(len(self.pins) == 64 and sum(v["bytes"] for v in self.pins.values()) == 105735223
             and plan["complete_input_bytes"] == 105735223, "fixed_64_original_T_inputs")
        self.before, self.after = {}, {}


def baseline_row(arrays, offset):
    need(type(offset) is int and 0 <= offset < 32, "baseline_count_row_index")
    row = {}
    for name, (dtype, shape) in COUNTS.items():
        extent = 8 * math.prod(shape)
        value = arrays["baseline_" + name + ".npy"][offset*extent:(offset+1)*extent]
        need(len(value) == extent, "complete_baseline_count_row")
        row[name] = value
    return row


def save_line(output, name, line):
    need(len((json.dumps(line, sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n").encode())
         <= 65536, "T_line_64KiB")
    output.append(name, line)


def execute(inputs, work, output, checkpoint, public, proof_sources, state):
    inner, er, ids, lineage = admit(inputs, public, proof_sources)
    state["lineage"] = lineage
    original, target_evidence = data(inputs.get("training_data"), inputs.reads, checkpoint)
    need(integers(original["id.npy"]) == ids, "T_original_target_ID_order")
    state["target_members"], state["target_rows_precomputed"] = target_evidence, 0
    targets = []
    for index in range(512):
        checkpoint()
        state["active"] = dict(stage="target", input_index=index)
        pairs = float_pairs(original["target.npy"][index*256:(index+1)*256], work, width=32, unit=True)
        targets.append(target_weights(pairs, work))
        state["target_rows_precomputed"] += 1
    del original
    state["seeds"] = {str(s): dict(historical_k=k, started=False, rows=0, vertices=0, complete=False)
                      for s, k in SELECTIONS}
    artifacts = []
    for seed, k in SELECTIONS:
        item, prefix = state["seeds"][str(seed)], str(seed) + "/"
        item["started"] = True
        trial = inputs.get(prefix+"trial", True)
        saved = next(t for t in inner["trials"] if (t["seed"], t["k"]) == (seed, k))
        need(identical(trial, saved), "same_complete_selected_trial_before_baseline_use")
        binding, reference = inner["model_bindings"][str(seed)], er["reference_summaries"][str(seed)]
        expected = pin(inputs.pins[prefix+"checkpoint"])
        need(expected == binding["checkpoint_pin"] == reference["fixed_weight_binding"]["STEP600"],
             "same_pinned_STEP600_not_only_matching_gradient")
        payload, evidence = weight(inputs.get(prefix+"checkpoint"), inputs.reads, checkpoint)
        sha = evidence["payload"]["sha256"]
        need(binding["identity"]["parameter::theta.image_refiner__2__weight"]
             == dict(dtype="torch.float64", shape=[64, 32], sha256=sha)
             and reference["fixed_weight_binding"]["parameter"] == "theta.image_refiner__2__weight"
             and reference["fixed_weight_binding"]["identity"]
             == dict(dtype="<f8", shape=[64, 32], sha256=sha), "same_actual_fixed_W_in_both_original_sources")
        geometry = weight_geometry(payload, work)
        item["checkpoint_W"] = evidence
        item["W_common_exponent"] = geometry["exponent"]
        del payload
        fold = VertexFold(work)
        rows_name, vertices_name = "S"+str(seed)+"_T_ROWS.jsonl.gz", "S"+str(seed)+"_T_VERTICES.jsonl.gz"
        for start in range(0, 512, 32):
            checkpoint()
            raw = inputs.get(prefix+"arrays/"+str(start))
            arrays, evidence = inputs.reads.selected(raw, INVENTORY, LAYOUTS, checkpoint)
            del raw
            need(integers(arrays["input_index.npy"]) == list(range(start, start+32))
                 and integers(arrays["ids.npy"]) == ids[start:start+32], "same_32_row_baseline_volume_IDs")
            item.setdefault("volumes", []).append(dict(start=start, members=evidence))
            for offset in range(32):
                checkpoint()
                index = start + offset
                state["active"] = dict(stage="pointwise_T", seed=seed, input_index=index)
                unused, image_weights = law(baseline_row(arrays, offset), work)
                mass = work.total(image_weights)
                values = coefficients(geometry, targets[index], mass, work)
                fold.add(values)
                line = dict(schema="hepta.e96.pixel-T.row.v1", seed=seed, input_index=index, id=ids[index],
                    image_mass_numerator_hex=hex(mass), image_mass_denominator_bits=208,
                    target_weight_sum_hex=hex(targets[index]["total"]),
                    target_grid_exponent=targets[index]["exponent"],
                    full_320_qplus_reconstruction=True, fixed_image_weights=110,
                    delta=None, machine_difference_bound=None, **grid_record(values))
                save_line(output, rows_name, line)
                item["rows"] += 1
            del arrays
        output.close_stream(rows_name)
        need(not output.errors, "pointwise_T_output_closed")
        for index, values in fold.vertices():
            state["active"] = dict(stage="vertex_T", seed=seed, input_index=index)
            line = dict(schema="hepta.e96.pixel-T.vertex.v1", seed=seed, input_index=index, id=ids[index],
                epsilon=[1, 512], same_weight_vertex=True, delta=None, machine_difference_bound=None,
                **grid_record(values))
            save_line(output, vertices_name, line)
            item["vertices"] += 1
        output.close_stream(vertices_name)
        need(not output.errors, "vertex_T_output_closed")
        summary_name = "S"+str(seed)+"_T_SUMMARY.json"
        summary = dict(schema="hepta.e96.pixel-T.summary.v1", seed=seed, complete=True,
            rows=512, vertices=512, coordinate_order=ORDER, grid_bits=160, epsilon=[1, 512],
            radius=[1, 16], eta=5, mean_upper=grid_record(fold.mean()),
            original_checkpoint=expected, W=item["checkpoint_W"],
            original_baseline_trial=inputs.before[prefix+"trial"], original_H=public,
            pointwise_roundup_error_strictly_below_grid_units=1,
            vertex_roundup_error_strictly_below_grid_units=2,
            delta=None, machine_difference_bound=None, actual_endpoint_feasibility=None,
            new_direction=None, source_only_semantics="T values are for the specified real extension; no actual nine-gate claim.")
        output.json(summary_name, summary)
        item.update(complete=True, rows_file=rows_name, vertices_file=vertices_name, summary_file=summary_name)
        artifacts.extend([rows_name, vertices_name, summary_name])
        state["active"] = None
        del fold, geometry
    return dict(passed=True, complete=True, seeds=[s for s, k in SELECTIONS], rows=1536,
        vertices=1536, pointwise_coefficients=147456, vertex_coefficients=147456, artifacts=artifacts,
        delta=None, machine_difference_bound=None, actual_endpoint_feasibility=None,
        new_model_calls=0, new_AD_calls=0, new_LP_calls=0, new_exp_log_calls=0)
