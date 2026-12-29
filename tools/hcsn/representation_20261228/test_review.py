import unittest
import numpy as np

if __package__:
    from .review import Phrases,clock,ceiling,decision,focus,generate,tokens
else:
    from review import Phrases,clock,ceiling,decision,focus,generate,tokens


class ReviewTests(unittest.TestCase):
    def test_topical_exclusion(self):
        for phrase in ('Not a train, but a plane','a plane, not a train',
                       'Rather than a train, a plane','a plane instead of a train'):
            self.assertEqual(focus(phrase)[0],'a plane')
        for phrase in ('not only a train but a plane','I am not ready.','Please do not cancel.'):
            self.assertEqual(focus(phrase)[1],'unchanged')

    def test_overlap_and_outside_word(self):
        a = Phrases(['gas','gas station','station'],np.eye(3,4,dtype='f4'))
        phrases = ['gas station','Vegas','gas']
        all_hits,_,flags = a.encode(phrases,retain=True)
        longest,_,_ = a.encode(phrases,reduce=True)
        self.assertEqual(all_hits.sum(),4)
        self.assertEqual(longest.sum(),2)
        self.assertEqual(flags['overlapping'].tolist(),[True,False,False])
        self.assertEqual(flags['unmatched'].tolist(),[False,True,False])

    def test_preserve_repeated_phrases_across_bins(self):
        a = Phrases(['a'],np.eye(1,4,dtype='f4'))
        v,_,flags = a.encode(['a a a a a a'],retain=True)
        self.assertEqual(v.sum(),3)
        self.assertTrue(flags['same_bin_repeated'][0] and flags['cross_bin_repeated'][0])

    def test_clock(self):
        x = np.random.default_rng(123).choice([-1.,0.,.5,1.],(10,4,4))
        np.testing.assert_allclose(clock(x),-clock(-x),atol=1e-14)
        np.testing.assert_array_equal(decision(clock(np.zeros_like(x))),0)
        self.assertEqual(decision(np.array([[.2,.2,0.,0.]]),0.,0.).tolist(),[0])

    def test_mixed(self):
        report,mixed = ceiling([3,3,3,4],np.array([0,1,1,2]),np.array([0,0,0,2]))
        self.assertEqual(report['forced_errors'],1)
        self.assertEqual(report['actual_errors_in_mixed'],2)
        self.assertEqual(mixed.tolist(),[True,True,True,False])

    def test_handset(self):
        items = list(generate())
        self.assertEqual(len(items),1125)
        self.assertEqual(len(set(tokens(text) for _,_,text,_ in items)),1125)
        self.assertTrue(all((focus(text)[1]!='unchanged')==(section=='explicit')
                            for section,_,text,_ in items))


if __name__=='__main__':
    unittest.main()
