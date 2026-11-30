"""Four manufactured controls only. No original files or graph/model calls."""
from fractions import Fraction
import copy
import hashlib
import io
import json
import struct
import unittest
import zipfile

import inner_primal as P
import input_binding as B


def packed(values):
    return struct.pack("<" + "d" * len(values), *values)


def vector(entries=None):
    out = [0.0] * 147
    for i, value in (entries or {}).items():
        out[i] = value
    return out


def check(rows, rhs, q, p, **kwargs):
    return P.certify(packed([v for row in rows for v in row]), packed(rhs),
                     packed(q), packed(p), len(rows), **kwargs)


def fixture_npy(payload, shape):
    header = repr({"descr": "<f8", "fortran_order": False, "shape": tuple(shape)}).encode()
    header += b" " * (-(10 + len(header) + 1) % 64) + b"\n"
    return b"\x93NUMPY\x01\x00" + struct.pack("<H", len(header)) + header + payload


def fixture_npz(items):
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, (payload, shape) in items.items():
            archive.writestr(name + ".npy", fixture_npy(payload, shape))
    specs = {name: {"shape": list(shape), "sha256": hashlib.sha256(payload).hexdigest()}
             for name, (payload, shape) in items.items()}
    return stream.getvalue(), specs


def binding_fixture():
    matrix, ms = fixture_npz({
        "matrix": (b"\0" * (657 * 147 * 8), (657, 147)),
        "inner": (b"\0" * (657 * 8), (657,)),
        "outer": (b"\0" * (657 * 8), (657,)),
        "parent_q": (packed(vector({0: 4.0})), (3, 49)),
    })
    vectors, vs = fixture_npz({
        "point": (packed(vector({0: 1.0})), (147,)),
        "multipliers": (b"\0" * (657 * 8), (657,)),
    })
    rhs, rs = fixture_npz({
        "inner": (b"\0" * (657 * 8), (657,)),
        "outer": (b"\0" * (657 * 8), (657,)),
    })
    ids = [{"node": i, "winner": 1, "rival": 0} for i in range(657)]
    binding = {
        "original_cell_protocol_sha256": "0" * 64,
        "row_identity_sha256": hashlib.sha256(B.canonical(ids)).hexdigest(),
    }
    system = {
        "fit": 53, "rows": 657, "dimensions": 147, "dense_matrix_saved": False,
        "matrix_sha256": ms["matrix"]["sha256"],
        "inner_rhs_sha256": ms["inner"]["sha256"],
        "outer_rhs_sha256": ms["outer"]["sha256"],
        "method_sha256": binding["original_cell_protocol_sha256"],
        "identities": ids, "worlds": [{} for _ in range(32)],
        "rhs_archive": B.pin(rhs),
    }
    old = {
        "status": "EXACT_OUTER_CELL_EXCLUDED", "stage": "INNER_NUMERICAL_SOLVE",
        "candidate_created": False, "work": {"affine_rows": 657, "solvers": {
            "inner": {"returned_vectors_artifact": B.pin(vectors)}}},
    }
    blobs = {
        "matrix": matrix, "vectors": vectors, "rhs": rhs,
        "system": B.canonical(system), "original_result": B.canonical(old),
    }
    protocol = {"input_files": {k: B.pin(v) for k, v in blobs.items()},
                "matrix_arrays": ms, "vector_arrays": vs, "rhs_arrays": rs,
                "binding": binding}
    return blobs, protocol


