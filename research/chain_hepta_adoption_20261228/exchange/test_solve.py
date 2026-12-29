"""Public, synthetic positive examples for the affine reader writer."""
from fractions import Fraction as Q
import hashlib
import json
from pathlib import Path
import runpy
import struct
import subprocess
import sys
import tempfile
import unittest

SOLVER = Path(__file__).resolve().with_name("solve.py")
ACTIVE = (0, 17, 142, 143)
LABELS = (0, 7, 18)


def rows(person):
    # Three sample types per person, with different class proportions.
    small = Q(1, 1 << 30)
    return [
        (280 + 30*person, (person+1, 4, small, -1), 0),
        (420 - 10*person, (person-2, 2*person, -small, 6), 7),
        (440 - 20*person, (2, -1, 3*small, person+1), 18),
    ]


def packet(records):
    count = sum(n for n, _, _ in records)
    means = [Q(0)]*144
    means[33] = Q(3)
    priors = [Q(0)]*19
    for n, point, label in records:
        for i, x in zip(ACTIVE, point):
            means[i] += Q(n, count)*x
        priors[label] += Q(n, count)
    gram = {}
    targets = {}
    for n, point, label in records:
        delta = {i: x-means[i] for i, x in zip(ACTIVE, point)}
        for i in ACTIVE:
            for j in ACTIVE:
                gram[i,j] = gram.get((i,j), 0) + n*delta[i]*delta[j]
            for k in LABELS:
                targets[i,k] = targets.get((i,k), 0) + n*delta[i]*((k==label)-priors[k])
    upper = [gram.get((i,j), 0) for i in range(144) for j in range(i,144)]
    cross = [targets.get((i,k), 0) for i in range(144) for k in range(19)]
    return struct.pack("<Q13339d", count, *means, *priors, *upper, *cross)


def direct(records):
    # Independent reference from uncentered moment sums, all exact fractions.
    n = sum(k for k, _, _ in records)
    mean = [sum(k*x[i] for k,x,_ in records)/Q(n) for i in range(4)]
    prior = [sum(k for k,_,y in records if y==c)/Q(n) for c in LABELS]
    matrix = []
    for i in range(4):
        row = [sum(k*x[i]*x[j] for k,x,_ in records)-n*mean[i]*mean[j] for j in range(4)]
        variance = row[i]/n
        row[i] += Q(n, 100)*(1 if variance < Q(1, 10**12) else variance)
        row += [sum(k*x[i] for k,x,y in records if y==c)-n*mean[i]*p
                for c,p in zip(LABELS,prior)]
        matrix.append(row)
    # Eliminate the active block of the ridge system in original coordinates.
    for i in range(4):
        pivot = matrix[i][i]
        matrix[i] = [v/pivot for v in matrix[i]]
        for j in range(4):
            if j != i:
                matrix[j] = [v - matrix[j][i]*w for v,w in zip(matrix[j],matrix[i])]
    result = [Q(0)]*(145*19)
    for j,c in enumerate(LABELS):
        for i,k in enumerate(ACTIVE):
            result[19*k+c] = matrix[i][4+j]
        result[144*19+c] = prior[j] - sum(mean[t]*matrix[t][4+j] for t in range(4))
    return result


def identity(blob):
    return hashlib.sha256(blob).hexdigest()


class Solve(unittest.TestCase):
    def test_known_system(self):
        solve = runpy.run_path(str(SOLVER))["solve_spd"]
        matrix = [[4,2,0], [2,10,3], [0,3,5]]
        expected = [[2,1], [0,3], [4,-1]]
        targets = [[sum(a*b for a,b in zip(row,c)) for c in zip(*expected)] for row in matrix]
        actual = solve(matrix, targets)
        for reference, result in zip(expected, actual, strict=True):
            for a,b in zip(reference, result, strict=True):
                self.assertAlmostEqual(a,b,places=13)

    def test_cli_matches_exact_refit(self):
        head = struct.pack("<18d", *range(1,19))
        reference = direct(rows(2)+rows(3)+rows(4))
        expected = head + struct.pack("<2755f", *reference)
        dense = head + struct.pack("<2755d", *struct.unpack_from("<2755f", expected, 144))
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root/"header.bin").write_bytes(head)
            packets = []
            for p in (2,3,4):
                packets.append(packet(rows(p)))
                (root/f"p{p}.bin").write_bytes(packets[-1])
            reply = subprocess.check_output([sys.executable,"-ISBO",str(SOLVER)], cwd=root)
            self.assertEqual(len(reply.splitlines()),1)
            info = json.loads(reply)
            self.assertEqual(info["n"],3420)
            self.assertEqual(info["subjects"],[2,3,4])
            self.assertEqual(info["counts"],[1140]*3)
            self.assertEqual(info["statistics"],list(map(identity,packets)))
            self.assertEqual(info["input_bytes"],320304)
            self.assertEqual(info["bytes"],11164)
            self.assertEqual(info["head"],identity(head))
            self.assertEqual(info["packed"],identity(expected))
            self.assertEqual(info["expanded"],identity(dense))
            self.assertEqual((root/"model.bin").read_bytes(),expected)
            self.assertLess(info["residual"],1e-9)
            self.assertLess(info["packed_residual"],1e-3)
            self.assertLess(info["max_rounding"],1e-6)


if __name__ == "__main__":
    unittest.main()
