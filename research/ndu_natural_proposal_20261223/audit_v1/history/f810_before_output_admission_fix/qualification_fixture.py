"""Create-only stdlib qualification records; all neural observations are mock.

The fixture exercises complete byte/schema/FD/Adam auditing. Its constant
objective and zero gradient are declared synthetic observations, not derivatives
of the retained logits and not evidence about the actual neural loss or model.
No checker, Torch, NumPy, real bank, checkpoint, or outcome is imported/read.
"""
from fractions import Fraction
import hashlib
import json
import math
import os
from pathlib import Path
import struct
import types

HEADS = (('base.head0_w', (16448, 16)), ('base.head0_b', (16448,)))
TOTAL = 279616
WIDTH = 263168
REFERENCE_SHA = '9d5203ff379df1ab9c9f56dbd422726e60fc0af8c068a361c195efc1231bb4cd'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def f32(value):
    value = struct.unpack('<f', struct.pack('<f', float(value)))[0]
    if not math.isfinite(value):
        raise ValueError('Finite synthetic F32 value required')
    return value


def bits(value):
    if not math.isfinite(value):
        raise ValueError('Finite synthetic F64 value required')
    return struct.pack('>d', float(value)).hex()


def word(value):
    return struct.pack('<f', f32(value))


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'),
                       allow_nan=False)+'\n').encode('ascii')


class FixtureBundle:
    """Only the bounded read/files/json interface used by the independent reader."""
    def __init__(self, root):
        self.root, self.files = Path(root).absolute(), {}
        if self.root.resolve() != self.root or not self.root.parent.is_dir():
            raise ValueError('Fresh fixture under an existing canonical parent required')
        self.root.mkdir(mode=0o700, exist_ok=False)

    def write(self, name, raw):
        if (type(raw) is not bytes or not 0 < len(raw) <= 4194304
                or type(name) is not str or not name.isascii() or name.startswith('/')
                or any(part in ('', '.', '..') for part in name.split('/'))
                or name in self.files):
            raise ValueError('Fresh bounded synthetic artifact required')
        path = self.root/name
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, 'wb') as stream:
            if stream.write(raw) != len(raw):
                raise OSError('Short synthetic artifact write; prefix retained')
            stream.flush()
            os.fsync(stream.fileno())
        item = dict(name=name, bytes=len(raw), sha256=sha(raw))
        self.files[name] = item
        return dict(item)

    def save_json(self, name, value):
        return self.write(name, canonical(value))

    def read(self, name, cap=4194304):
        row = self.files[name]
        path = self.root/name
        if path.resolve() != path or row['bytes'] > cap:
            raise ValueError('Bounded regular synthetic original required')
        raw = path.read_bytes()
        if len(raw) != row['bytes'] or sha(raw) != row['sha256']:
            raise ValueError('Synthetic artifact original identity changed')
        return raw

    def json(self, name, cap=4194304):
        return json.loads(self.read(name, cap))


def array(bundle, name, dtype, shape, raw):
    return dict(file=bundle.write('qualification/'+name, raw), shape=list(shape), dtype=dtype,
                byte_order='little', all_original_array_words_retained=True)


def equal_comparison(count, atol, rtol):
    return dict(passed=True, elements=count, max_absolute_error_f64_bits=bits(0.0),
                max_tolerance_ratio_f64_bits=bits(0.0), atol=atol, rtol=rtol)


def make_sites(scalar_row):
    sites = []
    schedule = [(0, 0), (0, -1), (0, 1)]
    schedule += [(node, sign) for node in range(1, 9) for sign in (-1, 1)]
    for context in range(8, 16):
        for node, sign in schedule:
            state = tuple(f32((context-11)/32+((node+1)*j % 7)/128) for j in range(16))
            sites.append(dict(context_index=context, node_index=node, sign=sign,
                state_f32_hex=struct.pack('<16f', *state).hex(), original_head_sha256=sha(scalar_row)))
    return dict(sites=dict(sites=sites), labels=tuple(bytes([65+i]) for i in range(8)))


