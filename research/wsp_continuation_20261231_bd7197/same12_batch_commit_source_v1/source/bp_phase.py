"""128 scalar binary64 reverse-mode steps plus 128 exact same-domain projections.
This is a specified constrained PGD baseline, not an upper bound on general BP.
The graph computes local Jacobian edges; the exact gradient below is diagnostic only.
"""
from .rational import Q, N, LimitStop, need
from . import dense_qp as S
from . import independent_dense_check as K
from . import warm_working as W
from . import schur_projection as C
from .supervised_problem import objective_value
from .reverse_graph import Graph, supervised_graph
import math
import struct
from .phase_metrics import phase

STEPS = 128
DIAGNOSTICS = (1, 8, 32, 128)

def ieee64(value):
    need(type(value) is float and math.isfinite(value), "FINITE_ACTUAL_F64")
    word = struct.unpack("<Q", struct.pack("<d", value))[0]
    mantissa = word & ((1 << 52) - 1)
    exponent = (word >> 52) & 2047
    if exponent:
        mantissa |= 1 << 52
    power = exponent - 1075 if exponent else -1074
    integer = -mantissa if word >> 63 else mantissa
    exact = Q(integer << power) if power >= 0 else Q(integer, 1 << -power)
    return format(word, "016x"), exact

def view(exact, a, category):
    a.check(exact)
    a.mark(category + "_attempted")
    try:
        value = float(exact)
    except OverflowError as error:
        raise LimitStop("NONFINITE_F64_VIEW") from error
    if not math.isfinite(value):
        raise LimitStop("NONFINITE_F64_VIEW")
    word, decoded = ieee64(value)
    a.mark(category + "_completed")
    return value, word, decoded

def diagnostic_gradient_error(problem, point, gradient, a):
    """Evaluate e=g_actual-(Q*a+f), never feed this reference into the update."""
    errors = []
    for j in range(N):
        exact = problem["f"][j]
        for k in range(N):
            exact = a.add(exact, a.mul(problem["Q"][j][k], point[k]))
            a.mark("BP_error_reference_Q_products_completed", cap=18432)
        errors.append(a.sub(gradient[j], exact))
        a.mark("BP_error_components_completed", cap=1536)
    return tuple(errors)

