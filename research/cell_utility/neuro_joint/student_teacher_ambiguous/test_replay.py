from unittest import TestCase
from . import replay as r


class Messages(TestCase):
    def test_account(self):
        seq=[1,3,2]+[0]*61+[1,1,3,4,2,2]+[0]*58
        row=r.usage(r.np.array(seq))
        self.assertEqual([row[x] for x in ("pilot","first","second","first_pass","second_pass")],[3,2,1,1,1])
        self.assertEqual(row["wire"],9*145)

    def test_sequence(self):
        for seq in ([1,4],[1,3,3],[1,3,4,1],[1,3,4,4],[1]*15+[3,4]):
            with self.assertRaises(ArithmeticError):
                r.usage(r.np.array(seq+[0]*(64-len(seq))))
