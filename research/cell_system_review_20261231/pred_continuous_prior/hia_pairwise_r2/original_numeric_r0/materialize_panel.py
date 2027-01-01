"""Frozen finite numeric panel: exact-RNE oracle first, no HIA imports.

This script is authored only. Preparing the panel executes independent host
arithmetic and needs its own explicit bounded preparation record. Its prefix
states are oracle-generated numerical inputs, not native observation history.
"""
import hashlib
import importlib.util
import json
from pathlib import Path
import struct

import exact_binary64_oracle as oracle

CORE_SOURCE_SHA = 'a43572787cc9d2d1830befbf4603941106e6ce673c6b0947a40eaa91d711a510'
CORE_CANONICAL_SHA = 'd71b8c398542838e644249282be1e51c214ea1b2d39def5912d8b59351458e44'
ELF_SHA = 'ae8bb3b9e9fb3597aeb64a5063799e50e4d8ca1f030a19a0b942422d9d81d7c1'
MODEL_BYTES, STATE_BYTES, CONTROL_BYTES = 1712, 17584, 128
GENERATION = 7
RULES = {
    'RULE_uniform_upper_n33.json': 'b675c739c9b95aebdd95a0c9de1eb70aadb0e6a4d616154942ebcd5ca92ab5b1',
    'RULE_uniform_lower_n33.json': '961d9cce0831c2d17d35d167fc96a93769e598daf0059d1cb741a4aa4089a6d1',
    'RULE_p21_upper_n33.json': 'c700ae71af7494640e8e9f1d7c6169bdb28c53a1fcaab4f1d8aa4be62d749e37',
    'RULE_h13_lower_n33.json': 'd5406372beef07c409e8a812022ea1a86576eb9bc33514f8dfc04e9856dc6b84',
    'RULE_symmetric22_upper_n33.json': 'ef7e470140940fdf76528cfa003a4609c7712d7b6c3d84c87cd54c41928fd52c',
    'RULE_symmetric22_lower_n33.json': '93fe40f7b2a12b3fce59cb38a3216e91ac5bbfc38012cc9a07c920f3270ccfa9',
}
PAIRS = (
    ('uniform', 'RULE_uniform_upper_n33.json', 'RULE_uniform_lower_n33.json'),
    ('p21_h13', 'RULE_p21_upper_n33.json', 'RULE_h13_lower_n33.json'),
    ('symmetric22', 'RULE_symmetric22_upper_n33.json', 'RULE_symmetric22_lower_n33.json'),
)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def word(data, offset):
    return struct.unpack_from('<Q', data, offset)[0]


def replace_word(data, offset, value):
    result = bytearray(data)
    struct.pack_into('<Q', result, offset, value)
    return bytes(result)


def nonce(label):
    return hashlib.sha256(b'hepta.gaussian.numeric-r0.synthetic-nonce\0' + label.encode('ascii')).digest()


def control(model, cursor, observation, sequence, label, *, seed=False):
    result = bytearray(CONTROL_BYTES)
    result[:8] = b'GPOBSR00'
    struct.pack_into('<QQQQQ', result, 8, 1, cursor, observation, GENERATION, sequence)
    result[48:80] = model[32:64]
    result[80:112] = bytes(32) if seed else nonce(label)
    return bytes(result)


def frame(model, ctl, cursor, history, sequence, masses, evidence, forecast, prior_sum):
    oracle.need(len(masses) == 2178, 'full frame mass extent')
    result = bytearray(STATE_BYTES)
    result[:8] = b'GPSTATR0'
    struct.pack_into('<QQQ', result, 8, 1, cursor, 64)
    result[32:64] = model[32:64]
    struct.pack_into('<QQQ', result, 64, history, word(ctl, 32), sequence)
    result[88:120] = ctl[80:112]
    struct.pack_into('<QQQQQ', result, 120, 1, evidence, forecast, prior_sum, 0)
    for i, value in enumerate(masses):
        struct.pack_into('<Q', result, 160 + 8 * i, value)
    return bytes(result)


