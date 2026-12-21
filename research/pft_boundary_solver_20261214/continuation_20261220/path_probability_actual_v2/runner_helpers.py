"""Streaming path metrics, complete-state restoration and integrity helpers."""
import hashlib
import math
import time
import numpy as np


def array_digest(value):
    return hashlib.sha256(np.ascontiguousarray(value).tobytes()).hexdigest()


def path_metrics(logits, targets, rho, full_log_probabilities):
    values, targets = np.asarray(logits), np.asarray(targets)
    if values.ndim != 2 or not len(values) or targets.shape != (len(values),):
        raise ValueError('teacher path shape mismatch')
    logs = [float(full_log_probabilities(values[i:i+1])[0, target])
            for i, target in enumerate(targets)]
    log_probability = float(np.sum(np.asarray(logs, dtype=np.float64)))
    probability = float(math.exp(log_probability))
    if not np.isfinite(log_probability) or not np.isfinite(probability):
        raise FloatingPointError('nonfinite actual path probability')
    log_pass, probability_pass = log_probability >= math.log(rho), probability >= rho
    return {'rows': len(values), 'vocabulary': values.shape[1],
            'teacher_target_log_probabilities': logs,
            'teacher_target_probabilities': np.exp(logs).tolist(),
            'teacher_path_log_probability': log_probability,
            'teacher_path_probability': probability,
            'strict_log_path_floor': bool(log_pass),
            'strict_probability_path_floor': bool(probability_pass),
            'strict_path_floor_passed': bool(log_pass and probability_pass),
            'teacher_top1': values.argmax(axis=1).tolist(),
            'full_vocabulary_logits_sha256': array_digest(values),
            'arithmetic': 'rowwise_F64_complete_vocabulary_metrics_of_supplied_logits',
            'no_probability_tolerance_or_safety_buffer': True}


def snapshot_all(model):
    return {(kind, name): tensor.detach().clone() for kind, pairs in
            [('parameter', model.named_parameters()), ('buffer', model.named_buffers())]
            for name, tensor in pairs}


def restore_all(runtime, snapshot, expected_digest):
    current = {(kind, name): tensor for kind, pairs in
               [('parameter', runtime.model.named_parameters()), ('buffer', runtime.model.named_buffers())]
               for name, tensor in pairs}
    if set(current) != set(snapshot):
        raise ValueError('parameter/buffer identity changed; complete restoration unavailable')
    with runtime.torch.no_grad():
        for key, original in snapshot.items():
            if tuple(current[key].shape) != tuple(original.shape) or current[key].dtype != original.dtype:
                raise ValueError('parameter/buffer shape or dtype changed')
            current[key].copy_(original)
    if runtime.state_digest() != expected_digest:
        raise ValueError('complete parameter/buffer bytes failed restoration')
    return True


def readonly_model_digest(model):
    digest = hashlib.sha256()
    for kind, pairs in [('parameter', model.named_parameters()), ('buffer', model.named_buffers())]:
        for name, tensor in pairs:
            if kind == 'parameter' and name == 'embed_out.weight':
                continue
            digest.update((kind+name+str(tuple(tensor.shape))+str(tensor.dtype)).encode())
            digest.update(tensor.detach().cpu().contiguous().numpy().tobytes())
    return digest.hexdigest()


def installation_arrays(parent_head, writable, update):
    parent = np.asarray(parent_head)
    if parent.dtype != np.float32 or not np.isfinite(parent).all():
        raise ValueError('finite original F32 head required')
    tokens, delta = np.asarray(writable), np.asarray(update, dtype=np.float64)
    if delta.shape != (parent.shape[1], len(tokens)) or not np.isfinite(delta).all():
        raise ValueError('proposal dimensions/finiteness differ')
    parent_rows = parent[tokens].copy()
    installed = (parent_rows.astype(np.float64)+delta.T).astype(np.float32)
    if not np.isfinite(installed).all():
        raise FloatingPointError('nonfinite F32 head proposal')
    expected = parent.copy()
    expected[tokens] = installed
    return parent_rows, installed, expected


def verify_head_words(runtime, expected):
    actual = runtime.model.embed_out.weight.detach().cpu().numpy()
    if actual.dtype != np.float32 or actual.shape != expected.shape:
        raise ValueError('head dtype/shape changed')
    if not np.array_equal(actual.view(np.uint32), expected.view(np.uint32)):
        raise ValueError('complete head word readback differs, including nonwritable rows')
    return array_digest(actual)


