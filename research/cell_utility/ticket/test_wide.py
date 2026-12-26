import unittest
import numpy as np

from .wide import encode, sequence, CUTS, SIZE


class Features(unittest.TestCase):
    def test_no_current_action(self):
        def reply(s,tool):
            return dict(speaker="assistant",text=s,apis=[dict(name=tool)])
        u = dict(speaker="user",text="show 2")
        a = reply("confirmed","book_tickets")
        b = reply("denied","check_tickets")
        x = sequence(dict(utterances=[u,a,u,a]))
        y = sequence(dict(utterances=[u,b,u,a]))
        self.assertEqual(x[0],y[0])
        p,q = x[1],y[1]
        self.assertEqual(p[0][0],q[0][0])
        self.assertNotEqual(p[0][1],q[0][1])
        self.assertNotEqual(p[1][0],q[1][0])

    def test_norms(self):
        for words in ([],["test"],["one","two","one"]):
            cols,z = encode(words,words,10,0)
            self.assertEqual(cols,sorted(set(cols)))
            a = np.zeros(SIZE)
            a[cols] = z
            self.assertEqual(a[-1],1.)
            for i,j in zip(CUTS,CUTS[1:]):
                if np.any(a[i:j]):
                    self.assertAlmostEqual(float(a[i:j]@a[i:j]),1.)
