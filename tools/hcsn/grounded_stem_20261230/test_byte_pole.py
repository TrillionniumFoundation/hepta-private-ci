"""Test the single-term removal, shared model and decision rule using synthetic streams."""
import json
import random
import subprocess
import tempfile
from pathlib import Path
import unittest

from . import byte_pole as probe


KERNEL_TEST = r"""
#define BYTE_LAW_TEST
#include "matched.cpp"
int main() {
    using namespace weights;
    Reliability m;
    const double range=equilibrium[1]-equilibrium[0], d=decay_b[0];
    double uncoupled=.5;
    for(int j=0; j<8192; j++) {
        int r= j<200 ? 0 : (j<400 ? 1 : int((j*37+j/31)%7 < 4));
        double steady_a=offset_a[r]/(1-decay_a[r]);
        double old=(m.b-equilibrium[0])/range;
        double next=d*old+(1-d)*r+cross_term[r]*(m.a-steady_a)/range;
        // Remove the readiness deviation while retaining the exact event equilibrium.
        uncoupled=d*uncoupled+cross_term[r]*steady_a+offset_b[r];
        m.step(r);
        if(std::abs((m.b-equilibrium[0])/range-next)>1e-14) return 1;
        if(std::abs((uncoupled-equilibrium[0])/range-m.matched)>1e-14) return 2;
    }
}
"""


class Matched(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.folder = Path(cls.tmp.name)
        cls.binary = probe.compile_model(cls.folder)
        cls.old = probe.base.compile_model(cls.folder)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_locks_and_sources(self):
        self.assertEqual(probe.verify(),
                         "9b9357f6ce0318c8642e2f42a8e98f576565730e32e67a9a37d35ad0ad26fecc")
        self.assertEqual(probe.base.sha(probe.source().encode()),
                         "523c0cc689f9f20bc9af8ed45b50b967f67446b450997f3ff82a2081a620b342")
        self.assertFalse(set(t[2] for t in probe.SOURCES) & set(t[2] for t in probe.base.SOURCES))

    def test_analytic_decomposition(self):
        test = self.folder / "kernel.cpp"
        exe = self.folder / "kernel"
        test.write_text(KERNEL_TEST)
        subprocess.run(["g++", *probe.base.FLAGS, "-I", str(probe.HERE), str(test),
                        "-o", str(exe)], check=True)
        subprocess.run([exe], check=True)

    def test_invariance(self):
        for data in [b"x", b"y"*1000, bytes(range(256))*4, random.Random(6).randbytes(32768)]:
            new = probe.run(self.binary, data)
            old = json.loads(subprocess.check_output([self.old], input=data))
            for name in ("h", "uniform", "kt0", "kt1", "ppm_c", "ppm_d", "counts", "share_h",
                         "share_counts"):
                self.assertEqual(new["arms"][name], old["arms"][name])
            for name in ("contexts", "transitions", "model_bytes"):
                self.assertEqual(new[name], old[name])
            self.assertLessEqual(new["model_bytes"] + 65536, 12*1024**2)
            self.assertLessEqual(new["max_mass_error"], 1e-10)
            for arm in new["arms"].values():
                if "bound_bits" in arm:
                    self.assertLessEqual(arm["excess_bits"], arm["bound_bits"]+1e-6)

    def test_engineering_threshold(self):
        def row(diff):
            return dict(n=500, matched_minus_h_bits=diff, max_mass_error=0, h_matched_mean_tv=.01,
                        arms=dict(h=dict(bits=50, correct=20), matched=dict(bits=50+diff, correct=17)))
        self.assertIsNone(probe.aggregate([row(1)]*7)["preregistered_pass"])
        self.assertTrue(probe.aggregate([row(1)]*7+[row(-3)])["preregistered_pass"])
        self.assertFalse(probe.aggregate([row(1)]*6+[row(0)]*2)["preregistered_pass"])
        self.assertFalse(probe.aggregate([row(.1)]*8)["preregistered_pass"])


if __name__ == "__main__":
    unittest.main()