def run(problem, a, emit, save, *, warm_working=False, schur_projection=False, metrics=None):
    need(type(warm_working) is bool and type(schur_projection) is bool,
         "EXPLICIT_PROJECTION_MODE_BOOLS")
    need(not schur_projection or warm_working, "SCHUR_FIXED_WITH_STRICT_WARM")
    if warm_working:
        W.begin(a, emit)
    warm_seed = None
    with phase(metrics, "bp_constant_views"):
        all_exact = tuple(v for row in problem["X"] for v in row) + problem["b"] + problem["d"] + problem["y"] + problem["a0"] + (problem["lambda"],)
        need(len(all_exact) == 5401, "ALL_FIXED_BP_F64_VIEWS")
        values, bits = [], []
        max_error = Q()
        for exact in all_exact:
            value, word, decoded = view(exact, a, "BP_constant_F64_views")
            values.append(value); bits.append(word)
            error = abs(a.sub(decoded, exact))
            max_error = max(max_error, error)
        X = tuple(tuple(values[12*i:12*(i+1)]) for i in range(384))
        b, d, y, center = tuple(values[4608:4992]), tuple(values[4992:5004]), tuple(values[5004:5388]), tuple(values[5388:5400])
        lam = values[5400]
        need(lam == 1.0/256.0, "FIXED_LAMBDA_F64")
        lambda_half = lam/2.0
        a.mark("BP_constant_half_lambda_F64_operations_completed")
        save("BP_F64_CONSTANTS.private.json", {"schema": "hepta.same12.bp-constants.v5",
             "order": ["X_row_major_4608", "b_384", "d_12", "y_384", "a0_12", "lambda_1"],
             "uint64_words_hex": bits, "exact_source": "SHARED_OBJECTIVE.private.json",
             "maximum_absolute_constant_view_error": max_error,
             "all_conversion_errors_reconstructible_from_saved_words_and_exact_source": True,
             "backend": "FROZEN_SCALAR_BINARY64_REVERSE_GRAPH",
             "same_Torch_rounding_or_reduction_order_claimed": False,
             "task_RNG_calls_requested": 0})
    identity = tuple(tuple(Q(int(i == j)) for j in range(N)) for i in range(N))
    projection_cache = C.IdentityFactorCache(problem["rows"], a, emit) if schur_projection else None
    point, diagnostics = problem["a0"], {}
    for step in range(1, STEPS + 1):
        a.due()
        projected_from = point
        with phase(metrics, "bp_parameter_views", step):
            parameter_values, parameter_bits, parameter_errors = [], [], []
            for exact in point:
                value, word, decoded = view(exact, a, "BP_parameter_F64_views")
                parameter_values.append(value); parameter_bits.append(word)
                parameter_errors.append(a.sub(decoded, exact))
        emit("BP_STEP_INTENT", {"step": step, "authoritative_point": point,
             "F64_parameter_uint64_words_hex": parameter_bits,
             "F64_parameter_view_errors": parameter_errors,
             "F64_view_feasibility_claimed": False})
        graph = Graph(a, "BP_GRAPH")
        try:
            with phase(metrics, "bp_graph_forward", step):
                parameters = tuple(graph.leaf(value) for value in parameter_values)
                a.mark("BP_objective_forwards_attempted", cap=STEPS)
                loss = supervised_graph(graph, parameters, X, b, y, d, center, lambda_half)
                a.mark("BP_objective_forwards_returned")
                loss_word, loss_exact = ieee64(loss.value)
            with phase(metrics, "bp_graph_backward", step):
                a.mark("BP_backwards_attempted", cap=STEPS)
                graph.backward(loss)
                a.mark("BP_backwards_returned")
                actual = tuple(graph.gradient(parameter) for parameter in parameters)
                stats = graph.stats()
                need(stats == {"nodes":10815, "leaves":12, "forward_operators":10803,
                               "Jacobian_edges":15818, "backward_completed":True,
                               "uses_closed_form_supervised_gradient":False},
                     "FIXED_FULL_BATCH_GRAPH_SHAPE")
        finally:
            graph.close()
        with phase(metrics, "bp_gradient_decode", step):
            gradients, gradient_bits = [], []
            for value in actual:
                a.mark("BP_gradient_F64_decodes_attempted", cap=1536)
                word, exact = ieee64(value)
                a.check(exact)
                gradients.append(exact); gradient_bits.append(word)
                a.mark("BP_gradient_F64_decodes_completed")
            gradients = tuple(gradients)
        with phase(metrics, "bp_error_reference", step):
            errors = diagnostic_gradient_error(problem, point, gradients, a)
        with phase(metrics, "bp_projection_target", step):
            target = a.state(tuple(a.sub(x, a.mul(problem["eta"], g))
                                   for x, g in zip(point, gradients)))
        emit("BP_GRADIENT_RETURN", {"step": step, "loss_uint64_word_hex": loss_word,
             "loss_F64_exact_value": loss_exact, "gradient_uint64_words_hex": gradient_bits,
             "gradient_F64_exact_values": gradients,
             "exact_error_at_authoritative_point": errors,
             "error_includes_constants_parameter_view_and_graph_arithmetic": True,
             "error_reference_not_used_in_update": True,
             "graph_counts": stats, "projection_target": target})
        with phase(metrics, "bp_projection_solve", step):
            result = S.solve(identity, tuple(-v for v in target), problem["rows"], point,
                             a, emit, "BP_PROJECTION_"+str(step),
                             warm_seed=warm_seed if warm_working else None,
                             projection_cache=projection_cache)
        with phase(metrics, "bp_kkt", step):
            checked = K.verify(identity, tuple(-v for v in target), problem["rows"], result["point"],
                               result["dual"], a, emit, "BP_PROJECTION_"+str(step),
                               full_slacks=(step == STEPS))
        with phase(metrics, "bp_projection_save", step):
            save("BP_PROJECTION_%03d.private.json" % step, {
                 "schema":"hepta.same12.bp-projection.v5", "step":step,
                 "from_authoritative_point":projected_from, "target":target,
                 "gradient_uint64_words_hex":gradient_bits, "exact_gradient_error":errors,
                 "check":checked})
        point = result["point"]
        a.mark("BP_projected_updates_completed", cap=STEPS)
        if warm_working and step < STEPS:
            with phase(metrics, "bp_warm_capture", step):
                warm_seed = W.capture(result, checked, problem["rows"], step, a, emit)
        if step in DIAGNOSTICS:
            with phase(metrics, "bp_diagnostic", step):
                diagnostic = objective_value(problem, point, a, emit, "BP_STEP_"+str(step))
                save("BP_DIAGNOSTIC_%03d.private.json" % step, diagnostic)
                diagnostics[step] = diagnostic
        del parameters, loss, graph
        a.due()
    need(a.counts.get("BP_backwards_returned") == 128
         and a.counts.get("BP_projected_updates_completed") == 128
         and a.counts.get("BP_GRAPH_forward_operators_returned") == 1382784
         and a.counts.get("BP_GRAPH_leaves_recorded") == 1536
         and a.counts.get("BP_GRAPH_backward_nodes_visited") == 1384320
         and a.counts.get("BP_GRAPH_VJP_edge_contributions_returned") == 2024704,
         "ALL_FIXED_BP_STEPS_AND_GRAPH_COUNTS")
    if warm_working:
        need(a.counts.get("warm_seed_captures_completed") == STEPS-1
             and a.counts.get("warm_seed_consumptions_completed") == STEPS-1
             and a.counts.get("warm_rank_checks_completed") == STEPS-1,
             "ALL127_STRICT_WARM_INITIALIZATIONS")
    emit("BP_PATH_RETURN", {"selected_step":128, "point":point,
                            "diagnostic_steps":DIAGNOSTICS, "best_checkpoint_selection":False})
    return {"point":point, "selected_step":128, "diagnostics":diagnostics,
            "optimizer_kind":"128_SCALAR_F64_REVERSE_MODE_EXACT_PROJECTED_GD",
            "same_Torch_execution_claimed":False,
            "ordinary_unconstrained_BP_upper_bound_claimed":False}