def input_arrays(bundle, site):
    inputs32, inputs64, targets, lengths = [], [], [], []
    for index, row in enumerate(site['sites']['sites'][:38]):
        hidden = struct.unpack('<16f', bytes.fromhex(row['state_f32_hex']))
        for j, h in enumerate(hidden):
            sign = row['sign']
            inputs32.append(h if sign == 0 else f32(math.tanh(f32(h+sign*f32((2*j-15)/240)))))
            inputs64.append(h if sign == 0 else math.tanh(h+sign*((2*j-15)/240)))
        label = site['labels'][index//19]
        targets.extend(list(label)+[256]*(64-len(label)))
        lengths.append(len(label)+1)
    return dict(
        inputs32=array(bundle, 'head_inputs.f32le', 'torch.float32', (38, 16),
                       struct.pack('<608f', *inputs32)),
        inputs64=array(bundle, 'head_inputs.f64le', 'torch.float64', (38, 16),
                       struct.pack('<608d', *inputs64)),
        targets=array(bundle, 'token_targets.i64le', 'torch.int64', (38, 64),
                      struct.pack('<2432q', *targets)),
        lengths=array(bundle, 'token_lengths.i64le', 'torch.int64', (38,),
                      struct.pack('<38q', *lengths)))


def scalar_case(bundle, site, scalar_row):
    original = []
    for row in site['sites']['sites'][:38]:
        original.append(dict(context_index=row['context_index'], node_index=row['node_index'],
            sign=row['sign'], expected=row['original_head_sha256'], actual=sha(scalar_row), passed=True))
    result = dict(equal_comparison(38*64*257, 2e-5, 2e-5), rows=38,
        all_serialized_text_bytes_equal=True, original_serialized_hex=['']*38,
        batched_serialized_hex=['']*38, original_site_provenance=original)
    bundle.save_json('qualification/scalar_batched.json', result)
    return result


def dtype_case(bundle):
    result = dict(loss=equal_comparison(1, 2e-5, 2e-4),
        gradient=equal_comparison(TOTAL, 2e-5, 2e-4),
        loss32_f64_bits=bits(1.0), loss64_f64_bits=bits(1.0),
        declared_dtype_comparison_not_derivative_of_discrete_outputs=True, passed=True)
    bundle.save_json('qualification/f32_f64.json', result)
    return result


def formula_case(bundle):
    sigmoid = 1/(1+math.exp(-1))
    expected = (math.log(257)+math.log1p(math.exp(1)), (1/(2*257)+sigmoid)/38,
                ((1/257-1)/2-sigmoid)/38, (1/257-1)/(2*38))
    gradient = [0.0]*(64*257)
    for position in (0, 1):
        for token in range(257):
            gradient[257*position+token] = 1/(2*257*38)
    gradient[256], gradient[65], gradient[257+256] = expected[1:]
    gradient_raw = struct.pack('<16448d', *gradient)*38
    result = dict(schema='natural-proposal-loss-analytic-fixture-v1', passed=True,
        actual_f64_bits=[bits(x) for x in expected], expected_f64_bits=[bits(x) for x in expected],
        absolute_errors=[bits(0.0)]*4, absolute_tolerance=2e-14,
        padded_gradients_exact_zero=True, full_gradient_sha256=sha(gradient_raw),
        full_fixture_gradient_retained=False, zero_logit_inputs_and_analytic_fixture_reconstructable=True)
    bundle.save_json('qualification/loss_formula.json', result)
    return result


def directions():
    for index in (0, 4111, 263233, 263424):
        yield [1.0 if i == index else 0.0 for i in range(TOTAL)], dict(kind='coordinate', flat_index=index)
    for k in range(4):
        count = WIDTH if k < 2 else TOTAL-WIDTH if k == 2 else TOTAL
        normalizer = math.sqrt(count)
        vector = [(1.0 if ((i*(2*k+1)+k) % 17) < 8 else -1.0)/normalizer
                  if (i < WIDTH if k < 2 else i >= WIDTH if k == 2 else True) else 0.0
                  for i in range(TOTAL)]
        yield vector, dict(kind='periodic_sign', support='weight' if k < 2 else 'bias' if k == 2 else 'both',
            multiplier=2*k+1, offset=k, modulus=17, positive_residues=list(range(8)),
            normalization_f64_bits=bits(normalizer))


def fd_cases(bundle, initial):
    raw = b''.join(initial['parts'][name] for name, _ in HEADS)
    parameters = tuple(row[0] for row in struct.iter_unpack('<f', raw))
    rows = []
    for number, (vector, recipe) in enumerate(directions()):
        direction_sha = sha(struct.pack('<%dd' % TOTAL, *vector))
        for ordinal, (h, sign) in enumerate(((2.0**-10, -1), (2.0**-10, 1),
                                             (2.0**-11, -1), (2.0**-11, 1))):
            hasher = hashlib.sha256()
            for p, d in zip(parameters, vector):
                hasher.update(struct.pack('<d', p+sign*h*d))
            observation = dict(direction=number, sign=sign, h_f64_bits=bits(h),
                objective_f64_bits=bits(1.0), recipe=recipe, direction_f64_sha256=direction_sha,
                perturbed_parameters_f64_sha256=hasher.hexdigest(),
                full_perturbed_parameter_words_duplicated=False, softplus_threshold_branch_equal=True,
                softplus_margin_min_f64_bits=bits(1.0), softplus_margin_max_f64_bits=bits(1.0))
            bundle.save_json('qualification/fd_%02d_objective_%02d.json' % (number, ordinal), observation)
        row = dict(direction=number, recipe=recipe, direction_f64_sha256=direction_sha,
            autograd_dot_f64_bits=bits(0.0), central_h_f64_bits=bits(0.0),
            central_h2_f64_bits=bits(0.0), richardson_f64_bits=bits(0.0),
            absolute_error_f64_bits=bits(0.0), tolerance_f64_bits=bits(5e-7),
            softplus_threshold_branch_equal=True, passed=True)
        bundle.save_json('qualification/fd_%02d.json' % number, row)
        rows.append(row)
    return rows


def load_reference():
    path = Path(__file__).resolve().parent.parent/'proposal_adam_reference.py'
    raw = path.read_bytes()
    if sha(raw) != REFERENCE_SHA:
        raise ValueError('Exact independent stdlib Adam reference required')
    module = types.ModuleType('_proposal_fixture_stdlib_adam')
    exec(compile(raw, str(path), 'exec'), module.__dict__)
    return module


def adam_constants(step):
    exact = dict(beta1=Fraction(9, 10), beta2=Fraction(999, 1000),
        one_minus_beta1=Fraction(1, 10), one_minus_beta2=Fraction(1, 1000),
        correction1=1-Fraction(9, 10)**step, correction2=1-Fraction(999, 1000)**step,
        learning_rate=Fraction(1, 32), epsilon=Fraction(1, 100000000))
    return {name+'_f32_le':word(float(value)).hex() for name, value in exact.items()}


def adam_cases(bundle):
    rows = []
    for result in load_reference().reference_steps():
        step = result['step']
        comparisons = []
        for kind, values in (('parameter', result['parameters']), ('m', result['first']), ('v', result['second'])):
            for block, (value, (_, shape)) in enumerate(zip(values, HEADS)):
                raw = word(value)+bytes(4*(math.prod(shape)-1))
                comparisons.append(dict(kind=kind, block=block, complete_words_equal=True,
                    actual_sha256=sha(raw), expected_sha256=sha(raw), active_f32_le=raw[:4].hex(),
                    expected_active_f32_le=raw[:4].hex(),
                    full_array_reconstructable_from_active_coordinate_and_positive_zero=True))
        operations = dict(adam_constants(step), step=step, projected_coordinates=list(result['projected']),
            moment_reset=False, fused_add_multiply_or_torch_optimizer_used=False)
        row = dict(step=step, passed=True, comparisons=comparisons,
            clip_norm_f64_bits=bits(result['norm']), clip_scale_f64_bits=bits(1/max(1.0, result['norm'])),
            clip_scale_f32_le=word(result['scale']).hex(), reference_clip_scale_f32_le=word(result['scale']).hex(),
            original_actual_model_parameters_used=False, operations=operations)
        bundle.save_json('qualification/adam_arithmetic_%02d.json' % step, row)
        rows.append(row)
    return rows


def build_fixture(root):
    """Return (bundle, site, initial, reported), without invoking any checker.

    Caller freezes this fixture with its qualifier before the first execution.
    All prior files and partially written originals remain on any exception.
    """
    bundle = FixtureBundle(root)
    scope = dict(schema='natural-proposal-independent-reader-mock-fixture-v1',
        synthetic_only=True, real_bank_or_results_read=False, ML_imported=False,
        neural_loss_or_gradient_computed=False, optimizer_on_real_parameters=False,
        mock_constant_FD_objective=1.0, mock_complete_head_gradient=0.0,
        scalar_head_observations='Synthetic constant-EOS rows; no producer execution',
        scientific_derivative_qualification_claimed=False,
        purpose='Original byte/schema/arithmetic and mutation-rejection reader interface only')
    bundle.save_json('FIXTURE_SCOPE.json', scope)
    scalar_row = b''.join(bytes(256*4)+word(0.5) for _ in range(64))
    initial = dict(descriptor=dict(sha256=sha(bytes(4*WIDTH)+scalar_row)),
                   parts={HEADS[0][0]:bytes(4*WIDTH), HEADS[1][0]:scalar_row})
    site = make_sites(scalar_row)
    arrays = input_arrays(bundle, site)
    logits = scalar_row*38
    arrays.update(
        scalar_logits32=array(bundle, 'scalar_logits.f32le', 'torch.float32', (38, 64, 257), logits),
        batched_logits32=array(bundle, 'batched_logits.f32le', 'torch.float32', (38, 64, 257), logits),
        gradient32=array(bundle, 'head_gradient.f32le', 'torch.float32', (TOTAL,), bytes(4*TOTAL)),
        gradient64=array(bundle, 'head_gradient.f64le', 'torch.float64', (TOTAL,), bytes(8*TOTAL)))
    result = dict(schema='natural-proposal-loss-qualification-v1', passed=True,
        initial_checkpoint_sha256=initial['descriptor']['sha256'], context_indices=[8, 9], sites=38,
        arrays=arrays, scalar_batched=scalar_case(bundle, site, scalar_row),
        f32_f64=dtype_case(bundle), formula=formula_case(bundle),
        fd_directions=8, fd_objectives=32, finite_differences=fd_cases(bundle, initial),
        synthetic_adam_steps=6, synthetic_adam=adam_cases(bundle), real_model_parameter_updates=0,
        actual_model_words_before_after_equal=True, training_32_step_trajectory_executed=False,
        phase_VJP_requalification_claimed=False, original_scalar_head_calls=38,
        full_F64_intermediate_logits_retained=False, wall_seconds=0.0)
    bundle.save_json('qualification/RESULT.json', result)
    return bundle, site, initial, result
