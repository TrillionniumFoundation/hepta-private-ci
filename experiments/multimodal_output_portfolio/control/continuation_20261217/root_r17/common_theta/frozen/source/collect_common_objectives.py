"""Terminal-only common-seed gradient collection and finite independent checks.

No CLI or dispatch authority is provided. ROOT must first derive and freeze the
normalized admission record from complete independent quality/parameter/cold
receipts and pin the imported source closure. These checks bind that record;
they do not replace the receivers that established its evidence.

This terminal-only fork keeps the same F32-primal/F64 local chart and real
objective values. It removes the legacy quality proxy-law tangent and uses
terminal-only objective VJPs. Independent saved-forward functional probes do
not prove derivatives of hard IEEE/Hamilton/codec/Q32 operations. No candidate,
optimizer or LP is run; old legacy-proxy LP consumers are intentionally incompatible.
"""
from dataclasses import dataclass
from fractions import Fraction
import hashlib
import json
import math
import sys

import torch
import joint_ndu_bundle as joint

SCHEMA = "common-theta-terminal-objective-collection.v1"
BACKEND_SHA256 = "aedb6f77b8adb2d128d9d4ce10f311aaa4a47109b8f5c51ffb9429749bccc275"
ARMS = ("mean", "ndu", "resource")
LAWS = ("continuous_q", "fine64_q", "legacy_hamilton16")
WORDS = 827123
VECTOR_BYTES = 6616984
ORIGIN = "677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8"
PROTECTED_RANGES = ((0, 12288), (12288, 12304), (14387, 277555), (277555, 294003))
REQUIRED_EVIDENCE = (
    "root_acceptance", "independent_result", "independent_quality",
    "independent_parameters", "complete_cold_seed", "public_cohort",
    "original_kappa", "train_manifest", "layout", "radius_plan",
)
REQUIRED_GATES = (
    "normal_independent_reception", "all_original_96_quality",
    "all_required_laws_available", "all_original_terminal_domains",
    "complete_four_modality_outputs", "exact_text_equality",
    "public_actor_consistency", "box4", "protected_original_bytes",
    "original_theta0_radius", "complete_cold_seed_match",
)


def need(condition, explanation):
    if not condition:
        raise ValueError(explanation)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def pin_ok(pin):
    return (isinstance(pin, dict) and type(pin.get("bytes")) is int
            and pin["bytes"] > 0 and isinstance(pin.get("sha256"), str)
            and len(pin["sha256"]) == 64
            and all(c in "0123456789abcdef" for c in pin["sha256"]))


def fraction_pair(value):
    need(isinstance(value, (list, tuple)) and len(value) == 2
         and all(isinstance(v, str) and len(v) <= 4096 for v in value),
         "bounded exact rational pair")
    numerator, denominator = (int(v) for v in value)
    need(denominator > 0 and str(numerator) == value[0]
         and str(denominator) == value[1], "canonical rational integers")
    return Fraction(numerator, denominator)


@dataclass(frozen=True)
class BoundSeedRecord:
    checkpoint_sha256: str
    record_sha256: str
    evidence: tuple
    norm_squared: Fraction


def bind_common_seed(record_raw, record_pin, original_floors):
    """Bind a ROOT-pinned normalization of already independent receipts.

    The later coordinator must bind original_floors to the original_kappa pin.
    Partial restoration records cannot substitute for these independent pins.
    This fork requires the already independently accepted same-thetaF record;
    it does not upgrade a new checkpoint or infer acceptance from these probes.
    """
    need(type(record_raw) is bytes and pin_ok(record_pin)
         and len(record_raw) == record_pin["bytes"]
         and digest(record_raw) == record_pin["sha256"], "complete frozen seed record")
    def unique(pairs):
        result = {}
        for key, value in pairs:
            need(key not in result, "duplicate seed-record JSON key")
            result[key] = value
        return result
    record = json.loads(record_raw, object_pairs_hook=unique)
    need(record.get("schema") == "common-theta-qualified-record.v1"
         and record.get("admission_class") == "NORMAL_INDEPENDENT_COMMON_FEASIBLE_SEED",
         "bound common-feasible-seed normalization")
    checkpoint = record["checkpoint"]
    need(pin_ok(checkpoint) and checkpoint["bytes"] == 3308492
         and record["thetaF_checkpoint_sha256"] == checkpoint["sha256"]
         and record["original_theta0_sha256"] == ORIGIN, "one thetaF and original origin")
    evidence = record["evidence"]
    need(set(evidence) == set(REQUIRED_EVIDENCE)
         and all(pin_ok(evidence[k]) for k in REQUIRED_EVIDENCE), "complete receipt pins")
    gates = record["independent_gates"]
    need(set(gates) == set(REQUIRED_GATES)
         and all(gates[k] is True for k in REQUIRED_GATES), "all independent seed gates")
    radius = fraction_pair(record["actual_original_radius_squared"])
    need(0 <= radius <= Fraction(1, 64), "original total theta0 radius")
    need(isinstance(original_floors, (list, tuple)) and len(original_floors) == 32,
         "complete original 32 floors")
    floors = tuple(fraction_pair(v) for v in original_floors)
    need(all(0 <= v <= 1 for v in floors)
         and all(floors[4*context] == 1 for context in range(8)),
         "original quality range and exact text floors")
    rows = record["quality_rows"]
    need(isinstance(rows, list) and len(rows) == 96, "all 96 actual rows")
    expected = tuple((law, context, mode) for law in LAWS
                     for context in range(8) for mode in range(4))
    for row, identity in zip(rows, expected):
        law, context, mode = identity
        need((row["law"], row["context"], row["mode"]) == identity,
             "fixed complete quality row order")
        actual = fraction_pair(row["quality"])
        floor = fraction_pair(row["kappa"])
        need(floor == floors[4*context+mode] and 0 <= actual <= 1 and actual >= floor,
             "original kappa, not H/S or pass-count selection")
        need(isinstance(row["source_field"], str) and row["source_field"],
             "explicit independent quality source field")
    return BoundSeedRecord(checkpoint["sha256"], record_pin["sha256"],
                           tuple((k, evidence[k]["sha256"]) for k in REQUIRED_EVIDENCE), radius)


