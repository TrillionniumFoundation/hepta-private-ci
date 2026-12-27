import unittest
import verify_sparse as v


class Integrated(unittest.TestCase):
    def test_summary(self):
        self.assertEqual(v.summary(),v.read("joint_sparse"))

    def test_timing(self):
        a = v.read("shared_projection")
        a["based_on_source"]["encoder_invocations_source_bound"] -= 1
        with self.assertRaises(ValueError):
            v.shared.verify(a)

    def test_matched(self):
        a = v.read("matched_projection")
        a["stages"][-1]["logs"]["iid/learned"][0] = 1099999999
        with self.assertRaises(ValueError):
            v.matched.verify(a)

    def test_effect(self):
        a = v.read("matched_projection")
        a["expected"]["groups"]["iid/learned"]["floors"][0] += 1
        with self.assertRaises(ValueError):
            v.matched.verify(a)


if __name__=="__main__":
    unittest.main()
