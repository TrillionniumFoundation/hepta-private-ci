"""Prospective loss/interface qualification. No real-model optimizer update."""
import math
import struct
import time

import torch

from proposal_adam_reference import GRADIENTS, reference_steps
from proposal_numerics import (HEAD_SHAPES, adam_step, batched_logits, clipped_gradients,
    f64_bits, head_blocks, site_tensors, text_loss, words)
from proposal_training import INITIAL_SHA
from proposal_types import CONTEXTS, digest, require


def _raw(value):
    require(value.device.type == 'cpu' and value.dtype in (torch.float32, torch.float64, torch.int64),
            'Declared complete qualification array dtype required')
    dtype = {torch.float32: '<f4', torch.float64: '<f8', torch.int64: '<i8'}[value.dtype]
    return value.detach().contiguous().numpy().astype(dtype, copy=False).tobytes(order='C')


def _save(store, name, value):
    raw = _raw(value)
    require(len(raw) <= 4194304, 'Qualification array exceeds its fixed individual file cap')
    item = store.write('qualification/'+name, raw, 4194304)
    return dict(file=item, shape=list(value.shape), dtype=str(value.dtype),
                byte_order='little', all_original_array_words_retained=True)


def _comparison(left, right, atol, rtol):
    require(left.shape == right.shape and bool(torch.isfinite(left).all())
            and bool(torch.isfinite(right).all()), 'Finite equal-shaped numerical comparison required')
    delta = (left.detach().double()-right.detach().double()).abs()
    allowance = atol+rtol*right.detach().double().abs()
    return dict(passed=bool((delta <= allowance).all()), elements=left.numel(),
        max_absolute_error_f64_bits=f64_bits(delta.max()),
        max_tolerance_ratio_f64_bits=f64_bits((delta/allowance).max()), atol=atol, rtol=rtol)


def _serialized_rows(value):
    rows = []
    for tokens in value.detach().argmax(dim=-1).tolist():
        stop = tokens.index(256) if 256 in tokens else 64
        rows.append(bytes(tokens[:stop]))
    return tuple(rows)


def _formula_fixture(store):
    logits = torch.zeros((38, 64, 257), dtype=torch.float64, requires_grad=True)
    targets = torch.full((38, 64), 256, dtype=torch.int64)
    targets[:, 0] = 65
    lengths = torch.full((38,), 2, dtype=torch.int64)
    loss = text_loss(logits, targets, lengths)
    gradient, = torch.autograd.grad(loss, (logits,))
    sigmoid = 1/(1+math.exp(-1))
    expected = (math.log(257)+math.log1p(math.exp(1)),
        (1/(2*257)+sigmoid)/38, ((1/257-1)/2-sigmoid)/38, (1/257-1)/(2*38))
    actual = (float(loss.detach()), float(gradient[0, 0, 256]),
              float(gradient[0, 0, 65]), float(gradient[0, 1, 256]))
    delta = tuple(abs(left-right) for left, right in zip(actual, expected))
    padded_zero = bool((gradient[:, 2:, :] == 0).all())
    row = dict(schema='natural-proposal-loss-analytic-fixture-v1', passed=max(delta) <= 2e-14 and padded_zero,
        actual_f64_bits=[f64_bits(x) for x in actual], expected_f64_bits=[f64_bits(x) for x in expected],
        absolute_errors=[f64_bits(x) for x in delta], absolute_tolerance=2e-14,
        padded_gradients_exact_zero=padded_zero, full_gradient_sha256=digest(_raw(gradient)),
        full_fixture_gradient_retained=False, zero_logit_inputs_and_analytic_fixture_reconstructable=True)
    store.json('qualification/loss_formula.json', row, 16384)
    return row


def _directions():
    width, total = 263168, 279616
    for index in (0, 4111, 263233, 263424):
        value = torch.zeros(total, dtype=torch.float64)
        value[index] = 1
        yield value, dict(kind='coordinate', flat_index=index)
    indices = torch.arange(total, dtype=torch.int64)
    for number in range(4):
        support = indices < width if number < 2 else indices >= width if number == 2 else indices >= 0
        pattern = ((indices*(2*number+1)+number) % 17) < 8
        value = torch.where(pattern, torch.tensor(1.0, dtype=torch.float64),
                            torch.tensor(-1.0, dtype=torch.float64))
        value[~support] = 0
        normalizer = math.sqrt(int(support.sum()))
        value = value/normalizer
        yield value, dict(kind='periodic_sign', support='weight' if number < 2 else 'bias' if number == 2 else 'both',
            multiplier=2*number+1, offset=number, modulus=17, positive_residues=list(range(8)),
            normalization_f64_bits=f64_bits(normalizer))