def vector_bytes(vector):
    need(sys.byteorder == "little" and isinstance(vector, torch.Tensor)
         and vector.dtype == torch.float64 and vector.device.type == "cpu"
         and tuple(vector.shape) == (WORDS,)
         and bool(torch.isfinite(vector).all()), "full finite native F64 vector")
    raw = vector.detach().contiguous().numpy().tobytes(order="C")
    need(len(raw) == VECTOR_BYTES, "complete F64 vector bytes")
    return raw


def store_vector(writer, name, vector):
    raw = vector_bytes(vector)
    output_pin = writer(name, raw)
    need(pin_ok(output_pin) and output_pin.get("name") == name and output_pin["bytes"] == len(raw)
         and output_pin["sha256"] == digest(raw), "writer preserved all gradient bytes")
    return dict(output_pin)


def flatten_native(blocks):
    need(isinstance(blocks, tuple) and len(blocks) == 16, "all native parameter blocks")
    for block, (name, shape) in zip(blocks, joint.media.SHAPES):
        joint.finite(block, torch.float64, shape, "native F64 block " + name)
    vector = torch.cat(tuple(block.reshape(-1) for block in blocks))
    need(tuple(vector.shape) == (WORDS,), "complete original parameter order")
    return vector


def serializable_adjoint(adjoint):
    result = {key: value for key, value in adjoint.items() if key not in ("terminal", "raw_weights")}
    result["terminal_cotangent_f64le_hex"] = joint.words(adjoint["terminal"]).hex()
    result["raw_weight_cotangent_f64le_hex"] = joint.words(adjoint["raw_weights"]).hex()
    return result