class Controls(unittest.TestCase):
    def test_delta_sign_and_two_domains(self):
        q, p = vector({0: 4.0}), vector({0: 1.0})
        before = packed(p)
        result = check([vector({0: 1.0}), vector({0: -1.0})], [1.0, -1.0], q, p)
        self.assertEqual(result["B0"], Fraction(2))
        self.assertEqual(result["original_radius_squared"], Fraction(4))
        self.assertEqual(result["raw_delta"]["norm_squared"], Fraction(1))
        self.assertEqual(result["private"]["raw_slacks"], (Fraction(0), Fraction(0)))
        self.assertEqual(result["private"]["represented_slacks"], (Fraction(0), Fraction(0)))
        self.assertEqual(struct.unpack("<147d", result["private"]["represented_Q_f64"])[0], 5.0)
        self.assertTrue(result["original_ball_recorded_inner_feasible"])
        self.assertEqual(packed(p), before)
        self.assertEqual(result["work"]["represented_additions"], 147)
        self.assertEqual(result["work"]["two_systems_exact_products_completed"], 588)
        small = float.fromhex("0x1p-54")
        boundary = check([vector({0: 1.0})], [0.5], vector({0: 1.0}),
                         vector({0: 0.5, 1: small}))
        self.assertTrue(boundary["recorded_inner_feasible_in_B0_coordinate_domain"])
        self.assertFalse(boundary["recorded_inner_feasible_in_B0_l2_domain"])
        outside = check([vector({0: 1.0})], [0.0], vector({0: 1.0}), vector({0: 1.0}))
        self.assertTrue(outside["represented_delta"]["all_inner_slacks_nonnegative"])
        self.assertFalse(outside["recorded_inner_feasible_in_B0_coordinate_domain"])

    def test_representation_and_exact_rounding_boundaries(self):
        p = vector({0: float.fromhex("0x1p-53")})
        result = check([vector({0: 1.0})], [float.fromhex("0x1p-54")],
                       vector({0: 1.0}), p)
        self.assertTrue(result["raw_delta"]["all_inner_slacks_nonnegative"])
        self.assertFalse(result["represented_delta"]["all_inner_slacks_nonnegative"])
        self.assertEqual(result["private"]["represented_delta"][0], Fraction(0))
        self.assertEqual(result["private"]["represented_slacks"][0], -Fraction(1, 1 << 54))
        self.assertEqual(P.round_binary64(Fraction(1) + Fraction(1, 1 << 53)),
                         0x3ff0000000000000)
        self.assertEqual(P.round_binary64(Fraction(1) + Fraction(3, 1 << 53)),
                         0x3ff0000000000002)
        self.assertEqual(P.round_binary64(Fraction(1, 1 << 1075)), 0)
        self.assertEqual(P.round_binary64(Fraction(3, 1 << 1075)), 2)
        self.assertEqual(P.round_binary64(-Fraction(1, 1 << 1075)), P.SIGN)
        self.assertEqual(P.round_binary64(Fraction((1 << 53) - 1, 1 << 1075)), 1 << 52)
        self.assertEqual(P.add_binary64(P.SIGN, P.SIGN), P.SIGN)
        self.assertEqual(P.add_binary64(1, P.SIGN | 1), 0)
        self.assertEqual(P.add_binary64(P.SIGN, 0), 0)

    def test_complete_original_interface_with_public_fixture(self):
        blobs, protocol = binding_fixture()
        payloads = B.authenticate(blobs, protocol)
        self.assertEqual(payloads["rows"], 657)
        self.assertEqual(len(payloads["matrix"]), 657 * 147 * 8)
        self.assertEqual(payloads["point"], packed(vector({0: 1.0})))
        self.assertFalse(payloads["source_numeric_conditions_requalified"])
        bad = dict(blobs)
        bad["vectors"] = bad["vectors"][:-1] + bytes([bad["vectors"][-1] ^ 1])
        with self.assertRaises(ValueError):
            B.authenticate(bad, protocol)
        bad = dict(blobs)
        old = json.loads(bad["original_result"])
        old["stage"] = "OUTER_PROOF_ONLY_NUMERICAL_SOLVE"
        bad["original_result"] = B.canonical(old)
        revised = copy.deepcopy(protocol)
        revised["input_files"]["original_result"] = B.pin(bad["original_result"])
        with self.assertRaises(ValueError):
            B.authenticate(bad, revised)
        with self.assertRaises(ValueError):
            B.authenticate({k: v for k, v in blobs.items() if k != "rhs"}, protocol)

    def test_rejection_and_completed_prefix_are_not_success(self):
        for word in (0x7ff0000000000000, 0x7ff8000000000000, True):
            with self.assertRaises(ValueError):
                P.rational_word(word)
        with self.assertRaises(OverflowError):
            P.add_binary64(0x7fefffffffffffff, 0x7fefffffffffffff)
        audit = {}
        def stop_after_one_row():
            if audit.get("rows_completed") == 1:
                raise TimeoutError("manufactured cooperative budget")
        with self.assertRaises(TimeoutError):
            check([vector({0: 1.0}), vector({0: -1.0})], [1.0, -1.0],
                  vector({0: 4.0}), vector({0: 1.0}),
                  budget=stop_after_one_row, audit=audit)
        self.assertEqual(audit["status"], "FAILED_PREFIX")
        self.assertEqual(audit["rows_completed"], 1)
        self.assertEqual(audit["exact_products"], 294)
        self.assertEqual(audit["represented_additions_attempted"], 147)
        self.assertEqual(audit["raw_slacks"], [Fraction(0)])
        empty = {}
        with self.assertRaises(ValueError):
            P.certify(b"", b"", b"", b"", 0, audit=empty)
        self.assertEqual(empty["rows_completed"], 0)
        self.assertEqual(empty["status"], "FAILED_PREFIX")


if __name__ == "__main__":
    unittest.main()