def initial_output():
    return replace_word(bytes([0xA5]) * STATE_BYTES, 120, 1)


def model_arrays(model):
    oracle.need(len(model) == MODEL_BYTES, 'model byte extent')
    arrays = tuple([word(model, start + 8 * i) for i in range(33)]
                   for start in (128, 392, 656, 920, 1184, 1448))
    for positive, complement in ((arrays[0], arrays[1]), (arrays[2], arrays[3])):
        oracle.need(all(oracle.add(oracle.ONE, x ^ oracle.SIGN) == y
                        for x, y in zip(positive, complement)), 'literal complement rounding')
    return arrays


def state_masses(state):
    return [word(state, 160 + 8 * i) for i in range(2178)]


def advance_frame(model, arrays, state, ctl):
    cursor, observation = word(state, 16), word(ctl, 24)
    masses, evidence, forecast = oracle.advance_arrays(arrays, state_masses(state), cursor, observation)
    return frame(model, ctl, cursor + 1, word(state, 64) | (observation << cursor),
                 word(state, 80) + 1, masses, evidence, forecast, word(state, 144))


class Files:
    def __init__(self, root):
        self.root = Path(root)
        oracle.need(not self.root.exists(), 'create-only materialized panel')
        self.root.mkdir(mode=0o700, parents=False)
        self.rows = []
        self.total = 0

    def write(self, relative, data):
        oracle.need(type(data) is bytes and self.total + len(data) <= 16 * 1024 * 1024,
                    '16 MiB materialized file bound')
        path = self.root / relative
        path.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
        with path.open('xb') as output:
            output.write(data)
        row = dict(path=relative, bytes=len(data), sha256=sha(data))
        self.rows.append(row)
        self.total += len(data)
        return row

    def json(self, relative, value):
        return self.write(relative, (json.dumps(value, sort_keys=True, indent=2) + '\n').encode())


def scalar_cases():
    maximum = 0x7FEFFFFFFFFFFFFF
    specifications = (
        ('one_by_two', oracle.ONE, 0x4000000000000000),
        ('one_by_three', oracle.ONE, 0x4008000000000000),
        ('one_by_one', oracle.ONE, oracle.ONE),
        ('min_normal_by_one', oracle.MIN_NORMAL, oracle.ONE),
        ('min_normal_rounding_tie', 0x001FFFFFFFFFFFFF, 0x4000000000000000),
        ('one_ulp_below_normal_tie', 0x001FFFFFFFFFFFFE, 0x4000000000000000),
        ('min_normal_by_two_rejected', oracle.MIN_NORMAL, 0x4000000000000000),
        ('maximum_by_one', maximum, oracle.ONE),
        ('overflow_nextdown_denominator', maximum, 0x3FEFFFFFFFFFFFFF),
        ('overflow_small_denominator', maximum, oracle.MIN_NORMAL),
        ('zero_numerator', 0, oracle.ONE),
        ('zero_denominator', oracle.ONE, 0),
        ('negative_numerator', oracle.SIGN | oracle.ONE, oracle.ONE),
        ('infinity_numerator', oracle.INFINITY, oracle.ONE),
        ('nan_denominator', oracle.ONE, 0x7FF8000000000001),
        ('subnormal_numerator', 1, oracle.ONE),
    )
    return [dict(id=name, function='gp_div_normal', arguments_decimal=[str(a), str(b)],
                 arguments_bits_hex=[format(a, '016x'), format(b, '016x')],
                 expected_values_decimal=[str(oracle.divide_normal(a, b))],
                 qualification_scope='Core VM scalar only; not an ELF export')
            for name, a, b in specifications]