def _finite_differences(store, parameters64, gradients64, inputs, targets, lengths):
    flat = torch.cat([p.detach().reshape(-1) for p in parameters64])
    gradient = torch.cat([g.detach().reshape(-1) for g in gradients64])
    baseline = batched_logits(parameters64[0], parameters64[1], inputs).detach()
    first_target = baseline[:, 0, :].gather(1, targets[:, :1]).squeeze(1)
    baseline_branch = (1+baseline[:, 0, 256]-first_target) > 20
    rows, objective_count = [], 0
    for number, (direction, recipe) in enumerate(_directions()):
        store.check()
        objects = []
        derivative = float(torch.dot(gradient, direction))
        for h in (2.0**-10, 2.0**-11):
            for sign in (-1, 1):
                perturbed = flat+sign*h*direction
                weight = perturbed[:263168].reshape(HEAD_SHAPES[0])
                bias = perturbed[263168:].reshape(HEAD_SHAPES[1])
                logits = batched_logits(weight, bias, inputs)
                objective = float(text_loss(logits, targets, lengths).detach())
                target_logit = logits[:, 0, :].gather(1, targets[:, :1]).squeeze(1)
                margin = 1+logits[:, 0, 256]-target_logit
                branch_same = bool(torch.equal(margin > 20, baseline_branch))
                item = dict(direction=number, sign=sign, h_f64_bits=f64_bits(h),
                    objective_f64_bits=f64_bits(objective), recipe=recipe,
                    direction_f64_sha256=digest(_raw(direction)),
                    perturbed_parameters_f64_sha256=digest(_raw(perturbed)),
                    full_perturbed_parameter_words_duplicated=False,
                    softplus_threshold_branch_equal=branch_same,
                    softplus_margin_min_f64_bits=f64_bits(margin.min()),
                    softplus_margin_max_f64_bits=f64_bits(margin.max()))
                store.json('qualification/fd_%02d_objective_%02d.json' % (number, len(objects)), item, 16384)
                objects.append((objective, branch_same))
                objective_count += 1
        coarse = (objects[1][0]-objects[0][0])/(2*2.0**-10)
        fine = (objects[3][0]-objects[2][0])/(2*2.0**-11)
        richardson = (4*fine-coarse)/3
        error = abs(richardson-derivative)
        tolerance = 5e-7*(1+abs(richardson)+abs(derivative))
        row = dict(direction=number, recipe=recipe, direction_f64_sha256=digest(_raw(direction)),
            autograd_dot_f64_bits=f64_bits(derivative), central_h_f64_bits=f64_bits(coarse),
            central_h2_f64_bits=f64_bits(fine), richardson_f64_bits=f64_bits(richardson),
            absolute_error_f64_bits=f64_bits(error), tolerance_f64_bits=f64_bits(tolerance),
            softplus_threshold_branch_equal=all(item[1] for item in objects),
            passed=error <= tolerance and all(item[1] for item in objects))
        store.json('qualification/fd_%02d.json' % number, row, 16384)
        rows.append(row)
    require(len(rows) == 8 and objective_count == 32, 'All fixed FD directions and objectives required')
    return rows


def _adam_fixture(store):
    parameters = tuple(torch.zeros(shape, dtype=torch.float32) for shape in HEAD_SHAPES)
    parameters[0].view(-1)[0], parameters[1][0] = 3.99, -3.99
    moments = (tuple(torch.zeros_like(p) for p in parameters), tuple(torch.zeros_like(p) for p in parameters))
    rows = []
    for step, (raw_values, expected) in enumerate(zip(GRADIENTS, reference_steps()), 1):
        gradients = tuple(torch.zeros_like(p) for p in parameters)
        gradients[0].view(-1)[0], gradients[1][0] = raw_values
        clipped, norm, scale, scale32 = clipped_gradients(gradients)
        moments, operations = adam_step(parameters, clipped, moments, step)
        comparisons = []
        for kind, tensors, wanted in (('parameter', parameters, expected['parameters']),
                                     ('m', moments[0], expected['first']), ('v', moments[1], expected['second'])):
            for block, (tensor, scalar) in enumerate(zip(tensors, wanted)):
                body = bytearray(tensor.numel()*4)
                struct.pack_into('<f', body, 0, scalar)
                actual = words(tensor)
                comparisons.append(dict(kind=kind, block=block, complete_words_equal=actual == bytes(body),
                    actual_sha256=digest(actual), expected_sha256=digest(bytes(body)),
                    active_f32_le=actual[:4].hex(), expected_active_f32_le=bytes(body[:4]).hex(),
                    full_array_reconstructable_from_active_coordinate_and_positive_zero=True))
        row = dict(step=step, passed=all(c['complete_words_equal'] for c in comparisons),
            comparisons=comparisons, clip_norm_f64_bits=f64_bits(norm),
            clip_scale_f64_bits=f64_bits(scale), clip_scale_f32_le=scale32,
            reference_clip_scale_f32_le=struct.pack('<f', expected['scale']).hex(),
            original_actual_model_parameters_used=False, operations=operations)
        row['passed'] = row['passed'] and scale32 == row['reference_clip_scale_f32_le']
        store.json('qualification/adam_arithmetic_%02d.json' % step, row, 16384)
        rows.append(row)
    return rows


