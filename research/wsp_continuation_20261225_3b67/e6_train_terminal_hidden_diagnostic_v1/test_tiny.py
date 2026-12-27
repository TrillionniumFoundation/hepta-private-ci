"""Predeclared small fixtures. Importing this module runs no fixture."""
from collections import Counter
from fractions import Fraction as F
import io
import struct
import unittest
import zipfile
import geometry as g
import cache_reader as reader
import scalar_decoder as decoder

NP = None
RAW = None
COUNTS = Counter()
API = Counter()
OBSERVATIONS = []


def call(name, function, *args):
    API[name + '.entries'] += 1
    try:
        result = function(*args)
    except BaseException:
        API[name + '.exceptions'] += 1
        raise
    API[name + '.returned'] += 1
    return result


def words(values):
    return struct.pack('<' + 'd' * len(values), *values)


def feature(zero_word=0):
    return struct.pack('<Q', zero_word) + words([0.] * 47 + [1.])


def npy(rows, columns, payload, descr='<f8', fortran=False):
    header = repr({'descr': descr, 'fortran_order': fortran, 'shape': (rows, columns)}).encode('ascii')
    header += b' ' * ((-10 - len(header) - 1) % 16) + b'\n'
    return b'\x93NUMPY\x01\x00' + struct.pack('<H', len(header)) + header + payload


def archive(parent, hidden, extra=False):
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, 'w', compression=zipfile.ZIP_STORED) as out:
        out.writestr('parent4.npy', parent)
        out.writestr('hidden49.npy', hidden)
        for name in sorted(reader.NPZ_NAMES - {'parent4.npy', 'hidden49.npy'}):
            out.writestr(name, b'opaque: not an NPY; must not be decoded')
        if extra:
            out.writestr('unapproved.npy', b'forbidden')
    return stream.getvalue()


