"""One saved-value construction of all per-input MAC rows and fixed robust vertices."""
import time
import traceback
from e96_arithmetic import Arithmetic, need, record
from e96_arrays import NAMES, npz, identical
from e96_cost import CostExpansion
from e96_projection import Aggregate, admit_old
from saved_mac_inputs import admit_origin, admit_arrays, recover_weight, json_input
from row_arithmetic import RowArithmetic
from per_input_mac import PerInputMAC
from vertex_rows import iter_vertex_rows, PRIMITIVE_REQUESTS_COMPLETE


def failure(error):
    return dict(type=type(error).__name__, message=str(error), traceback=traceback.format_exc())


def execute(plan, reader, output, checkpoint, final_checkpoint, state):
    start, cpu = time.perf_counter_ns(), time.process_time_ns()
    base, rows = Arithmetic(checkpoint), RowArithmetic(checkpoint)
    state.update(active=None, completed_seeds=[], cleanup_failures=[],
                 weight_word_roundings_attempted=0, weight_word_roundings_returned=0)
    state["base_arithmetic"] = base
    state["row_arithmetic"] = rows
    summaries, primary = [], None
    try:
        ids, actual = admit_origin(reader, plan)
        for seed in plan["seeds"]:
            key = str(seed)
            state["active"] = dict(seed=seed, cost_rows=0, vertices=0)
            weak = json_input(reader, key+"/weak")
            cost = json_input(reader, key+"/old_cost")
            proposal = json_input(reader, key+"/proposal")
            old = admit_old(seed, weak, cost, proposal, base)
            original_cost = json_input(reader, key+"/new_cost")
            original_projection = json_input(reader, key+"/new_projection")
            weight, binding = recover_weight(seed, original_cost, actual, plan, rows, state)
            newer, older = npz(reader, key+"/new_arrays"), npz(reader, key+"/old_arrays")
            replay = admit_arrays(seed, newer, older, ids)
            aggregate = Aggregate(base)
            per_input = PerInputMAC(CostExpansion(seed, cost, weight, base), rows, ids)
            streams = []
            error = None
            moments, derivatives, quality, pixel = [], [], [], []
            row_name, vertex_name = key+"/MAC_ROWS.jsonl.gz", key+"/VERTEX_ROWS.jsonl.gz"
            try:
                sources = reader.lines(key+"/source_rows", 512, 16 << 20)
                streams.append(sources)
                anchors = reader.lines(key+"/anchors", 5120, 8 << 20)
                streams.append(anchors)
                for i in range(512):
                    checkpoint()
                    row = sources.next()
                    group = [anchors.next() for unused in range(10)]
                    values = {n:float(newer["moments"][i,j]) for j,n in enumerate(NAMES)}
                    gradients = {n:newer["gradients"][i,j].tolist() for j,n in enumerate(NAMES)}
                    aggregate.add(i, values, gradients)
                    saved = per_input.add(row, newer["hidden"][i].tolist(), group)
                    saved["seed"] = seed
                    state["active"]["cost_rows"] = per_input.rows
                    output.append(row_name, saved)
                    moments.append(rows.floating(values["moment"]))
                    derivatives.append([rows.floating(v) for v in gradients["moment"]])
                    quality.append([rows.neg(rows.floating(v)) for v in gradients["quality"]])
                    pixel.append([rows.floating(v) for v in gradients["pixel_error"]])
                    state["active"]["reference_rows"] = i+1
                for stream in streams:
                    stream.finish()
                output.close_stream(row_name)
                new_cost, proof, cost_mean = per_input.finish(original_cost)
                projection = aggregate.finish(old, new_cost, proof)
                proof["actual_fixed_weight_binding"] = binding
                need(identical(proof, original_cost) and identical(projection, original_projection),
                     "same_complete_saved_cost_extension_and_projection")
                need(base.counts == actual["reference_summaries"][key]["arithmetic_after"]["counts"],
                     "same_original_reference_exact_arithmetic_counts")
                hard = dict(negative_quality_delta=quality, pixel_delta=pixel, MAC_delta=per_input.values)
                before = rows.counts["fraction_checks"]
                count = 0
                for item in iter_vertex_rows(ids, hard, moments, derivatives, rows):
                    checkpoint()
                    coefficients = item["coefficients"]
                    if count == 0:
                        need(item["kind"] == "uniform_root_objective", "first_uniform_root_objective")
                        expected = original_projection["old_rows"][0] + original_projection["new_rows"][0]
                        need(coefficients == [rows.parse(v) for v in expected],
                             "uniform_objective_exact_same_96_root_gradient")
                    saved = {k:v for k,v in item.items() if k != "coefficients"}
                    saved.update(seed=seed, row_number=count,
                        coefficients=[record(v) for v in coefficients],
                        epsilon=[1,512], eta=5, reference_only=True)
                    output.append(vertex_name, saved)
                    count += 1
                    state["active"]["vertices"] = count
                need(count == 2049 and rows.counts["fraction_checks"]-before
                     == PRIMITIVE_REQUESTS_COMPLETE+96, "complete_fixed_2049_vertex_work")
                output.close_stream(vertex_name)
                need(not output.errors, "closed_per_seed_saved_evidence")
                summary = dict(seed=seed, complete=True, old_words=replay, MAC_mean=cost_mean,
                    complete_rows=512, complete_vertex_records=count, constraints=2048,
                    uniform_root_objectives=1, coordinate_order=plan["coordinate_order"],
                    original_projection_exact=True, original_cost_extension_exact=True,
                    feasibility_solved=False, actual_qplus_gradient_claimed=False,
                    new_forward_calls=0, new_AD_calls=0, new_LP_solves=0)
                output.json(key+"/SUMMARY.json", summary)
                summaries.append(summary)
                state["completed_seeds"].append(seed)
                state["active"] = None
            except BaseException as caught:
                error = caught
                raise
            finally:
                for stream in streams:
                    try:
                        stream.close()
                    except BaseException as caught:
                        state["cleanup_failures"].append(failure(caught))
                        if error is not None: error.add_note(str(caught))
                        else: error = caught
                output.close_stream(row_name)
                output.close_stream(vertex_name)
                if error is not None and primary is None and state["cleanup_failures"]:
                    raise error
        need(base.counts == plan["complete_base_counts"]
             and rows.counts["fraction_checks"] == plan["complete_new_fraction_attempts"]
             and rows.counts["dyadic_operations"] == 3244032
             and state["weight_word_roundings_attempted"] == state["weight_word_roundings_returned"] == 6144
             and set(reader.before) == set(plan["pins"]), "complete_saved_vertex_plan")
    except BaseException as caught:
        primary = caught
        state["failure"] = failure(caught)
        raise
    finally:
        try:
            reader.recheck(final_checkpoint)
        except BaseException as caught:
            state["cleanup_failures"].append(failure(caught))
            if primary is not None: primary.add_note(str(caught))
            else: raise
        finally:
            state.update(wall_ns=time.perf_counter_ns()-start, cpu_ns=time.process_time_ns()-cpu)
    return dict(schema="hepta.e96.saved-MAC-vertices.result.v1", passed=True,
        trials=summaries, base_arithmetic=base.report(), new_arithmetic=rows.report(),
        inputs=reader.report(), new_forward_calls=0, new_AD_calls=0, new_LP_solves=0,
        feasibility_solved=False, positive_direction_claimed=False, actual_qplus_gradient_claimed=False,
        current_only_training_inputs=True, unexposed_holdout_evaluated=False)