def collect_common_objectives(seed_record_raw, seed_record_pin, original_floors,
                              model, original_raw, packets, anchors,
                              check, writer, backend_file_raw):
    """8 quality + 8 objective graphs; 48 + 24 complete native F64 VJPs.

    anchors must come from joint.admit_archive_context on all eight exact,
    independently decoded seed archives. No additional reference forward occurs.
    writer is the future coordinator's bounded append-only artifact writer.
    check enforces its cumulative task budget. This is not a full producer.
    """
    check()
    bound = bind_common_seed(seed_record_raw, seed_record_pin, original_floors)
    need(type(backend_file_raw) is bytes and digest(backend_file_raw) == BACKEND_SHA256,
         "exact terminal-only fork of the inspected joint backend source")
    need(len(packets) == len(anchors) == 8, "complete train-only context menu")
    checkpoint_raw, layout = model.checkpoint()
    need(len(checkpoint_raw) == 3308492 and digest(checkpoint_raw) == bound.checkpoint_sha256
         and layout["sha256"] == bound.checkpoint_sha256, "one shared unchanged checkpoint")
    need(type(original_raw) is bytes and len(original_raw) == 3308492
         and digest(original_raw) == ORIGIN, "complete original theta0 bytes")
    for start, end in PROTECTED_RANGES:
        need(checkpoint_raw[4*start:4*end] == original_raw[4*start:4*end],
             "protected original words, including negative zero")
    for context, (packet, anchor) in enumerate(zip(packets, anchors)):
        need(anchor["context"] == context and packet["split"] == "train"
             and anchor["video_id"] == packet["video_id"]
             and anchor["seed_sha"] == bound.checkpoint_sha256,
             "complete same-seed train context")
        need(anchor["classes"] == ((0, 1), (2,), (3,), (4,), (5,), (6,), (7,)),
             "UNSUPPORTED_PUBLIC_COHORT: fixed backend topology")
    roots = tuple(anchor["root"] for anchor in anchors)
    need(len(set(roots)) == 8, "UNSUPPORTED_PUBLIC_COHORT: root merge needs whole-cohort backend")
    child_owners = {}
    for context, anchor in enumerate(anchors):
        for key in anchor["child_keys"]:
            need(key not in child_owners or child_owners[key] == context,
                 "UNSUPPORTED_PUBLIC_COHORT: cross-context child alias")
            child_owners[key] = context
    quality_records, objective_records, context_records = [], [], []
    probes = fixed_probe_directions()
    independent_diagnostics, native_diagnostics = [], []
    sums = {arm: torch.zeros((WORDS,), dtype=torch.float64, device="cpu") for arm in ARMS}
    counts = dict(quality_graphs=0, objective_graphs=0, quality_vjps=0, objective_vjps=0,
                  head=0, advance=0, policy=0, captured_linear=0, initial_adapter_linear=0)
    for context, (packet, anchor) in enumerate(zip(packets, anchors)):
        check()
        quality_bundle, references = joint.build_quality_and_capture(
            model, packet, anchor, check, writer)
        counts["quality_graphs"] += 1
        need(quality_bundle.context == context and quality_bundle.purpose == "quality"
             and quality_bundle.seed_sha256 == bound.checkpoint_sha256,
             "quality bundle identity")
        independent = tuple(independent_saved_forward_jvp(
            model, quality_bundle, packet, anchor, probe, check) for probe in probes)
        independent_pin = _probe_json(writer, f"terminal_diagnostics/context_{context:02d}_independent.json",
                                      [value["report"] for value in independent])
        independent_diagnostics.append(independent_pin)
        need(all(row["passed"] for value in independent
                 for rows in value["report"]["primitive_terminal_secants"].values() for row in rows),
             "fixed terminal-variable epsilon diagnostics failed; no tolerance or epsilon retries")
        q_records = []
        for local in range(6):
            check()
            blocks, native_record = joint.quality_vjp(
                quality_bundle, local, retain_graph=(local != 5), check=check,
                law_channel="continuous_law_and_terminal" if local % 2 == 0 else "legacy_fixed_mass_terminal")
            gradient = flatten_native(blocks)
            output_pin = store_vector(writer, f"native_quality/context_{context:02d}_{local}.f64le",
                                      gradient)
            diagnostic = _native_probe_checks(gradient, probes, independent, "quality", local,
                                              writer, context)
            native_diagnostics.append(diagnostic)
            q_records.append(dict(ordinal=6*context+local, context=context, local_quality=local,
                                  modality=1+local//2,
                                  family="continuous_q" if local%2 == 0 else "legacy_fixed_mass_terminal",
                                  dtype="f64le", file=output_pin,
                                  value_semantics="unaveraged_context_constraint",
                                  native=native_record, independent_diagnostic=diagnostic))
            counts["quality_vjps"] += 1
            del blocks, gradient
        quality_records.extend(q_records)
        quality_report = quality_bundle.report
        need(quality_bundle.vjp_calls == 6, "six complete quality VJPs")
        del quality_bundle
        objective_bundle = joint.build_objective(model, packet, anchor, references, check, writer)
        need(_primal_signature(quality_report) == _primal_signature(objective_bundle.report),
             "independent quality-trace JVP binds every objective graph primal word")
        counts["objective_graphs"] += 1
        need(objective_bundle.context == context and objective_bundle.purpose == "objective"
             and objective_bundle.seed_sha256 == bound.checkpoint_sha256
             and objective_bundle.references_sha256 == references.content_sha256,
             "same fixed references on separately charged objective graph")
        arm_records = []
        for arm_index, arm in enumerate(ARMS):
            check()
            adjoints = joint.objective_adjoint(objective_bundle, arm)
            need(adjoints["value_semantics"] == "unaveraged_context_root"
                 and adjoints["global_averaging_applied"] is False
                 and adjoints["arm"] == arm, "root derivative before one global average")
            blocks, native_record = joint.objective_vjp(
                objective_bundle, adjoints, retain_graph=(arm_index != 2),
                check=check, channel="terminal")
            gradient = flatten_native(blocks)
            output_pin = store_vector(writer, f"native_objective/context_{context:02d}_{arm}.f64le",
                                      gradient)
            diagnostic = _native_probe_checks(gradient, probes, independent, "objective", arm,
                                              writer, context, native_value=adjoints["value"])
            native_diagnostics.append(diagnostic)
            # Fixed context order, separate F64 additions, no F32 accumulation.
            sums[arm].add_(gradient)
            need(bool(torch.isfinite(sums[arm]).all()), "finite fixed-order objective sum")
            arm_records.append(dict(context=context, arm=arm, dtype="f64le", file=output_pin,
                                    adjoints=serializable_adjoint(adjoints), native=native_record,
                                    applied_channel="terminal", effective_raw_edge_cotangent="all_zero",
                                    independent_diagnostic=diagnostic,
                                    value_semantics="unaveraged_context_root"))
            counts["objective_vjps"] += 1
            del blocks, gradient, adjoints
        objective_records.extend(arm_records)
        objective_report = objective_bundle.report
        need(objective_bundle.vjp_calls == 3, "three complete objective VJPs")
        for report in (quality_report, objective_report):
            for name in ("head", "advance", "policy", "captured_linear", "initial_adapter_linear"):
                counts[name] += report["counters"][name]
        context_records.append(dict(context=context, references_body=references.body(),
                                    references_sha256=references.content_sha256,
                                    quality_report=quality_report, objective_report=objective_report))
        del objective_bundle, independent
        check()
    means = []
    for arm in ARMS:
        check()
        total = sums[arm]
        averaged = total / 8.0
        need(bool(torch.isfinite(averaged).all()), "finite once-averaged global objective")
        underflow_to_zero = int(((total != 0) & (averaged == 0)).sum().item())
        if arm == "resource":
            need(int(torch.count_nonzero(averaged)) == 0,
                 "resource terminal-only gradient is exact structural zero")
        means.append(dict(arm=arm, dtype="f64le", file=store_vector(
            writer, f"objective_average/{arm}.f64le", averaged),
            summed_contexts=list(range(8)), divisor=8, averaging_passes=1,
            represented_nonzero_sum_rounded_to_zero_words=underflow_to_zero,
            exact_real_average_claimed=False))
    need(counts == dict(quality_graphs=8, objective_graphs=8, quality_vjps=48, objective_vjps=24,
                        head=1216, advance=128, policy=144, captured_linear=1616,
                        initial_adapter_linear=64), "complete common graph and reverse menu")
    need(len(independent_diagnostics) == 8 and len(native_diagnostics) == 72,
         "complete frozen independent diagnostic artifact menu")
    final_raw, final_layout = model.checkpoint()
    need(final_raw == checkpoint_raw and final_layout == layout, "unchanged collection checkpoint")
    return dict(schema=SCHEMA, seed_sha256=bound.checkpoint_sha256,
                seed_record_sha256=bound.record_sha256, source_evidence=list(bound.evidence),
                counts=counts, native_quality=quality_records, native_objective=objective_records,
                objective_averages=means, contexts=context_records,
                native_words=59552856, native_bytes=476422848,
                objective_average_bytes=19850952,
                quality_constraints_averaged=False, objective_averaging_passes=1,
                objective_channel="terminal", legacy_quality_channel="fixed_actual_leaf_mass",
                diagnostic_schema="fixed-trace-independent-directional.v1",
                probe_directions=[p["descriptor"] for p in probes],
                independent_diagnostics=independent_diagnostics, native_diagnostics=native_diagnostics,
                fixed_independent_JVPs=16, native_directional_comparisons=144,
                native_root_value_comparisons=48, manual_head_tangents=1216,
                manual_canonical_policy_tangents=128, manual_canonical_advance_tangents=112,
                primitive_terminal_secants=144, extra_model_reference_forwards=0,
                resource_gradient_structurally_zero=True, solver_calls=0, candidate_checkpoints=0,
                all_original_96_quality_gate_definitions_preserved=True,
                fine64_hard_gradient_claimed=False,
                fine64_future_actual_gate_required=True,
                legacy_proxy_gradients_or_basis_reused=False,
                old_legacy_proxy_LP_schema_compatible=False,
                fixed_Hamilton_law_not_proved_for_any_new_checkpoint=True,
                future_actual_counts_and_public_membership_guards_required=True,
                actual_codec_or_candidate_evaluations=0, thetaF_created=False,
                true_Hamilton_Q32_or_IEEE_derivative_claimed=False,
                receiver_or_training_success_claimed=False)