class TinyFixtures(unittest.TestCase):
    def test_01_zero_and_subnormal_scalar_decoder(self):
        capsule, argmax, _ = decoder.original_scalar_capsule(NP, RAW['reference/joint_deploy.py'], RAW['reference/graph.py'], COUNTS)
        for word in (0, 1 << 63, 1, (1 << 63) | 1):
            parent = words([-2., -2., -2.]) + struct.pack('<Q', word)
            out = call('scalar_decode', decoder.decode_saved, NP, capsule, argmax, parent, [0, 1, 2, 3, 4, 5], COUNTS)
            self.assertEqual(out['belief_raw'], words([.5]))
            self.assertEqual(out['terminal_winner'], 0)
            self.assertEqual(out['original_action'], 0)
            self.assertEqual(out['scores_raw'][32:], words([0., 0.]))
            OBSERVATIONS.append({'case': 'logit_word_' + str(word), 'belief_hex': out['belief_raw'].hex(),
                                 'scores_hex': out['scores_raw'].hex(), 'terminal_winner': out['terminal_winner']})

    def test_02_clip_uses_original_source(self):
        capsule, argmax, _ = decoder.original_scalar_capsule(NP, RAW['reference/joint_deploy.py'], RAW['reference/graph.py'], COUNTS)
        outputs = {}
        for logit in (700., 1000., -700., -1000.):
            out = call('scalar_decode', decoder.decode_saved, NP, capsule, argmax,
                       words([-2., -2., -2., logit]), [0, 1, 2, 3, 4, 5], COUNTS)
            outputs[logit] = out
            self.assertEqual(out['terminal_winner'], 5 if logit > 0 else 4)
            OBSERVATIONS.append({'case': 'clipped_' + str(logit), 'belief_hex': out['belief_raw'].hex(),
                                 'scores_hex': out['scores_raw'].hex(), 'terminal_winner': out['terminal_winner']})
        self.assertEqual(outputs[700.], outputs[1000.])
        self.assertEqual(outputs[-700.], outputs[-1000.])

    def test_03_low_index_tie_and_mask(self):
        score = words([0., 1., 1., -2., 1., -1.])
        self.assertEqual(call('argmax', g.exact_argmax, score, [0, 1, 2, 4]), 1)
        self.assertEqual(call('argmax', g.exact_argmax, score, [0, 2, 4]), 2)
        self.assertEqual(call('argmax', g.exact_argmax, score, [0, 4, 5]), 4)

    def test_04_two_block_and_one_block_bounds(self):
        h = words([1.] + [0.] * 47 + [1.])
        report = call('halfspaces', g.target_halfspaces, h, words([0., 0., 1., -2., 1., -1.]),
                      [0, 1, 2, 4], 1, 'synthetic:h')
        edge = {e['competitor']: e for e in report['edges']}
        self.assertEqual(report['hidden_norm2'], F(2))
        self.assertEqual(edge[2]['normal_norm2'], F(4))
        self.assertEqual(edge[2]['necessary_radius']['infimum_norm2'], F(1, 4))
        self.assertTrue(edge[2]['necessary_radius']['infimum_attained'])
        self.assertEqual(edge[4]['normal_norm2'], F(2))
        self.assertEqual(edge[4]['necessary_radius']['infimum_norm2'], F(1, 2))
        self.assertTrue(edge[0]['strict'])
        self.assertEqual(edge[0]['necessary_radius']['required_radius_relation'], '>')
        self.assertIsNone(report['decision']); self.assertIsNone(report['radius_chosen'])
        self.assertFalse(report['joint_solution_verified']); self.assertFalse(report['machine_head_verified'])

    def test_05_strict_infima(self):
        strict = call('radius', g.necessary_radius_squared, F(1), F(4), True)
        weak = call('radius', g.necessary_radius_squared, F(1), F(4), False)
        zero = call('radius', g.necessary_radius_squared, F(0), F(4), True)
        negative = call('radius', g.necessary_radius_squared, F(-1), F(4), True)
        self.assertEqual(strict['infimum_norm2'], F(1, 4)); self.assertFalse(strict['infimum_attained'])
        self.assertEqual(weak['infimum_norm2'], F(1, 4)); self.assertTrue(weak['infimum_attained'])
        self.assertEqual(zero['required_radius_relation'], '>'); self.assertEqual(zero['infimum_norm2'], 0)
        self.assertEqual(negative['required_radius_relation'], '>='); self.assertTrue(negative['infimum_attained'])

    def test_06_fixed_normal_obstruction(self):
        for rhs, strict, infeasible in ((F(0), True, True), (F(0), False, False),
                                      (F(1), False, True), (F(-1), True, False)):
            result = call('radius', g.necessary_radius_squared, rhs, F(0), strict)
            self.assertEqual(result['fixed_infeasible'], infeasible)
            self.assertIsNone(result['decision'])

    def test_07_finite_words_and_refusals(self):
        self.assertEqual(call('words', g.finite_words, struct.pack('<Q', 1), 1)[0], (F(1, 1 << 1074),))
        self.assertEqual(call('words', g.finite_words, struct.pack('<Q', 1 << 63), 1)[0], (F(0),))
        cases = [(b'', 1), (words([1.]), True), (bytearray(words([1.])), 1),
                 (struct.pack('<Q', 0x7ff0000000000000), 1),
                 (struct.pack('<Q', 0x7ff8000000000001), 1)]
        for raw, width in cases:
            with self.assertRaises(g.ContractError):
                call('words', g.finite_words, raw, width)
        with self.assertRaises(g.ContractError):
            call('radius', g.necessary_radius_squared, 1, F(1), False)
        with self.assertRaises(g.ContractError):
            call('radius', g.necessary_radius_squared, F(1), F(-1), False)
        with self.assertRaises(g.ContractError):
            call('radius', g.necessary_radius_squared, F(1), F(1), 1)

    def test_08_feature_and_mask_refusals(self):
        for raw in (words([0.] * 49), words([2.] + [0.] * 47 + [1.]), feature()[:-1]):
            with self.assertRaises(g.ContractError):
                call('hidden', g.hidden, raw)
        for mask in ([True], [2, 1], [1, 1], [], [6]):
            with self.assertRaises(g.ContractError):
                call('legal', g.legal_actions, mask)
        for target in (True, 0, 4):
            with self.assertRaises(g.ContractError):
                call('halfspaces', g.target_halfspaces, feature(), words([0.] * 6), [0, 1, 2, 3, 4, 5], target, 'fixture')

    def test_09_hidden_alias_scope(self):
        scores = words([0.] * 6)
        def row(ref, raw, target, anchor=scores, legal=None, tick=1):
            return {'row_ref': ref, 'hidden_raw': raw, 'scores_raw': anchor,
                    'legal': [0, 1, 2, 3, 4, 5] if legal is None else legal, 'target': target, 'tick': tick}
        conflict = call('aliases', g.alias_groups, [row('a', feature(), 1), row('b', feature(1 << 63), 2)])
        self.assertEqual(len(conflict), 1); self.assertFalse(conflict[0]['byte_identical'])
        self.assertEqual(conflict[0]['identical_anchor_mask_conflicts'], [['a', 'b']])
        different_anchor = call('aliases', g.alias_groups, [row('a', feature(), 1), row('b', feature(), 2, words([0., 1., 0., 0., 0., 0.]))])
        self.assertEqual(different_anchor[0]['identical_anchor_mask_conflicts'], [])
        different_mask = call('aliases', g.alias_groups, [row('a', feature(), 1), row('b', feature(), 2, legal=[0, 2, 4, 5])])
        self.assertEqual(different_mask[0]['identical_anchor_mask_conflicts'], [])
        different_tick = call('aliases', g.alias_groups, [row('a', feature(), 1), row('b', feature(), 2, tick=2)])
        self.assertEqual(different_tick, [])

    def test_10_npz_selective_decode_and_extent_refusals(self):
        parent = npy(2, 4, words([0., 1., 2., 3., 4., 5., 6., 7.]))
        features = npy(2, 49, feature() + feature(1 << 63))
        counts = Counter()
        actual = call('npz', reader.selected_rows, archive(parent, features), [1], counts)
        self.assertEqual(actual[1]['parent4'], words([4., 5., 6., 7.]))
        self.assertEqual(actual[1]['hidden49'], feature(1 << 63))
        self.assertEqual(counts['npy_members_decoded'], 2)
        self.assertEqual(counts['physical_rows_selected'], 1)
        with self.assertRaises(g.ContractError):
            call('npz', reader.selected_rows, archive(parent, features, True), [1], Counter())
        with self.assertRaises(g.ContractError):
            call('npz', reader.selected_rows, archive(parent, features), [True], Counter())
        for raw in (parent[:-1], parent + b'\0', npy(2, 4, bytes(64), descr='>f8'),
                    npy(2, 4, bytes(64), fortran=True), npy(True, 4, bytes(32))):
            with self.assertRaises(g.ContractError):
                call('npy', reader.matrix_npy, raw, 4)

    def test_11_source_identity_refusals(self):
        for joint, graph in ((RAW['reference/joint_deploy.py'] + b'\n', RAW['reference/graph.py']),
                             (RAW['reference/joint_deploy.py'], RAW['reference/graph.py'] + b'\n')):
            with self.assertRaises(g.ContractError):
                call('scalar_source', decoder.original_scalar_capsule, NP, joint, graph, COUNTS)

    def test_12_decoder_invalid_extent_precedes_sigmoid(self):
        capsule, argmax, _ = decoder.original_scalar_capsule(NP, RAW['reference/joint_deploy.py'], RAW['reference/graph.py'], COUNTS)
        before = dict(COUNTS)
        for raw, mask in ((words([0., 0., 0.]), [0, 4, 5]),
                          (words([0., 0., 0., 0.]), [1, 2, 3])):
            with self.assertRaises(g.ContractError):
                call('scalar_decode', decoder.decode_saved, NP, capsule, argmax, raw, mask, COUNTS)
        self.assertEqual(dict(COUNTS), before)