def qualify_loss(model, sites, labels, store, *, prefix='qualification'):
    require(prefix == 'qualification', 'Fixed non-training qualification namespace')
    started, original = time.monotonic(), model.checkpoint()[0]
    require(digest(original) == sites.checkpoint_sha256 == INITIAL_SHA, 'Exact initial model and site identity')
    parameters = head_blocks(model)
    inputs32, targets, lengths = site_tensors(sites, labels, contexts=CONTEXTS[:2])
    inputs64, targets64, lengths64 = site_tensors(sites, labels, dtype=torch.float64, contexts=CONTEXTS[:2])
    require(torch.equal(targets, targets64) and torch.equal(lengths, lengths64), 'Same fixed labels in both dtypes')
    arrays = dict(inputs32=_save(store, 'head_inputs.f32le', inputs32),
        inputs64=_save(store, 'head_inputs.f64le', inputs64),
        targets=_save(store, 'token_targets.i64le', targets), lengths=_save(store, 'token_lengths.i64le', lengths))
    originals, provenance = [], []
    try:
        with torch.no_grad():
            for site in sites.sites[:38]:
                h = torch.tensor(struct.unpack('<16f', site.state_f32), dtype=torch.float32)
                value = model.head(h, 0, site.sign)
                originals.append(value)
                actual = digest(words(value))
                provenance.append(dict(context_index=site.context_index, node_index=site.node_index,
                    sign=site.sign, expected=site.original_head_sha256, actual=actual,
                    passed=actual == site.original_head_sha256))
    except BaseException as error:
        partial = _save(store, 'scalar_logits_partial.f32le', torch.stack(originals)) if originals else None
        store.json('qualification/SCALAR_FAILURE.json', dict(completed_rows=len(originals),
            partial=partial, provenance=provenance, error_type=type(error).__name__,
            full_original_exception_retained_by_worker=True), 32768)
        raise
    scalar = torch.stack(originals)
    arrays['scalar_logits32'] = _save(store, 'scalar_logits.f32le', scalar)
    batched = batched_logits(parameters[0], parameters[1], inputs32)
    arrays['batched_logits32'] = _save(store, 'batched_logits.f32le', batched)
    scalar_test = _comparison(batched, scalar, 2e-5, 2e-5)
    raw_scalar, raw_batched = _serialized_rows(scalar), _serialized_rows(batched)
    scalar_test.update(rows=38, all_serialized_text_bytes_equal=raw_scalar == raw_batched,
        original_serialized_hex=[raw.hex() for raw in raw_scalar],
        batched_serialized_hex=[raw.hex() for raw in raw_batched], original_site_provenance=provenance)
    scalar_test['passed'] = scalar_test['passed'] and raw_scalar == raw_batched and all(p['passed'] for p in provenance)
    store.json('qualification/scalar_batched.json', scalar_test, 32768)
    loss32 = text_loss(batched, targets, lengths)
    gradient32 = tuple(torch.autograd.grad(loss32, parameters, create_graph=False))
    flat32 = torch.cat([g.detach().reshape(-1) for g in gradient32])
    arrays['gradient32'] = _save(store, 'head_gradient.f32le', flat32)
    parameters64 = tuple(p.detach().double().requires_grad_(True) for p in parameters)
    loss64 = text_loss(batched_logits(parameters64[0], parameters64[1], inputs64), targets, lengths)
    gradient64 = tuple(torch.autograd.grad(loss64, parameters64, create_graph=False))
    flat64 = torch.cat([g.detach().reshape(-1) for g in gradient64])
    arrays['gradient64'] = _save(store, 'head_gradient.f64le', flat64)
    mixed = dict(loss=_comparison(loss32, loss64, 2e-5, 2e-4),
        gradient=_comparison(flat32, flat64, 2e-5, 2e-4),
        loss32_f64_bits=f64_bits(loss32.detach()), loss64_f64_bits=f64_bits(loss64.detach()),
        declared_dtype_comparison_not_derivative_of_discrete_outputs=True)
    mixed['passed'] = mixed['loss']['passed'] and mixed['gradient']['passed']
    store.json('qualification/f32_f64.json', mixed, 16384)
    formula = _formula_fixture(store)
    differences = _finite_differences(store, parameters64, gradient64, inputs64, targets, lengths)
    adam = _adam_fixture(store)
    require(model.checkpoint()[0] == original, 'Qualification changed real-model parameter words')
    result = dict(schema='natural-proposal-loss-qualification-v1', passed=all(
        row['passed'] for row in (scalar_test, mixed, formula, *differences, *adam)),
        initial_checkpoint_sha256=INITIAL_SHA, context_indices=[8, 9], sites=38,
        arrays=arrays, scalar_batched=scalar_test, f32_f64=mixed, formula=formula,
        fd_directions=8, fd_objectives=32, finite_differences=differences,
        synthetic_adam_steps=6, synthetic_adam=adam, real_model_parameter_updates=0,
        actual_model_words_before_after_equal=True, training_32_step_trajectory_executed=False,
        phase_VJP_requalification_claimed=False, original_scalar_head_calls=38,
        full_F64_intermediate_logits_retained=False, wall_seconds=time.monotonic()-started)
    store.json('qualification/RESULT.json', result, 131072)
    require(result['passed'], 'Fixed new-loss qualification failed; retain original results and do not train')
    return result
