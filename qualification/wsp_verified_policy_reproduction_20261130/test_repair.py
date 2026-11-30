"""Manufactured-circuit controls; no released author input is loaded."""
import copy
from pathlib import Path
import struct
import tempfile
import unittest

import repair_dead_unit as E


def manufactured():
    obj = dict(layers=[dict(W=[[0.0]*cols for _ in range(rows)], b=[0.0]*rows)
                       for rows,cols in E.SHAPES])
    for row, feature, bias, coefficient in (
            (0,8,0,1),(1,8,-1,1),(2,8,-2,1),(7,9,-1,1),(8,9,-2,1),
            (15,1,-8,1),(17,1,-7,1),(20,3,1,-1)):
        obj['layers'][0]['W'][row][feature] = coefficient
        obj['layers'][0]['b'][row] = bias
    for j,v in {0:1,1:-2,2:1,7:-1,8:1,15:1,17:-1,20:1}.items():
        obj['layers'][1]['W'][26][j] = v
    obj['layers'][1]['b'][26] = -2
    obj['layers'][2]['W'][2][26] = 10
    return obj


class Controls(unittest.TestCase):
    def test_dead_predicate_and_complete_rows(self):
        obj = manufactured()
        proof = E.prove_dead_unit(obj)
        self.assertEqual(proof['subcircuit_cases'],550)
        self.assertEqual(proof['repaired_nonzero'],16)
        self.assertEqual(proof['original_nonzero'],0)
        self.assertEqual(proof['negative_bias_control_nonzero'],0)
        obj['layers'][1]['W'][26][31] = 1
        with self.assertRaisesRegex(ValueError,'complete diagnosed'):
            E.prove_dead_unit(obj)

    def test_stored_words_inverse_and_unknown_state_refusal(self):
        raw = E.flatten(manufactured()); edited = E.edit(raw)
        self.assertEqual(len(raw),6424)
        self.assertEqual(E.flatten(E.unflatten(edited)),edited)
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'active'
            E.write_new(p,edited)
            try:
                raise RuntimeError('manufactured verifier failure after stored edit')
            except RuntimeError:
                inverse=E.restore_clone(p,raw,edited)
            self.assertTrue(inverse['all_1606_words_identical'])
            self.assertEqual(p.read_bytes(),raw)
            with self.assertRaisesRegex(ValueError,'unknown active'):
                E.restore_clone(p,raw,edited)
            self.assertEqual(p.read_bytes(),raw)
        with self.assertRaisesRegex(ValueError,'old word'):
            E.edit(edited)
        bad=bytearray(edited);bad[:4]=struct.pack('<f',float('nan'))
        with self.assertRaisesRegex(ValueError,'finite'):
            E.unflatten(bad)


if __name__ == '__main__':
    unittest.main(verbosity=2)