def materialize(rules_directory, pack_module, output_directory):
    """Prepare all expectations before any HIA verifier, VM or loader call."""
    rules_directory = Path(rules_directory)
    originals = {}
    for name, expected in RULES.items():
        raw = (rules_directory / name).read_bytes()
        oracle.need(sha(raw) == expected, 'original Gaussian rule bytes changed')
        originals[name] = raw
    files = Files(output_directory)
    models, arrays, seeds, model_metadata = {}, {}, {}, {}
    for label, p_name, h_name in PAIRS:
        model, metadata = pack_module.pack_model(originals[p_name], originals[h_name])
        oracle.need(len(model) == MODEL_BYTES and metadata['core_source_sha256'] == CORE_SOURCE_SHA,
                    'original R2 packer identity')
        models[label], arrays[label], model_metadata[label] = model, model_arrays(model), metadata
        masses, prior_sum = oracle.seed_arrays(arrays[label])
        ctl = control(model, 0, 2, 0, 'seed_' + label, seed=True)
        seeds[label] = frame(model, ctl, 0, 0, 0, masses, oracle.ONE, oracle.HALF, prior_sum)
        files.write('models/' + label + '.bin', model)
    uniform = models['uniform']
    prefixes = [seeds['uniform']]
    files.write('oracle_prefix/frame_00.bin', prefixes[0])
    for cursor in range(64):
        state = prefixes[-1]
        ctl = control(uniform, cursor, 0, cursor, 'oracle-zero-prefix-' + str(cursor))
        state = advance_frame(uniform, arrays['uniform'], state, ctl)
        prefixes.append(state)
        files.write('oracle_prefix/frame_' + format(cursor + 1, '02d') + '.bin', state)

    cases = []

    def append_case(identifier, function, arguments, expected_code, expected_output, category):
        kinds = ['readbuf'] * (len(arguments) - 1) + ['mutbuf']
        oracle.need(function in ('gp_seed', 'gp_step') and
                    len(arguments) == (3 if function == 'gp_seed' else 4), 'ABI arity')
        argument_rows = []
        for i, (kind, initial) in enumerate(zip(kinds, arguments)):
            row = files.write('cases/' + identifier + '/input_' + str(i) + '.bin', initial)
            argument_rows.append(dict(argument=i, kind=kind, file=row))
        output_row = files.write('cases/' + identifier + '/expected_output.bin', expected_output)
        expected_buffers = []
        for i, row in enumerate(argument_rows):
            expected = output_row if i == len(arguments) - 1 else row['file']
            expected_buffers.append(dict(argument=i, kind=row['kind'], file=expected))
        cases.append(dict(id=identifier, function=function, arguments=argument_rows,
                          expected_return=expected_code, expected_buffers=expected_buffers,
                          category=category, initial_output_marker=word(arguments[-1], 120),
                          original_business_owner_or_observation=False))

    for label, _p, _h in PAIRS:
        model = models[label]
        ctl = control(model, 0, 2, 0, 'seed_' + label, seed=True)
        append_case('seed_' + label, 'gp_seed', [model, ctl, initial_output()], 0,
                    seeds[label], 'positive_seed')
    for identifier, cursor, observation in (
            ('first_minus_no_hazard', 0, 0),
            ('after_one_plus_with_hazard', 1, 1),
            ('oracle_prefix63_plus_to64', 63, 1)):
        state = prefixes[cursor]
        ctl = control(uniform, cursor, observation, cursor, identifier)
        expected = advance_frame(uniform, arrays['uniform'], state, ctl)
        append_case(identifier, 'gp_step', [uniform, state, ctl, initial_output()], 0,
                    expected, 'positive_step')

    seed_ctl = control(uniform, 0, 2, 0, 'seed_rejection', seed=True)
    bad_model = b'BADMODEL' + uniform[8:]
    append_case('reject_model_magic', 'gp_seed', [bad_model, seed_ctl, initial_output()],
                10, initial_output(), 'structural_rejection')
    bad_model = replace_word(uniform, 392, word(uniform, 392) ^ 1)
    append_case('reject_model_complement', 'gp_seed', [bad_model, seed_ctl, initial_output()],
                10, initial_output(), 'structural_rejection')

    def rejected_step(identifier, *, state=None, ctl=None, output=None, expected=10):
        state = prefixes[1] if state is None else state
        ctl = control(uniform, word(state, 16), 0, word(state, 80), identifier) if ctl is None else ctl
        output = initial_output() if output is None else output
        append_case(identifier, 'gp_step', [uniform, state, ctl, output], expected,
                    output, 'numeric_rejection_after_scratch' if expected == 11 else 'structural_rejection')

    rejected_step('reject_state_magic', state=b'BADSTATE' + prefixes[1][8:])
    rejected_step('reject_state_marker', state=replace_word(prefixes[1], 120, 0))
    ctl = control(uniform, 1, 0, 1, 'reject_control_model')
    rejected_step('reject_control_model', ctl=replace_word(ctl, 48, word(ctl, 48) ^ 1))
    ctl = control(uniform, 1, 0, 1, 'reject_generation')
    rejected_step('reject_generation', ctl=replace_word(ctl, 32, GENERATION + 1))
    rejected_step('reject_observation_two', ctl=control(uniform, 1, 2, 1, 'reject_observation_two'))
    rejected_step('reject_horizon64', state=prefixes[64])
    maximum_sequence = replace_word(prefixes[1], 80, (1 << 64) - 1)
    rejected_step('reject_sequence_overflow', state=maximum_sequence)
    rejected_step('reject_history_future_bit', state=replace_word(prefixes[1], 64, 2))
    rejected_step('reject_nan_mass', state=replace_word(prefixes[1], 160, 0x7FF8000000000001))
    doubled = bytearray(prefixes[1])
    for i, mass in enumerate(state_masses(prefixes[1])):
        value = oracle.multiply(mass, 0x4000000000000000)
        oracle.need((945 << 52) <= value <= oracle.ONE, 'double mass retains per-coordinate domain')
        struct.pack_into('<Q', doubled, 160 + 8 * i, value)
    oracle.need(oracle.pairwise(state_masses(doubled)) > oracle.ONE + 4096,
                'numeric rejection has an excessive sum')
    rejected_step('reject_mass_sum_after_scratch', state=bytes(doubled), expected=11)
    rejected_step('reject_output_short', output=initial_output()[:-1])
    ctl = control(uniform, 1, 0, 1, 'reject_control_reserved')
    rejected_step('reject_control_reserved', ctl=replace_word(ctl, 112, 1))

    scalar = scalar_cases()
    oracle.need(len(cases) == 20 and len(scalar) == 16, 'frozen panel case counts')
    oracle.need(sum(c['expected_return'] == 0 for c in cases) == 6 and
                sum(c['expected_return'] == 10 for c in cases) == 13 and
                sum(c['expected_return'] == 11 for c in cases) == 1, 'frozen return counts')
    oracle.need(all(c['initial_output_marker'] == 1 for c in cases), 'old marker retained on each rejection')
    panel = dict(schema='hepta.gaussian-pairwise-original-numeric-panel.r0',
                 original_core_source_sha256=CORE_SOURCE_SHA, original_canonical_core_sha256=CORE_CANONICAL_SHA,
                 original_compiled_elf_sha256=ELF_SHA, model_metadata=model_metadata,
                 scalar_cases=scalar, buffer_cases=cases, scalar_vm_cases=16, buffer_vm_cases=20,
                 native_capture_cases=20, native_scalar_division_cases=0,
                 positive_buffer_cases=6, rejected_buffer_cases=14,
                 oracle_prefix_frames=65, oracle_prefix_observations=[0] * 64,
                 oracle_counts=oracle.count_snapshot(),
                 scope='finite numeric snapshot qualification; oracle prefixes do not establish native lineage or live business ownership',
                 current_forecast_offset136='prediction before the supplied current observation; t0 has no hazard',
                 after_T64_next_forecast_in_scope=False, alias_injection_in_scope=False,
                 candidate_imports=0, HIA_parse=0, HIA_VM=0, native_calls=0)
    files.json('PANEL.json', panel)
    manifest = dict(schema='hepta.gaussian-pairwise-materialized-files.r0', files=list(files.rows),
                    payload_bytes=files.total, full_original_rule_sha256=RULES,
                    candidate_imports=0, HIA_parse=0, HIA_VM=0, native_calls=0)
    files.json('FILE_MANIFEST.json', manifest)
    return panel, manifest