# Fixed, public functional directions. They are never written to a checkpoint.
PROBE_ATOL = 2.0 ** -42
PROBE_RTOL = 2.0 ** -30
PRIMITIVE_FD_ATOL = 2.0 ** -38
PRIMITIVE_FD_RTOL = 2.0 ** -24
PRIMITIVE_EPSILONS = (2.0 ** -8, 2.0 ** -10, 2.0 ** -12)
PROBE_NAMES = ("all16_sparse", "policy_only")


def fixed_probe_directions():
    """Two predeclared coordinate directions, independent of targets/gradients."""
    result = []
    for probe_name in PROBE_NAMES:
        tensors, coordinates, offset = {}, [], 0
        for name, shape in joint.media.SHAPES:
            tensor = torch.zeros(shape, dtype=torch.float64, device="cpu")
            size = tensor.numel()
            entries = ((0, 2.0**-10), (size-1, -(2.0**-11))) if probe_name == "all16_sparse" else ()
            if probe_name == "policy_only" and name == "policy_w":
                entries = ((0, 2.0**-10), (size-1, -(2.0**-11)))
            if probe_name == "policy_only" and name == "policy_b":
                entries = ((1, 2.0**-10), (3, -(2.0**-10)))
            for index, value in entries:
                tensor.reshape(-1)[index] = value
                coordinates.append(dict(block=name, block_index=index, global_index=offset+index,
                                        value_hex=value.hex()))
            tensors[name] = tensor
            offset += size
        need(offset == WORDS and len(coordinates) == (32 if probe_name == "all16_sparse" else 4),
             "complete frozen sparse probe definition")
        descriptor = dict(name=probe_name, coordinates=coordinates, original_parameter_words=WORDS,
                          applied_to_checkpoint=False, selected_using_gradient_or_targets=False,
                          protected_coordinates_are_functional_probes_only=True)
        result.append(dict(name=probe_name, tensors=tensors, descriptor=descriptor))
    return tuple(result)


