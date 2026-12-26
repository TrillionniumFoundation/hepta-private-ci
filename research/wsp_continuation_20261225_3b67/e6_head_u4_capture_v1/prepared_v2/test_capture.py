"""Thirteen frozen hand-derived fixture methods; never execute on import."""
from collections import Counter
import copy
import gzip
import json
import struct
import unittest
import capture_head as head
import fp_environment
import support_reader

NP = RAW = COUNTS = None
API = Counter()
OBSERVATIONS = []


def words(values):
    return struct.pack('<' + 'd' * len(values), *values)


class CaptureFixtures(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.spec = json.loads(RAW['CAPSULE_AST.json'])
        cls.capsule = head.original_capsule(NP, RAW['reference/joint_deploy.py'], cls.spec, COUNTS)

    def api(self, label, function, *args, reject=None):
        API['requests'] += 1
        try:
            value = function(*args)
        except ValueError as error:
            if reject is None:
                raise
            self.assertIn(reject, str(error))
            API['refusals'] += 1
            OBSERVATIONS.append({'label': label, 'returned': False, 'error': str(error)})
            return None
        if reject is not None:
            self.fail('expected refusal ' + label)
        API['returns'] += 1
        OBSERVATIONS.append({'label': label, 'returned': True})
        return value

    def fixture(self):
        network = {'w1': NP.zeros((48, 85), dtype='<f8'), 'b1': NP.zeros(48, dtype='<f8'),
                   'w2': NP.zeros((4, 48), dtype='<f8'), 'b2': NP.array([.5, 1., -2., .25], dtype='<f8')}
        network['w2'][:, :2] = [[1., 2.], [-1., .5], [0., 0.], [.5, -.5]]
        h = [2., -3.] + [0.] * 46 + [1.]
        return network, words(h), words([-3.5, -2.5, -2., 2.75])

    def call(self, network, hidden, parent, emit=None):
        events = []
        def record(event):
            events.append(event)
            if emit is not None:
                emit(event)
        try:
            result = head.capture_one(NP, network, hidden, parent, self.capsule[1], self.capsule[2],
                COUNTS, record, {'fixture': self.id().split('.')[-1]})
        finally:
            OBSERVATIONS.append({'fixture': self.id().split('.')[-1], 'actual_events': events})
        self.assertEqual([e['phase'] for e in events], ['MATMUL_INTENT', 'MATMUL_RETURN', 'ADD_INTENT', 'ADD_RETURN'])
        OBSERVATIONS.append({'fixture': self.id().split('.')[-1], 'u4_hex': result['u4'].hex(),
                             'parent4_hex': result['out4'].hex()})
        return result

    def test_01_four_rows_exact_and_no_full_actor(self):
        n, h, p = self.fixture()
        r = self.api('exact four-row hand result', self.call, n, h, p)
        self.assertEqual(r['u4'], words([-4., -3.5, 0., 2.5]))
        self.assertEqual(r['out4'], words([-3.5, -2.5, -2., 2.75]))
        self.assertFalse(r['historical_unsaved_U4_identity_claim'])
        self.assertFalse(hasattr(self.capsule[0], 'predict'))
        self.assertFalse(hasattr(self.capsule[0], 'represent'))

    def test_02_noninvertibility_and_gradual_subnormal(self):
        n, _, _ = self.fixture(); n['w2'].fill(0); n['b2'].fill(0)
        n['w2'][0, 0] = float(2 ** 53); n['b2'][0] = 1.
        h = words([1.] + [0.] * 47 + [1.]); parent = words([float(2 ** 53), 0., 0., 0.])
        r = self.api('materialized addition tie retains original u', self.call, n, h, parent)
        self.assertEqual(r['u4'][:8], struct.pack('<Q', 0x4340000000000000))
        self.assertNotEqual(r['u4'][:8], words([2 ** 53 - 1]))
        n['w2'][0, 0] = struct.unpack('<d', struct.pack('<Q', 1))[0]; n['b2'][0] = 0.
        subnormal = struct.pack('<QQQQ', 1, 0, 0, 0)
        r = self.api('exact smallest positive subnormal', self.call, n, h, subnormal)
        self.assertEqual(r['u4'], subnormal)

    def test_03_fourth_parent_word_is_mandatory(self):
        n, h, _ = self.fixture()
        self.api('posterior logit word mismatch', self.call, n, h,
                 words([-3.5, -2.5, -2., 2.5]), reject='ALL_FOUR_PARENT_WORDS_EXACT')

    def test_04_signed_zero_is_not_numeric_equality(self):
        n, _, _ = self.fixture(); n['w2'].fill(0); n['b2'].fill(0)
        self.api('negative zero parent refused', self.call, n, words([0.] * 48 + [1.]),
                 struct.pack('<QQQQ', 0, 0, 0, 1 << 63), reject='ALL_FOUR_PARENT_WORDS_EXACT')

    def test_05_bad_hidden_before_gemv(self):
        n, h, p = self.fixture()
        for label, value, error in (
            ('short hidden', h[:-1], 'SAVED_HIDDEN49_EXTENT'),
            ('wrong bias coordinate', h[:-8] + words([0.]), 'SAVED_HIDDEN_BIAS_ONE'),
            ('nonfinite hidden', struct.pack('<Q', 0x7ff0000000000000) + h[8:], 'SAVED_HIDDEN49_FINITE')):
            self.api(label, self.call, n, value, p, reject=error)

    def test_06_bad_parent_before_gemv(self):
        n, h, p = self.fixture()
        self.api('short parent', self.call, n, h, p[:-1], reject='SAVED_PARENT4_EXTENT')
        self.api('nonfinite parent', self.call, n, h, struct.pack('<Q', 0x7ff8000000000001) + p[8:],
                 reject='SAVED_PARENT4_FINITE')

    def test_07_no_shape_dtype_or_layout_fallback(self):
        for kind, error in (('three_rows', 'W2_EXACT_ARRAY_LAYOUT'), ('float32', 'W2_EXACT_ARRAY_LAYOUT'),
                            ('fortran', 'W2_EXACT_ARRAY_LAYOUT'), ('nonfinite', 'W2_FINITE')):
            n, h, p = self.fixture()
            if kind == 'three_rows': n['w2'] = n['w2'][:3].copy()
            elif kind == 'float32': n['w2'] = n['w2'].astype('<f4')
            elif kind == 'fortran': n['w2'] = NP.asfortranarray(n['w2'])
            else: n['w2'][0, 0] = float('inf')
            self.api(kind, self.call, n, h, p, reject=error)

    def test_08_matmul_overflow_retains_return_observation(self):
        n, h, p = self.fixture(); n['w2'].fill(0); n['b2'].fill(0)
        n['w2'][0, 0] = float(2 ** 1023)
        events = []
        with NP.errstate(over='ignore', invalid='ignore'):
            self.api('u overflow', self.call, n, h, p, events.append, reject='ACTUAL_U4_FINITE')
        self.assertEqual([e['phase'] for e in events], ['MATMUL_INTENT', 'MATMUL_RETURN'])
        self.assertEqual(bytes.fromhex(events[-1]['u4_f64le_hex'])[:8], struct.pack('<Q', 0x7ff0000000000000))

    def test_09_add_overflow_retains_return_observation(self):
        n, _, _ = self.fixture(); n['w2'].fill(0); n['b2'].fill(0)
        n['w2'][0, 0] = n['b2'][0] = float(2 ** 1023)
        h = words([1.] + [0.] * 47 + [1.]); p = words([float(2 ** 1023), 0., 0., 0.]); events = []
        with NP.errstate(over='ignore', invalid='ignore'):
            self.api('out overflow', self.call, n, h, p, events.append, reject='ACTUAL_OUT4_FINITE')
        self.assertEqual([e['phase'] for e in events], ['MATMUL_INTENT', 'MATMUL_RETURN', 'ADD_INTENT', 'ADD_RETURN'])

    def test_10_unrecorded_intent_cannot_invoke(self):
        n, h, p = self.fixture(); previous = COUNTS['full_four_row_matmul_attempts']
        def reject(_event): raise ValueError('INTENT_RECORD_FAIL')
        self.api('recording failure', self.call, n, h, p, reject, reject='INTENT_RECORD_FAIL')
        self.assertEqual(COUNTS['full_four_row_matmul_attempts'], previous)

    def test_11_readonly_fenv_decoder_refusals(self):
        valid = struct.pack('<HHI', 0x037f, 0, 0x1f80)
        self.api('declared control mode', fp_environment.decode_mode, valid, 0)
        self.api('status flags not controls', fp_environment.decode_mode, struct.pack('<HHI', 0x037f, 0, 0x1fa0), 0)
        cases = [(b'', 0, 'FEMODE_RECORD_TYPES'), (bytearray(valid), 0, 'FEMODE_RECORD_TYPES'),
                 (valid, True, 'FEMODE_RECORD_TYPES'), (valid, 0x400, 'X87_DECLARED'),
                 (struct.pack('<HHI', 0x027f, 0, 0x1f80), 0, 'X87_DECLARED')]
        cases += [(struct.pack('<HHI', 0x037f, 0, value), 0, 'MXCSR_NEAREST')
                  for value in (0x1fc0, 0x9f80, 0x3f80, 0x11f80, 0x1f00)]
        for i, (record, rounding, error) in enumerate(cases):
            self.api('refused fenv ' + str(i), fp_environment.decode_mode, record, rounding, reject=error)

    def test_12_original_constructor_and_source_identity(self):
        n, _, _ = self.fixture()
        artifact = {'schema': 'joint-policy-v1', 'public_dimensions': 43, 'head_dimensions': [85, 48, 4],
            'family': 'synthetic-non-gru', 'n_grid': 32, 'confusion': [[1., 0.], [0., 1.]],
            'coordinates': [-1., 1.], 'core': {'tables': []}, 'network': {k: v.tolist() for k, v in n.items()}}
        def construct(value):
            COUNTS['tiny_original_network_constructor_attempts'] += 1
            actor = self.capsule[0](value)
            COUNTS['tiny_original_network_constructor_returns'] += 1
            self.assertEqual(head.check_network(NP, actor.network)['w2']['words'], head.check_network(NP, n)['w2']['words'])
            return actor
        self.api('original constructor only', construct, artifact)
        self.api('changed original bytes', head.original_capsule, NP, RAW['reference/joint_deploy.py'] + b'\n',
                 self.spec, COUNTS, reject='EXACT_ORIGINAL_JOINT_SOURCE')
        altered = copy.deepcopy(self.spec); altered['capturing_module_AST_sha256'] = '0' * 64
        self.api('changed extraction identity', head.original_capsule, NP, RAW['reference/joint_deploy.py'],
                 altered, COUNTS, reject='CAPTURE_AST_TRANSFORM_IDENTITY')

    def test_13_fee_aliases_do_not_replace_physical_input(self):
        first = {'physical_id': 7, 'augmented_id': 2, 'tick': 3, 'reach': '1/2', 'fee': '0',
                 'parent_action': 1, 'alternatives': [{'action': a} for a in (0, 1, 4, 5)]}
        second = {**copy.deepcopy(first), 'augmented_id': 3, 'reach': '1/4', 'fee': '1/100'}
        def encoded(a, b, world='0000'):
            return gzip.compress(('\n'.join(json.dumps(v, sort_keys=True) for v in
                ({'world': world}, a, b)) + '\n').encode(), mtime=0)
        result = self.api('two fee aliases one unchanged physical input', support_reader.positive_support,
            encoded(first, second), '0000', Counter())
        self.assertEqual(list(result), [7])
        self.assertEqual([a['exact_fee'] for a in result[7]['fee_aliases']], ['0', '1/100'])
        self.assertEqual(result[7]['parent_action'], 1)
        for field, value, error in [('parent_action', 4, 'PHYSICAL_ALIAS_CONTRACT'),
                                     ('alternatives', [{'action': a} for a in (0, 1, 4)], 'PHYSICAL_ALIAS_CONTRACT'),
                                     ('fee', '0.01', 'EXACT_FEE_ALIAS_CANONICAL_RANGE'),
                                     ('reach', '0', 'ORIGINAL_STRICT_POSITIVE_SUPPORT'),
                                     ('physical_id', True, 'POSITIVE_PHYSICAL_AUGMENTED_TICK_IDENTITIES')]:
            changed = copy.deepcopy(second); changed[field] = value
            self.api('refused alias ' + field, support_reader.positive_support,
                     encoded(first, changed), '0000', Counter(), reject=error)
        self.api('wrong source world', support_reader.positive_support, encoded(first, second, '0001'),
                 '0000', Counter(), reject='CHOICE_WORLD_IDENTITY')