def stage_call(runtime, phases, name, call):
    if name in phases:
        raise ValueError('stage may not be silently replayed')
    before, started = runtime.counter.copy(), time.monotonic()
    item = {'completed': False}
    phases[name] = item
    try:
        value = call()
        item['completed'] = True
        return value
    finally:
        item['seconds'] = time.monotonic()-started
        item['model_counts'] = {key: runtime.counter[key]-before[key] for key in before}


def assess_design_update(hidden, protection, logits, targets, writable, update, rho,
                         full_log_probabilities):
    candidate = np.asarray(logits, dtype=np.float64).copy()
    candidate[:, writable] += hidden@update
    measured = path_metrics(candidate, targets, rho, full_log_probabilities)
    preservation = float(np.max(np.abs(protection@update), initial=0.))
    energy = float(np.sum(update*update)/2)
    return {'identity_proposal_energy': energy, 'teacher': measured,
            'original_full_vocabulary_loss': -measured['teacher_path_log_probability'],
            'loss_minus_alpha': -measured['teacher_path_log_probability']+math.log(rho),
            'max_abs_original_P_U': preservation,
            'strict_probability_and_numerical_protection_feasible': bool(
                measured['strict_path_floor_passed'] and preservation <= 1e-8),
            'arithmetic': 'ordinary_F64_diagnostic_on_the_new_registered_design'}


def same_problem_exact_q(hidden, protection, logits, targets, writable, rho, probability_kernel,
                         full_log_probabilities):
    """An F64 reference on exactly the new floor's H/P/Z/S/rho and identity Q."""
    started = time.monotonic()
    probabilities = np.full(len(targets), math.exp(math.log(rho)/len(targets)))
    boundary = probability_kernel.token_probability_boundary(logits, targets, writable, probabilities)
    construction_seconds = time.monotonic()-started
    solved_at = time.monotonic()
    decomposition = probability_kernel.decompose_protected(hidden, protection,
                                                           relative_rank_cutoff=1e-12)
    solved = decomposition.solve(boundary.logit_target)
    solve_seconds = time.monotonic()-solved_at
    update = solved['increment']
    verified_at = time.monotonic()
    measured = assess_design_update(hidden, protection, logits, targets, writable, update, rho,
                                    full_log_probabilities)
    residual = float(np.linalg.norm(hidden@update-boundary.logit_target)/max(1., np.linalg.norm(boundary.logit_target)))
    measured.update(relative_original_logit_boundary_residual=residual,
                    boundary_residual_gate_passed=bool(residual <= 1e-8),
                    same_H_P_Z_S_rho_and_identity_Q_as_floor=True,
                    desired_per_token_probability=float(probabilities[0]),
                    formula='delta_t=logit(rho**(1/T))-[Z[t,y_t]-logsumexp(Z[t,not_y_t])]; other writable shifts are zero',
                    boundary_construction_seconds=construction_seconds,
                    decomposition_and_solve_seconds=solve_seconds,
                    original_coordinate_verification_seconds=time.monotonic()-verified_at,
                    solver={key: value for key, value in solved.items() if key != 'increment'},
                    counts={'probability_boundary_constructions': 1, 'protected_decompositions': 1,
                            'unregularized_reference_solves': 1, 'reference_complete_vocabulary_metrics': 1,
                            'reference_writable_logit_products': 2},
                    actual_model_evaluated=False,
                    strict_boundary_rounding_failure_is_preserved=True)
    return update, boundary.logit_target, measured


def final_integrity(results, source, model, freeze, freeze_sha, digest):
    errors = results.setdefault('integrity_errors', [])
    try:
        results['source_freeze_unchanged'] = freeze_sha is not None and digest(source/'SOURCE_FREEZE.json') == freeze_sha
        if not results['source_freeze_unchanged']:
            errors.append('source freeze changed or was unavailable at startup')
    except BaseException as error:
        results['source_freeze_unchanged'] = False
        errors.append('source freeze recheck: '+repr(error))
    for section, key, base in [('files', 'sources_unchanged', source),
                                ('input_files', 'inputs_unchanged', source),
                                ('model', 'model_files_unchanged', model)]:
        entries = freeze.get(section) if isinstance(freeze, dict) else None
        results[key] = True
        if not isinstance(entries, dict) or not entries:
            results[key] = False
            errors.append(section+': unavailable startup manifest')
            continue
        for name, expected in entries.items():
            try:
                if digest(base/name) != expected:
                    results[key] = False
                    errors.append(section+': bytes changed: '+name)
            except BaseException as error:
                results[key] = False
                errors.append(section+': cannot recheck '+name+': '+repr(error))
    if errors:
        results['complete'] = False
    return not errors
