"""Synthetic-only causality, budget, probability, length and source-law checks."""
from collections import Counter, defaultdict
import json
import math
from pathlib import Path
import random
import subprocess
import tempfile
import unittest

import numpy as np

from . import byte_law_eval as runner
from . import scale_replay
from ..theta_memory_20261229.memory import from_tolerance


def independent(data):
    # Disjoint suffix dictionaries. Recompute conditional probabilities directly.
    tables = defaultdict(Counter)
    losses = dict(ppm_c=0., ppm_d=0., kt1=0., kt0=0.)
    for i, symbol in enumerate(data):
        suffixes = [data[i-k:i] for k in range(min(8, i)+1)]
        for order in (0, 1):
            row = tables[suffixes[order]] if order < len(suffixes) else Counter()
            losses[f"kt{order}"] -= math.log2((row[symbol]+.5)/(row.total()+128))
        remaining = set(range(256))
        pc, pd = 1., 1.
        for context in reversed(suffixes):
            row = tables[context]
            available = remaining.intersection(row)
            n, t = sum(row[x] for x in available), len(available)
            if not t:
                continue
            all_used = len(remaining) == t
            if symbol in available:
                pc *= row[symbol] / (n if all_used else n+t)
                pd *= (row[symbol]-.5) / (n-.5*t if all_used else n)
                break
            pc *= t/(n+t)
            pd *= t/(2*n)
            remaining.difference_update(available)
        else:
            pc /= len(remaining)
            pd /= len(remaining)
        losses["ppm_c"] -= math.log2(pc)
        losses["ppm_d"] -= math.log2(pd)
        for context in suffixes:
            tables[context][symbol] += 1
    return losses


CPP = r"""
#define BYTE_LAW_TEST
#include "byte_law.cpp"
int main() {
    // The same prefix must produce the same table, without any future bytes.
    auto a=std::make_unique<Model>(), b=std::make_unique<Model>();
    for(int i=0;i<513;i++) {
        auto& pa=a->predict(); auto& pb=b->predict();
        if(pa!=pb) return 2;
        int x=(i*37+i/9)%17;
        a->observe(x); b->observe(i==512 ? 255 : x);
    }
    if(a->predict()==b->predict()) return 3;
    try { a->predict(); return 4; } catch(const std::logic_error&) {}
    a->observe(0);
    try { a->observe(1); return 5; } catch(const std::logic_error&) {}
    Reliability r;
    std::cout<<std::setprecision(17);
    for(int i=0;i<137;i++) {
        r.step((i*5+i/8)%3==0);
        std::cout<<r.b<<' '<<r.th()<<'\n';
    }
}
"""


class ByteLaw(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.folder = Path(cls.tmp.name)
        cls.binary = runner.compile_model(cls.folder)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def score(self, stream):
        return json.loads(subprocess.check_output([self.binary], input=stream))

    def test_frozen(self):
        self.assertEqual(runner.verify(),
                         "78124c783e24edb8e9e672ff54110bfad7353f608797be2d2312f38a17dd46e0")

    def test_ppm_and_kt(self):
        stream = b"bananabanana\x00\xff"*7 + bytes(range(256))*2 + b"babbab"*9
        expected = independent(stream)
        report = self.score(stream)
        for arm, bits in expected.items():
            self.assertAlmostEqual(report["arms"][arm]["bits"], bits, places=8)

    def test_prefix_and_reference_kernels(self):
        source = self.folder / "test.cpp"
        binary = self.folder / "test"
        source.write_text(CPP)
        subprocess.run(["g++", *runner.FLAGS, "-I", str(runner.HERE), str(source),
                        "-o", str(binary)], check=True)
        actual = np.loadtxt(subprocess.check_output([binary]).splitlines())
        events = np.array([(i*5+i//8) % 3 == 0 for i in range(137)], dtype=float)
        d = (3*events-1.5)[None, :, None]
        b = scale_replay.flow(d, np.full_like(d, math.log(.15/.8)))[0, :, 0]
        memory = from_tolerance(.05, rho=.125)
        state, reference = memory.initial(.5), []
        for r in events:
            state = memory.lowpass_step(state, 1., value=r)
            reference.append(memory.output(state))
        np.testing.assert_allclose(actual, np.column_stack([b, reference]), atol=3e-14, rtol=0)

    def test_budget_and_length(self):
        for stream in (b"X", b"\0"*32768, bytes(range(256))*128, random.Random(919).randbytes(32768)):
            row = self.score(stream)
            self.assertEqual(row["n"], len(stream))
            self.assertLessEqual(row["model_bytes"] + 65536, 12 * 1024**2)
            self.assertLessEqual(row["max_mass_error"], 1e-10)
            self.assertEqual(row["arms"]["uniform"]["bits"], 8 * len(stream))
            for arm in row["arms"].values():
                if "bound_bits" in arm:
                    self.assertLessEqual(arm["excess_bits"], arm["bound_bits"] + 1e-6)
        too_long = subprocess.run([self.binary], input=b"x"*32769, stdout=subprocess.PIPE)
        self.assertEqual(too_long.returncode, 2)
        self.assertEqual(too_long.stdout, b"")

    def test_sampling(self):
        text = "文"*20000
        raw = json.dumps([{"paragraphs": [text, "end"]}]).encode()
        self.assertEqual(runner.sample(raw, "poem_paragraphs"), text.encode()[4096:36864])
        self.assertEqual(runner.sample(b"x"*4096 + b"y"*8192, "plain"), b"y"*8192)
        for invalid in (b"x"*4096, b"<html>"+b"x"*19999, b"\xff"*20000):
            with self.assertRaises(ValueError):
                runner.sample(invalid, "plain")


if __name__ == "__main__":
    unittest.main()
