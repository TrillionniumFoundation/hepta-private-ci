"""Logical-shard equality checks on frozen exposed arrays, not physical execution.

Independent vectorized reference, direct per-row accumulation, output-column
consensus, and feature-column consensus. No candidate fit or model call.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import time
import numpy as np
from scipy.special import logsumexp


ROOT = Path(__file__).resolve().parent


def array_hash(array):
    array = np.ascontiguousarray(array)
    header = json.dumps(dict(shape=array.shape, dtype=array.dtype.str), sort_keys=True).encode()
    return hashlib.sha256(header+b"\n"+array.tobytes()).hexdigest()


def file_hash(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def reference(h, z, frozen, target, f, p, update, direction):
    current = z+h@update
    relative = np.column_stack((current, frozen))-current[np.arange(len(h)), target, None]
    conditional = logsumexp(relative, axis=1)
    probability = np.exp(relative[:, :z.shape[1]]-conditional[:, None])
    shift_gradient = probability.copy()
    shift_gradient[np.arange(len(h)), target] -= 1.
    directional_logits = h@direction
    average = np.sum(probability*directional_logits, axis=1)
    risk_shift, risk_direction = f@update, f@direction
    return dict(loss=float(np.sum(conditional)), gradient=h.T@shift_gradient,
        hvp=h.T@(probability*(directional_logits-average[:, None])),
        risk=.5*float(np.sum(risk_shift**2)), risk_gradient=f.T@risk_shift,
        risk_hvp=f.T@risk_direction, protection=p@update,
        energy=.5*float(np.sum(update**2)), probabilities=probability)


def row_shards(h, z, frozen, target, f, p, update, direction, count):
    gradient, hvp = np.zeros_like(update), np.zeros_like(update)
    losses, risk_values, risk_gradient, risk_hvp = [], [], np.zeros_like(update), np.zeros_like(update)
    protection = np.empty((len(p), update.shape[1]))
    gram = np.zeros((update.shape[0], update.shape[0]))
    teacher_rows, risk_rows, protection_rows = [], [], []
    for rows in np.array_split(np.arange(len(h)), count):
        teacher_rows.append(rows.tolist())
        for i in rows:
            logits = z[i]+h[i]@update
            relative = np.r_[logits, frozen[i]]-logits[target[i]]
            alternatives = math.fsum(math.exp(float(value)) for j, value in enumerate(relative) if j != target[i])
            losses.append(math.log1p(alternatives))
            probability = np.exp(relative[:-1])/(1.+alternatives)
            shift = probability.copy()
            shift[target[i]] -= 1.
            directional_logits = h[i]@direction
            average = math.fsum(float(x*y) for x, y in zip(probability, directional_logits))
            gradient += np.outer(h[i], shift)
            hvp += np.outer(h[i], probability*(directional_logits-average))
    for rows in np.array_split(np.arange(len(f)), count):
        risk_rows.append(rows.tolist())
        local = f[rows]
        risk_shift = local@update
        risk_values.append(.5*float(np.sum(risk_shift**2)))
        risk_gradient += local.T@risk_shift
        risk_hvp += local.T@(local@direction)
        gram += local.T@local
    for rows in np.array_split(np.arange(len(p)), count):
        protection_rows.append(rows.tolist())
        protection[rows] = p[rows]@update
    result = dict(loss=math.fsum(losses), gradient=gradient, hvp=hvp,
        risk=math.fsum(risk_values), risk_gradient=risk_gradient, risk_hvp=risk_hvp,
        protection=protection, energy=.5*float(np.sum(update**2)))
    moments = dict(gram=gram, risk_from_gram=.5*float(np.sum(update*(gram@update))),
        risk_gradient_from_gram=gram@update, risk_hvp_from_gram=gram@direction,
        normalization="One frozen global F=R/sqrt(96), then slice rows; no local renormalization",
        teacher_rows=teacher_rows, risk_rows=risk_rows, protection_rows=protection_rows)
    return result, moments


def output_column_consensus(h, z, frozen, target, f, p, update, direction, columns):
    blocks = [z[:, ids]+h@update[:, ids] for ids in columns]
    global_max = np.maximum.reduce([block.max(axis=1) for block in blocks]+[frozen])
    local_mass = [np.sum(np.exp(block-global_max[:, None]), axis=1) for block in blocks]
    # Exactly one frozen-bucket contribution, independent of participant count.
    denominator = np.exp(frozen-global_max)+np.sum(local_mass, axis=0)
    target_value, target_owners = np.zeros(len(h)), np.zeros(len(h), dtype=np.int64)
    probabilities = []
    for ids, block in zip(columns, blocks):
        probabilities.append(np.exp(block-global_max[:, None])/denominator[:, None])
        local_map = {int(j): k for k, j in enumerate(ids)}
        for i, label in enumerate(target):
            if int(label) in local_map:
                target_value[i] = block[i, local_map[int(label)]]
                target_owners[i] += 1
    if not np.all(target_owners == 1):
        raise ValueError("Every target must have exactly one output owner")
    directional_blocks = [h@direction[:, ids] for ids in columns]
    consensus_average = np.sum([np.sum(probability*directional, axis=1)
                                for probability, directional in zip(probabilities, directional_blocks)], axis=0)
    gradient, hvp = np.empty_like(update), np.empty_like(update)
    risk_gradient, risk_hvp, protection = np.empty_like(update), np.empty_like(update), np.empty((len(p), update.shape[1]))
    risks, energies, diagonal_only_hvp = [], [], np.empty_like(update)
    for ids, probability, directional in zip(columns, probabilities, directional_blocks):
        shift = probability.copy()
        local_map = {int(j): k for k, j in enumerate(ids)}
        for i, label in enumerate(target):
            if int(label) in local_map:
                shift[i, local_map[int(label)]] -= 1.
        gradient[:, ids] = h.T@shift
        hvp[:, ids] = h.T@(probability*(directional-consensus_average[:, None]))
        local_average = np.sum(probability*directional, axis=1)
        diagonal_only_hvp[:, ids] = h.T@(probability*(directional-local_average[:, None]))
        risk_shift = f@update[:, ids]
        risks.append(.5*float(np.sum(risk_shift**2)))
        energies.append(.5*float(np.sum(update[:, ids]**2)))
        risk_gradient[:, ids] = f.T@risk_shift
        risk_hvp[:, ids] = f.T@(f@direction[:, ids])
        protection[:, ids] = p@update[:, ids]
    result = dict(loss=float(np.sum(global_max+np.log(denominator)-target_value)),
        gradient=gradient, hvp=hvp, risk=math.fsum(risks), risk_gradient=risk_gradient,
        risk_hvp=risk_hvp, protection=protection, energy=math.fsum(energies))
    return result, dict(diagonal_only_hvp=diagonal_only_hvp,
        target_owner_counts=target_owners.tolist(), output_columns=[ids.tolist() for ids in columns])


def feature_column_consensus(h, z, frozen, target, f, p, update, direction, count):
    features = np.array_split(np.arange(update.shape[0]), count)
    logits = np.sum([h[:, ids]@update[ids] for ids in features], axis=0)
    directional_logits = np.sum([h[:, ids]@direction[ids] for ids in features], axis=0)
    risk_parts = [f[:, ids]@update[ids] for ids in features]
    risk_shift = np.sum(risk_parts, axis=0)
    risk_direction = np.sum([f[:, ids]@direction[ids] for ids in features], axis=0)
    current = z+logits
    relative = np.column_stack((current, frozen))-current[np.arange(len(h)), target, None]
    conditional = logsumexp(relative, axis=1)
    probability = np.exp(relative[:, :z.shape[1]]-conditional[:, None])
    shift = probability.copy()
    shift[np.arange(len(h)), target] -= 1.
    centered = probability*(directional_logits-np.sum(probability*directional_logits, axis=1)[:, None])
    gradient, hvp = np.empty_like(update), np.empty_like(update)
    risk_gradient, risk_hvp = np.empty_like(update), np.empty_like(update)
    for ids in features:
        gradient[ids], hvp[ids] = h[:, ids].T@shift, h[:, ids].T@centered
        risk_gradient[ids], risk_hvp[ids] = f[:, ids].T@risk_shift, f[:, ids].T@risk_direction
    naive_risk = math.fsum(.5*float(np.sum(part**2)) for part in risk_parts)
    cross_risk = math.fsum(float(np.sum(risk_parts[j]*risk_parts[k]))
                          for j in range(count) for k in range(j+1, count))
    result = dict(loss=float(np.sum(conditional)), gradient=gradient, hvp=hvp,
        risk=.5*float(np.sum(risk_shift**2)), risk_gradient=risk_gradient, risk_hvp=risk_hvp,
        protection=np.sum([p[:, ids]@update[ids] for ids in features], axis=0),
        energy=math.fsum(.5*float(np.sum(update[ids]**2)) for ids in features))
    return result, dict(feature_columns=[ids.tolist() for ids in features],
                        risk_without_cross_terms=naive_risk, risk_cross_terms=cross_risk,
                        naive_plus_cross=naive_risk+cross_risk)


def compare(reference_result, other, update, direction, p, xi, mu, eta):
    result, accepted = {}, True
    for key in ("loss", "risk", "energy"):
        absolute = abs(reference_result[key]-other[key])
        scaled = absolute/max(1., abs(reference_result[key]))
        result[key] = dict(reference=reference_result[key], aggregated=other[key], absolute_error=absolute, scaled_error=scaled)
        accepted = accepted and scaled <= 2e-10
    for key in ("gradient", "hvp", "risk_gradient", "risk_hvp", "protection"):
        absolute = float(np.linalg.norm(reference_result[key]-other[key]))
        reference_norm = float(np.linalg.norm(reference_result[key]))
        scaled = absolute/max(1., reference_norm)
        result[key] = dict(reference_norm=reference_norm, absolute_error=absolute, scaled_error=scaled)
        accepted = accepted and scaled <= 2e-9
    reference_joint = update+mu*reference_result["gradient"]+eta*reference_result["risk_gradient"]+p.T@xi
    other_joint = update+mu*other["gradient"]+eta*other["risk_gradient"]+p.T@xi
    reference_hvp = direction+mu*reference_result["hvp"]+eta*reference_result["risk_hvp"]
    other_hvp = direction+mu*other["hvp"]+eta*other["risk_hvp"]
    for name, left, right in (("lagrangian_gradient", reference_joint, other_joint),
                              ("lagrangian_hvp", reference_hvp, other_hvp)):
        absolute = float(np.linalg.norm(left-right))
        scaled = absolute/max(1., float(np.linalg.norm(left)))
        result[name] = dict(reference_norm=float(np.linalg.norm(left)), absolute_error=absolute, scaled_error=scaled)
        accepted = accepted and scaled <= 2e-9
    result["accepted"] = bool(accepted)
    return result


def payload_sizes(n, d, q, nr, np_):
    matrix = d*q*8
    packed = d*(d+1)//2*8
    return dict(dtype="little-endian F64 arrays, int64 targets; protocol/framing/TLS overhead excluded",
        update_or_direction_or_gradient_or_hvp=matrix,
        teacher_hidden=n*d*8, teacher_writable_logits=n*q*8,
        teacher_frozen_logmass=n*8, teacher_target_indices=n*8,
        teacher_static_total=n*(d+q+2)*8, normalized_risk_features=nr*d*8,
        protection_features=np_*d*8, original_parent_F32_rows=d*q*4,
        full_risk_gram=d*d*8, packed_symmetric_risk_gram=packed,
        row_star_logical_totals={str(k):dict(update_broadcast=k*matrix,
            loss_and_gradient_return=k*(8+matrix), direction_broadcast=k*matrix,
            hvp_return=k*matrix, risk_norm_return=k*8, one_time_packed_risk_gram_return=k*packed)
            for k in (2, 3)},
        output_columns=dict(global_max_vector=n*8, global_mass_vector=n*8,
            unique_target_value_vector=n*8, per_peer_CE_collective_array_bytes=3*n*8,
            additional_per_peer_HVP_consensus_vector=n*8,
            update_blocks_16_12=[d*16*8, d*(q-16)*8]),
        feature_columns=dict(teacher_partial_logits=n*q*8, risk_partial_row_predictions=nr*q*8,
            protection_partial_rows=np_*q*8, teacher_directional_logits=n*q*8,
            risk_directional_row_predictions=nr*q*8))


def run(output):
    output = Path(output).resolve()
    output.mkdir(parents=True, exist_ok=False)
    files = [Path(__file__).resolve(), ROOT/"inputs/INPUTS.npz",
        ROOT/"zero_risk_design_energy_local_v1/CANDIDATE.npz",
        ROOT/"positive_risk_tangent_bound_local_v1/RESULTS.json",
        ROOT/"positive_risk_tangent_bound_local_v1/DUAL_WITNESSES.npz"]
    before = {str(path.relative_to(ROOT)):file_hash(path) for path in files}
    protocol = dict(schema="hepta.pft.decentralized-coupling-check.protocol.v1", source_and_input_sha256=before,
        logical_shards_only=True, physical_decentralization_claim=False, speed_claim=False,
        row_shard_counts=[2, 3], output_column_sizes=[[16, 12], [10, 9, 9]], feature_shard_counts=[2, 3],
        probes=["zero_update", "frozen_design951", "diagnostic_perturbation_only"],
        original_rho=.95, risk_budget=.000025, scalar_tolerance_scaled=2e-10,
        matrix_tolerance_scaled=2e-9, fresh64_access=False, new_model_forward_calls=0,
        new_network_backprop_calls=0, candidate_refitted=False, source_candidates_modified=False)
    (output/"PROTOCOL.json").write_text(json.dumps(protocol, indent=2)+"\n")
    started = time.monotonic()
    with np.load(ROOT/"inputs/INPUTS.npz", allow_pickle=False) as archive:
        data = {key:archive[key].copy() for key in archive.files}
    with np.load(ROOT/"zero_risk_design_energy_local_v1/CANDIDATE.npz", allow_pickle=False) as archive:
        design = archive["ideal_update"].copy()
    bound = json.loads((ROOT/"positive_risk_tangent_bound_local_v1/RESULTS.json").read_text())["bounds"]["original95"]
    with np.load(ROOT/"positive_risk_tangent_bound_local_v1/DUAL_WITNESSES.npz", allow_pickle=False) as archive:
        xi = archive["original95_equality_multiplier"].copy()
    h, z = data["teacher_hidden"].astype(float), data["teacher_writable_logits"].astype(float)
    frozen, p = data["teacher_frozen_logsumexp"].astype(float), data["protection_hidden"].astype(float)
    raw_risk = np.vstack((data["calibration_hidden"], data["transfer_hidden"])).astype(float)
    f = raw_risk/np.sqrt(len(raw_risk))
    mapping = {int(token): j for j, token in enumerate(data["writable"])}
    target = np.array([mapping[int(token)] for token in data["targets"]], dtype=np.int64)
    coordinates = np.arange(design.size).reshape(design.shape)
    direction = np.sin(.017*coordinates)+np.cos(.031*coordinates)
    direction /= np.linalg.norm(direction)
    mu, eta = bound["probability_multiplier"], bound["risk_multiplier"]
    results = {}
    columns = [np.array_split(np.arange(design.shape[1]), 3), [np.arange(16), np.arange(16, design.shape[1])]]
    zero_reference = reference(h, z, frozen, target, f, p, np.zeros_like(design), direction)
    for name, update in (("zero_update", np.zeros_like(design)), ("frozen_design951", design),
                         ("diagnostic_perturbation_only", design+.002*direction)):
        global_result = reference(h, z, frozen, target, f, p, update, direction)
        entry = dict(global_loss=global_result["loss"], global_risk=global_result["risk"],
            global_gradient_norm=float(np.linalg.norm(global_result["gradient"])),
            global_hvp_norm=float(np.linalg.norm(global_result["hvp"])), row_shards={}, output_columns={}, feature_columns={})
        for count in (2, 3):
            aggregate, moments = row_shards(h, z, frozen, target, f, p, update, direction, count)
            comparison = compare(global_result, aggregate, update, direction, p, xi, mu, eta)
            comparison["moments"] = dict(gram_difference=float(np.linalg.norm(moments["gram"]-f.T@f)),
                risk_from_gram=moments["risk_from_gram"], direct_row_norm_risk=global_result["risk"],
                risk_from_gram_absolute_error=abs(moments["risk_from_gram"]-global_result["risk"]),
                risk_gradient_difference=float(np.linalg.norm(moments["risk_gradient_from_gram"]-global_result["risk_gradient"])),
                risk_hvp_difference=float(np.linalg.norm(moments["risk_hvp_from_gram"]-global_result["risk_hvp"])),
                teacher_row_counts=[len(rows) for rows in moments["teacher_rows"]],
                risk_row_counts=[len(rows) for rows in moments["risk_rows"]],
                protection_row_counts=[len(rows) for rows in moments["protection_rows"]])
            entry["row_shards"][str(count)] = comparison
            feature_result, cross = feature_column_consensus(h, z, frozen, target, f, p, update, direction, count)
            feature_comparison = compare(global_result, feature_result, update, direction, p, xi, mu, eta)
            feature_comparison["cross_terms"] = cross
            entry["feature_columns"][str(count)] = feature_comparison
        for ids in columns:
            key = "+".join(str(len(part)) for part in ids)
            aggregate, diagnostic = output_column_consensus(h, z, frozen, target, f, p, update, direction, ids)
            comparison = compare(global_result, aggregate, update, direction, p, xi, mu, eta)
            assembled_gradient = np.empty_like(update)
            naive_losses = []
            for block in ids:
                partial = np.zeros_like(update)
                partial[:, block] = update[:, block]
                partial_result = reference(h, z, frozen, target, f, p, partial, direction)
                assembled_gradient[:, block] = partial_result["gradient"][:, block]
                naive_losses.append(partial_result["loss"])
            comparison["missing_coupling_negative_controls"] = dict(
                block_diagonal_only_hvp_error=float(np.linalg.norm(diagnostic["diagonal_only_hvp"]-global_result["hvp"])),
                others_frozen_at_parent_gradient_error=float(np.linalg.norm(assembled_gradient-global_result["gradient"])),
                baseline_adjusted_independent_loss=math.fsum(naive_losses)-(len(ids)-1)*zero_reference["loss"],
                global_loss=global_result["loss"], target_owner_counts=diagnostic["target_owner_counts"])
            entry["output_columns"][key] = comparison
        epsilon = 2e-6
        plus = reference(h, z, frozen, target, f, p, update+epsilon*direction, direction)["gradient"]
        minus = reference(h, z, frozen, target, f, p, update-epsilon*direction, direction)["gradient"]
        fd_error = float(np.linalg.norm((plus-minus)/(2*epsilon)-global_result["hvp"]))
        fd_scaled = fd_error/max(1., float(np.linalg.norm(global_result["hvp"])))
        entry["independent_central_difference_hvp"] = dict(step=epsilon, absolute_error=fd_error,
            scaled_error=fd_scaled, accepted=fd_scaled <= 2e-6)
        results[name] = entry
    all_pass = all(check["accepted"] for entry in results.values()
        for family in ("row_shards", "output_columns", "feature_columns") for check in entry[family].values())
    all_pass = all_pass and all(entry["independent_central_difference_hvp"]["accepted"] for entry in results.values())
    shapes = dict(teacher_rows=len(h), risk_rows=len(f), protection_rows=len(p), width=design.shape[0], writable_outputs=design.shape[1])
    identity = dict(normalized_risk_factor_sha256=array_hash(f), teacher_hidden_sha256=array_hash(h),
        teacher_writable_baseline_sha256=array_hash(z), frozen_logmass_sha256=array_hash(frozen),
        target_columns_sha256=array_hash(target), writable_global_ids_sha256=array_hash(data["writable"]),
        primary_ideal_update_sha256=array_hash(design), common_direction_sha256=array_hash(direction),
        parent_rows_F32_sha256=array_hash(data["parent_rows"]))
    result = dict(protocol=protocol, shapes=shapes, identity=identity, common_mu=mu, common_eta=eta,
        all_checks_passed=bool(all_pass), comparisons=results,
        required_dense_array_bytes=payload_sizes(len(h), design.shape[0], design.shape[1], len(f), len(p)),
        source_and_inputs_unchanged=all(file_hash(path)==before[str(path.relative_to(ROOT))] for path in files),
        logical_shards_only=True, physical_decentralization_claim=False, speed_claim=False,
        wall_seconds=time.monotonic()-started)
    (output/"RESULTS.json").write_text(json.dumps(result, indent=2, allow_nan=False)+"\n")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    result = run(args.output)
    print(json.dumps({key:result[key] for key in ("all_checks_passed", "shapes", "source_and_inputs_unchanged", "wall_seconds")}, indent=2))
    raise SystemExit(0 if result["all_checks_passed"] and result["source_and_inputs_unchanged"] else 1)