def _probe_scalar(value):
    value = float(value)
    need(math.isfinite(value), "finite independent scalar")
    return value


def _probe_record(left, right, *, absolute=PROBE_ATOL, relative=PROBE_RTOL):
    left, right = _probe_scalar(left), _probe_scalar(right)
    error = abs(left-right)
    tolerance = absolute + relative*max(abs(left), abs(right))
    return dict(native_or_secant_hex=left.hex(), independent_jvp_hex=right.hex(),
                absolute_error_hex=error.hex(), tolerance_hex=tolerance.hex(),
                passed=error <= tolerance, absolute_tolerance_hex=absolute.hex(),
                relative_tolerance_hex=relative.hex(),
                finite_functional_test_not_full_Jacobian_proof=True)


def _sparse_native_dot(gradient, probe):
    need(gradient.dtype == torch.float64 and tuple(gradient.shape) == (WORDS,),
         "complete native vector before independent sparse contraction")
    terms = [float(gradient[c["global_index"]])*float.fromhex(c["value_hex"])
             for c in probe["descriptor"]["coordinates"]]
    need(all(math.isfinite(x) for x in terms), "finite native sparse terms")
    return math.fsum(terms)


def _independent_local_value_jvp(values, tangents, weights, arm):
    """Independent forward-mode moment equations; no native cotangent is read."""
    need(arm in ARMS and len(values) == len(tangents) == len(weights) > 0,
         "fixed local primitive menu")
    x, dx, w = tuple(map(float, values)), tuple(map(float, tangents)), tuple(map(float, weights))
    need(all(math.isfinite(v) and 0 <= v <= 1 for v in x)
         and all(math.isfinite(v) for v in dx)
         and all(math.isfinite(v) and v > 0 for v in w), "primitive original domain")
    total = math.fsum(w)
    p = tuple(v/total for v in w)
    mean = math.fsum(q*v for q, v in zip(p, x))
    dmean = math.fsum(q*v for q, v in zip(p, dx))
    variance = math.fsum(q*(v-mean)*(v-mean) for q, v in zip(p, x))
    dvariance = 2.0*math.fsum(q*(v-mean)*(dv-dmean) for q, v, dv in zip(p, x, dx))
    alpha, a, b = (0.25, 1.125, 0.015625) if arm == "ndu" else (0.0, 1.0, 0.0)
    rhs = mean-alpha*variance
    need(math.isfinite(rhs) and rhs >= 0, "independent bounded implicit RHS")
    if b == 0 or rhs == 0:
        value = rhs/a
    else:
        low, high = 0.0, rhs/a
        if high*(a+b*high*high) < rhs:
            high = math.nextafter(high, math.inf)
        for _ in range(104):
            midpoint = (low+high)/2.0
            if midpoint == low or midpoint == high:
                break
            if midpoint*(a+b*midpoint*midpoint) < rhs:
                low = midpoint
            else:
                high = midpoint
        value = (low+high)/2.0
    tangent = (dmean-alpha*dvariance)/(a+3.0*b*value*value)
    need(math.isfinite(value) and math.isfinite(tangent), "finite independent implicit pair")
    return value, tangent


def _independent_fixed_law_root(values, tangents, anchor, groups, arm):
    mass = tuple(float(q) for q in anchor["exact_mass"]["legacy_hamilton16"])
    children, dchildren, weights = [float(values[0])], [float(tangents[0])], [mass[0]]
    for group in groups:
        y, dy = _independent_local_value_jvp(
            [values[i] for i in group], [tangents[i] for i in group],
            [mass[i] for i in group], arm)
        children.append(y)
        dchildren.append(dy)
        weights.append(math.fsum(mass[i] for i in group))
    return _independent_local_value_jvp(children, dchildren, weights, arm)


def _independent_primitive_secants(values, tangents, anchor, groups, arm, check):
    """Finite differences of terminal variables only, never model/checkpoint FD."""
    _, derivative = _independent_fixed_law_root(values, tangents, anchor, groups, arm)
    records = []
    for epsilon in PRIMITIVE_EPSILONS:
        check()
        positive = [float(x)+epsilon*float(d) for x, d in zip(values, tangents)]
        negative = [float(x)-epsilon*float(d) for x, d in zip(values, tangents)]
        need(all(0 <= x <= 1 for x in positive+negative),
             "predeclared terminal-only FD remains in the original domain; no epsilon retries")
        zero = [0.0]*len(values)
        plus, _ = _independent_fixed_law_root(positive, zero, anchor, groups, arm)
        minus, _ = _independent_fixed_law_root(negative, zero, anchor, groups, arm)
        record = _probe_record((plus-minus)/(2.0*epsilon), derivative,
                               absolute=PRIMITIVE_FD_ATOL, relative=PRIMITIVE_FD_RTOL)
        record.update(epsilon_hex=epsilon.hex(), terminal_variable_only=True,
                      hard_model_or_checkpoint_finite_difference=False)
        records.append(record)
    return records

@torch.no_grad()
def independent_saved_forward_jvp(model, bundle, packet, anchor, probe, check):
    """Manual forward-mode tangent on saved F32 values, without native adjoints.

    No autograd API, custom backward, finite checkpoint perturbation, new
    parameter checkpoint, optimizer, encoder, codec or external process.
    """
    need(bundle.context == anchor["context"] and bundle.seed_sha256 == anchor["seed_sha"],
         "independent JVP uses exactly the admitted same-point trace")
    trace, direction = bundle.trace, probe["tensors"]
    weights = {name: model.weights[name].detach().double() for name, _ in joint.media.SHAPES}
    counts = dict(initial_blocks=0, heads=0, canonical_advance=0, canonical_policy=0,
                  physical_state_bindings=0, recorded_linear_tangents=0)
    dq_payload, draw_heads, dh_states, qc, dqc = {}, {}, {}, {}, {}
    target_values = {m: tuple(float(x) for x in packet["targets"][m][1]) for m in (1, 2, 3)}

    def finite_vector(value, size, description):
        need(value.dtype == torch.float64 and value.device.type == "cpu"
             and tuple(value.shape) == (size,) and not value.requires_grad
             and bool(torch.isfinite(value).all()), description)
        return value

    def linear(operation, prefix, dx):
        check()
        saved_x, saved_y = trace["linear"][(operation, prefix)]
        x = saved_x.reshape(-1).double()
        w, dw, db = weights[prefix+"_w"], direction[prefix+"_w"], direction[prefix+"_b"]
        finite_vector(dx, w.shape[1], "manual linear incoming tangent")
        out = torch.mv(w, dx) + torch.mv(dw, x) + db
        counts["recorded_linear_tangents"] += 1
        return finite_vector(out, saved_y.numel(), "manual linear tangent")

    h0 = trace["h0"].reshape(-1).double()
    pieces = []
    for m in range(4):
        z = torch.mv(direction["adapter_w"][m], packet["embedding"][m].double()) + direction["adapter_b"][m]
        saved = h0[4*m:4*m+4]
        pieces.append((1-saved*saved)*z*packet["mask"][m].double())
        counts["initial_blocks"] += 1
    dh0 = finite_vector(torch.cat(pieces), 16, "manual initial tangent")
    dh_states[0] = dh0

    def head(index, state_tangent, mode, innovation):
        need(index not in draw_heads and anchor["payloads"][index]["mode"] == mode,
             "manual fixed complete head menu")
        inp, _ = trace["linear"][("head:"+str(index), "head"+str(mode))]
        private = inp.reshape(-1).double()
        entering = dh0 if mode == 0 else state_tangent
        dprivate = entering if innovation == 0 else (1-private*private)*entering
        dz = linear("head:"+str(index), "head"+str(mode), dprivate)
        primal = trace["raw_heads"][index].reshape(-1).double()
        dr = dz if mode == 0 else (1-primal*primal)*dz
        finite_vector(dr, joint.media.DIMENSIONS[mode], "manual head tangent")
        draw_heads[index] = dr
        if mode == 0:
            derivative = 0.0
        else:
            scale, span = (32767.0, 65535.0) if mode == 2 else (127.5, 255.0)
            raw_values, dvalues, targets = primal.tolist(), dr.tolist(), target_values[mode]
            need(len(raw_values) == len(dvalues) == len(targets), "full aligned numeric target")
            terms = []
            for x, dx, target in zip(raw_values, dvalues, targets):
                decoded = scale*x if mode == 2 else scale*(x+1.0)
                terms.append((decoded-target)*scale*dx)
            derivative = -2.0*math.fsum(terms)/(len(targets)*span*span)
        dq_payload[index] = _probe_scalar(derivative)
        counts["heads"] += 1
        check()

    def policy(node, state_tangent):
        z = trace["linear"][("actor:"+str(node), "policy")][1].reshape(-1).double().tolist()
        pre = linear("actor:"+str(node), "policy",
                     torch.cat((state_tangent, torch.zeros(6, dtype=torch.float64, device="cpu"))))
        slope = [1.5*(1.0-math.tanh(v)**2) for v in z]
        dt = [s*float(d) for s, d in zip(slope, pre)]
        p = trace["physical_policy"][node].double().tolist()
        total = math.fsum(p)
        center = math.fsum(q*d for q, d in zip(p, dt))/total
        dp = [q*(d-center) for q, d in zip(p, dt)]
        dtotal = math.fsum(dp)
        current = [(1.0+11.0*(q/total))/16.0 for q in p]
        tangent = [(11.0/16.0)*((dq*total-q*dtotal)/(total*total)) for q, dq in zip(p, dp)]
        need(all(math.isfinite(x) for x in current+tangent)
             and all(abs(x-float(y)) <= 2.0**-48 for x, y in zip(current, trace["qc"][node])),
             "independent normalized actor point binding")
        qc[node], dqc[node] = current, tangent
        counts["canonical_policy"] += 1

    for mode in range(4):
        head(mode, dh0, mode, 0)
    policy(0, dh0)
    first_feedback = {}
    for n in range(8):
        mode, index = n//2, joint.FIRST[n]
        head(index, dh0, mode, -1 if n%2 == 0 else 1)
        if mode == 0:
            observation = torch.zeros(16, dtype=torch.float64, device="cpu")
        else:
            dr = draw_heads[index]
            if mode == 2:
                dr = dr*(32767.0/32768.0)
            length = dr.numel()
            means = [dr[length*k//15:length*(k+1)//15].mean() for k in range(15)]
            observation = torch.stack(means+[dr.new_zeros(())])
        first_feedback[n] = finite_vector(observation, 16, "manual anchored feedback tangent")

    for group, members in enumerate(anchor["classes"]):
        first, representative, action = members[0], members[0]+1, members[0]//2
        coefficients = [float(Fraction(int(p[0]), int(p[1]))) for p in trace["rho_groups"][group]]
        observation = first_feedback[members[0]]*coefficients[0]
        for n, coefficient in zip(members[1:], coefficients[1:]):
            observation = observation + first_feedback[n]*coefficient
        # Conditional public-class mixing is a frozen reference, not a policy tangent.
        entering = torch.cat((dh0, torch.zeros(5, dtype=torch.float64, device="cpu"), observation,
                              torch.zeros(7, dtype=torch.float64, device="cpu")))
        first_tangent = linear("advance:"+str(first), "flow1", entering)
        hidden = trace["linear"][("advance:"+str(first), "flow2")][0].reshape(-1).double()
        first_tangent = (1-hidden*hidden)*first_tangent
        last_tangent = linear("advance:"+str(first), "flow2", first_tangent)
        saved_state = trace["states"][representative].reshape(-1).double()
        dh = finite_vector((1-saved_state*saved_state)*last_tangent, 16, "manual shared state tangent")
        counts["canonical_advance"] += 1
        policy(representative, dh)
        for n in members:
            dh_states[n+1] = dh
            qc[n+1], dqc[n+1] = qc[representative], dqc[representative]
            counts["physical_state_bindings"] += 1
            for mode in range(4):
                for j, innovation in enumerate((-1, 1)):
                    head(5+9*n+2*mode+j, dh, mode, innovation)
    need(set(draw_heads) == set(range(76)) and set(qc) == set(range(9)),
         "manual full original physical catalog and alias bindings")
    need(counts == dict(initial_blocks=4, heads=76, canonical_advance=7, canonical_policy=8,
                        physical_state_bindings=8, recorded_linear_tangents=98),
         "fixed independent saved-forward JVP work menu")

    mass, dmass = [qc[0][4]], [dqc[0][4]]
    for n in range(8):
        reach, dreach = qc[0][n//2]/2.0, dqc[0][n//2]/2.0
        mass.append(reach*qc[n+1][4])
        dmass.append(dreach*qc[n+1][4]+reach*dqc[n+1][4])
        for mode in range(4):
            for _ in range(2):
                mass.append(reach*qc[n+1][mode]/2.0)
                dmass.append((dreach*qc[n+1][mode]+reach*dqc[n+1][mode])/2.0)
    legacy_mass = [float(p) for p in anchor["exact_mass"]["legacy_hamilton16"]]
    need(len(mass) == len(dmass) == len(legacy_mass) == 73,
         "all independent full leaf masses")
    need(all(abs(x-float(y)) <= 2.0**-47 for x, y in zip(mass, bundle.continuous_mass.detach()))
         and legacy_mass == bundle.legacy_proxy_mass.detach().tolist(),
         "same continuous represented values and exact legacy masses")
    qualities = [[float(anchor["payloads"][i]["quality"]) for i in indices]
                 for indices in anchor["leaves"]]
    dqualities = [[dq_payload[i] for i in indices] for indices in anchor["leaves"]]
    need(qualities == bundle.full_leaf_qualities.detach().tolist(),
         "all292 actual four-modality quality value anchors")
    quality_tangents = []
    for mode in (1, 2, 3):
        quality_tangents.append(math.fsum(
            dm*q[mode]+mu*dq[mode] for dm, mu, q, dq in zip(dmass, mass, qualities, dqualities)))
        quality_tangents.append(math.fsum(mu*dq[mode] for mu, dq in zip(legacy_mass, dqualities)))
    dphi, minimum_masks = [], []
    for q, dq in zip(qualities, dqualities):
        minimum = min(q)
        mask = [int(v == minimum) for v in q]
        selected = [dq[i] for i, yes in enumerate(mask) if yes]
        dphi.append(math.fsum(dq)/8.0 + math.fsum(selected)/(2.0*len(selected)))
        minimum_masks.append(mask)
    need(minimum_masks == bundle.report["minimum_masks"],
         "same saved minimum supergradient, not a differentiable-min claim at ties")
    values = [float(p) for p in anchor["phi"]]
    need(values == bundle.net_terminals.detach().tolist(),
         "same actual Q32 terminal values in independent objective check")
    resource_values = [(19-(10,15,19)[d])/64.0 for d in anchor["depths"]]
    need(resource_values == bundle.resource_terminals.detach().tolist(),
         "same depth-derived resource terminals")
    roots, tangents, secants = {}, {}, {}
    for arm in ARMS:
        selected_values = resource_values if arm == "resource" else values
        selected_tangents = [0.0]*73 if arm == "resource" else dphi
        root, derivative = _independent_fixed_law_root(
            selected_values, selected_tangents, anchor, bundle.graph_groups, arm)
        roots[arm], tangents[arm] = root, derivative
        secants[arm] = _independent_primitive_secants(
            selected_values, selected_tangents, anchor, bundle.graph_groups, arm, check)
    if probe["name"] == "policy_only":
        need(all(d == 0.0 for d in dphi) and all(quality_tangents[i] == 0.0 for i in (1,3,5))
             and all(tangents[arm] == 0.0 for arm in ARMS),
             "policy-only control has exact zero fixed-law terminal channels")
    need(tangents["resource"] == 0.0, "fixed depth and law imply exact zero resource JVP")
    need(all(math.isfinite(v) for v in quality_tangents+dphi+list(tangents.values())),
         "finite complete independent diagnostic")
    report = dict(direction=probe["descriptor"], context=bundle.context,
                  seed_sha256=bundle.seed_sha256, references_sha256=bundle.references_sha256,
                  counters=counts, native_backward_or_autograd_called=False,
                  actual_model_or_codec_forwards=0, frozen_trace_reused=True,
                  terminal_only_primary_law="legacy_hamilton16",
                  continuous_quality_includes_law_tangent=True,
                  legacy_quality_mass_tangent_exact_zero=True,
                  fine64_quality_derivative_claimed=False,
                  quality_jvp_hex=[v.hex() for v in quality_tangents],
                  objective_jvp_hex={k:v.hex() for k,v in tangents.items()},
                  independent_root_value_hex={k:v.hex() for k,v in roots.items()},
                  terminal_jvp_hex=[v.hex() for v in dphi],
                  payload_quality_jvp_hex=[dq_payload[i].hex() for i in range(76)],
                  primitive_terminal_secants=secants,
                  minimum_rule="uniform saved-mask supergradient; no ordinary min derivative at ties",
                  informative_terminal_direction=any(v != 0 for v in dphi),
                  finite_probes_are_not_full_Jacobian_or_true_hard_gradient_proof=True)
    check()
    return dict(quality=tuple(quality_tangents), objective=tangents, roots=roots, report=report)

def _probe_json(writer, name, value):
    raw = (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n").encode("utf-8")
    result = writer(name, raw)
    need(pin_ok(result) and result.get("name") == name and result["bytes"] == len(raw)
         and result["sha256"] == digest(raw), "complete bounded diagnostic artifact")
    return dict(result)


def _primal_signature(report):
    result = []
    for record in report["forward_blobs"]:
        name = record["name"]
        need(name.startswith(report["purpose"]+"/"), "declared forward purpose prefix")
        result.append((name.split("/", 1)[1], record["dtype"], record["shape"],
                       record["bytes"], record["sha256"]))
    return result


def _native_probe_checks(gradient, probes, independent, kind, identity, writer, context, native_value=None):
    need(kind in ("quality", "objective") and len(probes) == len(independent) == 2,
         "fixed complete duality menu")
    rows = []
    for probe, reference in zip(probes, independent):
        expected = reference["quality"][identity] if kind == "quality" else reference["objective"][identity]
        observed = _sparse_native_dot(gradient, probe)
        row = _probe_record(observed, expected)
        row.update(probe=probe["name"], kind=kind, identity=identity,
                   sparse_coordinate_count=len(probe["descriptor"]["coordinates"]),
                   independent_JVP_did_not_consume_native_gradient=True)
        if native_value is not None:
            row["root_value_check"] = _probe_record(
                native_value, reference["roots"][identity], absolute=2.0**-44, relative=2.0**-42)
            row["passed"] = row["passed"] and row["root_value_check"]["passed"]
        rows.append(row)
    required_policy_zero = kind == "objective" or (kind == "quality" and identity % 2 == 1)
    policy_nonzeros = int(torch.count_nonzero(gradient[14272:14387]))
    full_nonzeros = int(torch.count_nonzero(gradient)) if kind == "objective" and identity == "resource" else None
    passed = all(row["passed"] for row in rows)
    passed = passed and (not required_policy_zero or policy_nonzeros == 0)
    passed = passed and (full_nonzeros is None or full_nonzeros == 0)
    record = dict(schema="terminal-native-duality-check.v1", context=context, kind=kind, identity=identity,
                  checks=rows, policy_nonzero_words=policy_nonzeros,
                  policy_zero_required=required_policy_zero, resource_full_nonzero_words=full_nonzeros,
                  resource_zero_is_structural_not_solver_fallback=(kind == "objective" and identity == "resource"),
                  passed=passed, tolerance_relaxed_after_observation=False)
    pin = _probe_json(writer, f"terminal_diagnostics/context_{context:02d}_{kind}_{identity}.json", record)
    need(passed, "predeclared independent fixed-trace duality or structural-zero check failed; no retries")
    return pin
