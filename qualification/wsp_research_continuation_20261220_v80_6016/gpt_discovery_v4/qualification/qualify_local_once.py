"""Finite source-reviewed local qualification; no model/editor/provider calls.

Normal finite numeric oracles, declared-invalid inputs, exact word boundaries,
and local state conflicts only. No crash, timeout, storage-failure, network,
or resource-exhaustion injection. Run once in a new explicit output directory.
"""
from __future__ import annotations

import argparse
from dataclasses import replace
from fractions import Fraction
import hashlib
import io
import json
import math
import os
from pathlib import Path
import platform
import struct
import subprocess
import sys
import time
import unittest


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "source"))
import bounded_dag as dag
import candidate_words as words
import run_graph_once as driver

SEED_SHA = "28ee975e5e73e078b21a9737d9ecb1951b54c0c2b2f922ca574b775a0392fb28"
SEED_PATH = ROOT.parent / "wsp_gpt_discovery_v4_proposal/seed/ORIGINAL_2688.f32le"
OUTPUT = None
EVIDENCE = []


def raw_f32(values):
    return b"".join(struct.pack("<f", x) for x in values)


def input_node(node_id, source):
    return {"id": node_id, "op": "input", "args": [], "attrs": {"name": source}}


def node(node_id, op, args, **attrs):
    return {"id": node_id, "op": op, "args": args, "attrs": attrs}


def capsule(entries):
    # entries: name -> (raw bytes, shape, dtype, role)
    arrays = [{"name": name, "shape": list(shape), "dtype": dtype, "role": role,
               "bytes": len(raw), "sha256": dag.sha(raw)}
              for name, (raw, shape, dtype, role) in entries.items()]
    return dag.canonical({"schema": dag.CAPSULE_SCHEMA,
                          "bindings": {"purpose": "finite-local-qualification-not-target-activations"},
                          "arrays": arrays}), {name: entry[0] for name, entry in entries.items()}


def base_entries(seed=None):
    seed = seed if seed is not None else raw_f32([1.0] * 896 + [2.0] * 896 + [3.0] * 896)
    return {name: (seed[k * 3584:(k + 1) * 3584], (896,), "f32le", "weight")
            for k, name in enumerate(("W_gate", "W_up", "W_down"))}


def program(extra=(), replacement="g"):
    nodes = [input_node("g", "W_gate"), input_node("u", "W_up"), input_node("d", "W_down")]
    nodes += list(extra)
    nodes += [node("go", "f32_round", [replacement]), node("uo", "f32_round", ["u"]),
              node("do", "f32_round", ["d"])]
    return {"schema": dag.PROGRAM_SCHEMA, "nodes": nodes,
            "outputs": {"gate": "go", "up": "uo", "down": "do"}}


def execute(document, entries):
    metadata, inputs = capsule(entries)
    admission = dag.admit(dag.canonical(document), metadata)
    result = dag.evaluate(admission, inputs)
    EVIDENCE.append({"kind": "finite_numeric_fixture", "admission": admission.report(),
                     "execution": json.loads(result.report_json), "trace": result.trace})
    return result, {row["node"]: row for row in result.trace}


def expect_reject(test, code, callback):
    try:
        callback()
    except (dag.Rejected, words.CandidateRejected) as error:
        test.assertEqual(error.code, code)
        EVIDENCE.append({"kind": "declared_invalid_input", "expected": code, "actual": error.code})
    else:
        test.fail("expected rejection: " + code)


def local_images(seed):
    # Actual saved support words in deliberately small synthetic full tensors.
    # These full tensor shapes are NOT Qwen parameter tensors.
    outside = struct.pack("<f", 0.125)
    gate, up, down = seed[:3584], seed[3584:7168], seed[7168:]
    return (
        words.TensorImage("toy_gate", (2, 896), outside * 896 + gate),
        words.TensorImage("toy_up", (2, 896), outside * 896 + up),
        words.TensorImage("toy_down", (896, 2),
                          b"".join(outside + down[i * 4:i * 4 + 4] for i in range(896))),
        words.TensorImage("toy_untouched", (2, 2), outside * 4),
    )


SLICES = (words.Slice("gate", "toy_gate", 0, 1), words.Slice("up", "toy_up", 0, 1),
          words.Slice("down", "toy_down", 1, 1))


class LocalQualification(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.seed = SEED_PATH.read_bytes()
        assert len(cls.seed) == 10752 and dag.sha(cls.seed) == SEED_SHA
        cls.changed = raw_f32([value[0] + 1.0 / 1024 for value in struct.iter_unpack("<f", cls.seed)])
        cls.images = local_images(cls.seed)
        cls.binding = dag.canonical({"scope": "synthetic local tensor state with saved original support only",
                                     "support_sha256": SEED_SHA, "real_model_loaded": False})

    def test_01_original_seed_exact_roundtrip(self):
        actual, _ = execute(program(), base_entries(self.seed))
        self.assertEqual(actual.replacement_f32le, self.seed)

    def test_02_known_array_algebra(self):
        entries = base_entries()
        entries["M"] = (raw_f32([1, 2, 3, 4]), (2, 2), "f32le", "activation")
        entries["V"] = (raw_f32([5, 6]), (2,), "f32le", "diagnostic")
        extra = [input_node("m", "M"), input_node("v", "V"),
                 node("t", "transpose", ["m"]), node("mv", "matmul", ["m", "v"]),
                 node("s0", "slice", ["mv"], axis=0, start=0, stop=1),
                 node("s1", "slice", ["mv"], axis=0, start=1, stop=2),
                 node("cat", "concat", ["s0", "s1"], axis=0),
                 node("st", "stack", ["v", "cat"], axis=0),
                 node("stmean", "mean", ["st"], axis=None, keepdims=False),
                 node("tsum", "sum", ["t"], axis=None, keepdims=False),
                 node("nv", "norm", ["v"], axis=None, keepdims=False),
                 node("a", "add", ["stmean", "tsum"]),
                 node("b", "subtract", ["a", 1.0]),
                 node("c", "divide", ["b", 2.0]),
                 node("e", "add", ["c", "nv"]),
                 node("lift", "multiply", ["g", "e"])]
        _, trace = execute(program(extra, "lift"), entries)
        self.assertEqual(trace["t"]["first_values"], [1.0, 3.0, 2.0, 4.0])
        self.assertEqual(trace["mv"]["first_values"], [17.0, 39.0])
        self.assertEqual(trace["cat"]["first_values"], [17.0, 39.0])
        self.assertEqual(trace["st"]["first_values"], [5.0, 6.0, 17.0, 39.0])
        self.assertEqual(trace["stmean"]["first_values"], [16.75])
        self.assertAlmostEqual(trace["nv"]["first_values"][0], math.sqrt(61), places=13)
        self.assertAlmostEqual(trace["e"]["first_values"][0], 12.875 + math.sqrt(61), places=13)

    def test_03_broadcast_and_axis_reductions(self):
        entries = base_entries()
        entries["M"] = (raw_f32([1, 2, 3, 4]), (2, 2), "f32le", "activation")
        entries["V"] = (raw_f32([10, 20]), (2,), "f32le", "diagnostic")
        extra = [input_node("m", "M"), input_node("v", "V"), node("b", "add", ["m", "v"]),
                 node("s", "sum", ["b"], axis=0, keepdims=True),
                 node("n", "norm", ["s"], axis=1, keepdims=False),
                 node("x", "sum", ["n"], axis=None, keepdims=False),
                 node("lift", "multiply", ["g", "x"])]
        _, trace = execute(program(extra, "lift"), entries)
        self.assertEqual(trace["b"]["first_values"], [11.0, 22.0, 13.0, 24.0])
        self.assertEqual(trace["s"]["shape"], [1, 2])
        self.assertEqual(trace["s"]["first_values"], [24.0, 46.0])
        self.assertAlmostEqual(trace["x"]["first_values"][0], math.hypot(24, 46), places=12)

    def test_04_stable_nonlinearity_and_clamp(self):
        entries = base_entries()
        entries["X"] = (raw_f32([-1000, 0, 1000]), (3,), "f32le", "activation")
        extra = [input_node("x", "X"), node("sg", "sigmoid", ["x"]), node("si", "silu", ["x"]),
                 node("cl", "clamp", ["si"], min=-1.0, max=2.0),
                 node("a", "add", ["sg", "cl"]),
                 node("s", "sum", ["a"], axis=None, keepdims=False),
                 node("lift", "multiply", ["g", "s"])]
        _, trace = execute(program(extra, "lift"), entries)
        self.assertEqual(trace["sg"]["first_values"], [0.0, 0.5, 1.0])
        self.assertEqual(trace["si"]["first_values"], [-0.0, 0.0, 1000.0])
        self.assertEqual(trace["cl"]["first_values"], [-0.0, 0.0, 2.0])
        self.assertEqual(trace["s"]["first_values"], [3.5])

    def test_05_small_ridge_vector_and_matrix_rhs(self):
        entries = base_entries()
        entries["A"] = (raw_f32([2, 0, 0, 3]), (2, 2), "f32le", "diagnostic")
        entries["B"] = (raw_f32([6, 8]), (2,), "f32le", "diagnostic")
        entries["C"] = (raw_f32([6, 3, 8, 4]), (2, 2), "f32le", "diagnostic")
        extra = [input_node("a", "A"), input_node("b", "B"), input_node("c", "C"),
                 node("sv", "solve_ridge_small", ["a", "b"], **{"lambda": 1.0}),
                 node("sm", "solve_ridge_small", ["a", "c"], **{"lambda": 1.0}),
                 node("mv", "mean", ["sv"], axis=None, keepdims=False),
                 node("mm", "mean", ["sm"], axis=None, keepdims=False),
                 node("x", "add", ["mv", "mm"]), node("lift", "multiply", ["g", "x"])]
        _, trace = execute(program(extra, "lift"), entries)
        self.assertEqual(trace["sv"]["first_values"], [2.0, 2.0])
        self.assertEqual(trace["sm"]["first_values"], [2.0, 1.0, 2.0, 1.0])

    def test_06_scaled_norm_avoids_naive_square_overflow(self):
        entries = base_entries()
        entries["X"] = (struct.pack("<dd", 3e200, 4e200), (2,), "f64le", "activation")
        extra = [input_node("x", "X"), node("n", "norm", ["x"], axis=None, keepdims=False),
                 node("d0", "divide", ["n", 5e200]), node("lift", "multiply", ["g", "d0"])]
        _, trace = execute(program(extra, "lift"), entries)
        self.assertAlmostEqual(trace["d0"]["first_values"][0], 1.0, places=14)

    def test_07_reject_duplicate_json_key(self):
        metadata, _ = capsule(base_entries())
        raw = dag.canonical(program()).replace(b'"schema":', b'"schema":"duplicate","schema":', 1)
        expect_reject(self, "DUPLICATE_KEY", lambda: dag.admit(raw, metadata))

    def test_08_reject_declared_structural_errors(self):
        metadata, _ = capsule(base_entries())
        cases = []
        p = program(); p["nodes"][1]["id"] = "g"; cases.append(("DUPLICATE_NODE", p))
        p = program(); p["nodes"][0] = node("g", "add", ["future", 1]); cases.append(("FORWARD_OR_UNKNOWN_REFERENCE", p))
        p = program(); p["nodes"][0]["op"] = "python"; cases.append(("UNKNOWN_OP", p))
        p = program([node("x", "add", ["g", [1, 2]])], "x"); cases.append(("SCALAR_TYPE", p))
        p = program([node("x", "add", ["g", True])], "x"); cases.append(("SCALAR_TYPE", p))
        p = program([node("x", "slice", ["g"], axis=0, start=2, stop=2)], "x"); cases.append(("INTEGER_RANGE", p))
        p = program(); p["outputs"]["gate"] = "g"; cases.append(("OUTPUT_SHAPE_OR_ROUNDING", p))
        p = program([node("dead", "add", ["g", 0])]); cases.append(("DEAD_NODE", p))
        for code, document in cases:
            expect_reject(self, code, lambda p=document: dag.admit(dag.canonical(p), metadata))

    def test_09_reject_node_and_literal_counts(self):
        metadata, _ = capsule(base_entries())
        extra = [node("x0", "add", ["g", 1])]
        extra += [node("x" + str(i), "add", ["x" + str(i - 1), 1]) for i in range(1, 65)]
        expect_reject(self, "LITERAL_COUNT", lambda: dag.admit(dag.canonical(program(extra, "x64")), metadata))
        p = program()
        p["nodes"] = [input_node("a" + str(i), "W_gate") for i in range(129)]
        expect_reject(self, "NODE_COUNT", lambda: dag.admit(dag.canonical(p), metadata))

    def test_10_reject_matmul_budget_before_array_allocation(self):
        metadata = dag.canonical({"schema": dag.CAPSULE_SCHEMA, "bindings": {"synthetic_descriptor_only": True},
            "arrays": [{"name": n, "shape": [450, 450], "dtype": "f32le", "role": "diagnostic",
                        "bytes": 450 * 450 * 4, "sha256": "0" * 64} for n in ("A", "B")]})
        document = {"schema": dag.PROGRAM_SCHEMA,
                    "nodes": [input_node("a", "A"), input_node("b", "B"), node("x", "matmul", ["a", "b"])],
                    "outputs": {label: "x" for label in words.LABELS}}
        expect_reject(self, "MATMUL_WORK", lambda: dag.admit(dag.canonical(document), metadata))

    def test_11_reject_storage_budget_before_array_allocation(self):
        metadata = dag.canonical({"schema": dag.CAPSULE_SCHEMA, "bindings": {"synthetic_descriptor_only": True},
            "arrays": [{"name": "X", "shape": [1024, 1024], "dtype": "f64le", "role": "diagnostic",
                        "bytes": 8 * 1024 * 1024, "sha256": "0" * 64}]})
        nodes = [input_node("x", "X"), node("t", "transpose", ["x"]),
                 node("s", "slice", ["t"], axis=0, start=0, stop=896),
                 node("r", "slice", ["s"], axis=1, start=0, stop=1),
                 node("m", "mean", ["r"], axis=1, keepdims=False), node("o", "f32_round", ["m"])]
        document = {"schema": dag.PROGRAM_SCHEMA, "nodes": nodes, "outputs": {label: "o" for label in words.LABELS}}
        expect_reject(self, "ARRAY_STORAGE", lambda: dag.admit(dag.canonical(document), metadata))

    def test_12_reject_changed_capsule_and_changed_admission(self):
        metadata, inputs = capsule(base_entries())
        admission = dag.admit(dag.canonical(program()), metadata)
        changed = dict(inputs); changed["W_gate"] = raw_f32([0.0] * 896)
        expect_reject(self, "CAPSULE_IDENTITY", lambda: dag.evaluate(admission, changed))
        expect_reject(self, "ADMISSION_CHANGED", lambda: dag.evaluate(replace(admission, matmul_terms=99), inputs))

    def test_13_nonfinite_and_numeric_failures_preserve_partial_trace(self):
        entries = base_entries()
        document = program([node("bad", "divide", ["g", 0.0])], "bad")
        metadata, inputs = capsule(entries)
        admission = dag.admit(dag.canonical(document), metadata)
        with self.assertRaises(dag.EvaluationFailure) as caught:
            dag.evaluate(admission, inputs)
        self.assertEqual(caught.exception.code, "FloatingPointError")
        self.assertEqual([x["node"] for x in caught.exception.trace], ["g", "u", "d"])
        EVIDENCE.append({"kind": "numeric_failure", "code": caught.exception.code,
                         "trace": caught.exception.trace, "costs": caught.exception.costs})
        entries["W_gate"] = (struct.pack("<I", 0x7FC00000) * 896, (896,), "f32le", "weight")
        metadata, inputs = capsule(entries)
        expect_reject(self, "CAPSULE_NONFINITE", lambda: dag.evaluate(dag.admit(dag.canonical(program()), metadata), inputs))

    def test_14_exact_coordinate_boundary(self):
        original = bytes(10752)
        accepted = struct.pack("<f", 0.25) + original[4:]
        proof = words.validate_candidate(original, accepted, words.digest(original))
        self.assertEqual(proof["max_abs_delta_exact"], {"numerator": "1", "denominator": "4"})
        rejected = struct.pack("<I", 0x3E800001) + original[4:]
        expect_reject(self, "COORDINATE_BUDGET", lambda: words.validate_candidate(original, rejected, words.digest(original)))

    def test_15_exact_global_boundary_and_one_subnormal_excess(self):
        original = bytes(10752)
        candidate = struct.pack("<f", 0.25) * 64 + original[256:]
        proof = words.validate_candidate(original, candidate, words.digest(original))
        self.assertEqual(proof["l2_squared_exact"], {"numerator": "4", "denominator": "1"})
        excess = candidate[:256] + struct.pack("<I", 1) + candidate[260:]
        expect_reject(self, "GLOBAL_L2_BUDGET", lambda: words.validate_candidate(original, excess, words.digest(original)))
        EVIDENCE.append({"kind": "exact_l2_boundary", "proof": proof,
                         "rejected_excess_squared_exact": "4 + 2^-298"})

    def test_16_signed_zero_and_smallest_subnormal(self):
        original = bytes(10752)
        negative_zero = struct.pack("<I", 0x80000000) + original[4:]
        proof = words.validate_candidate(original, negative_zero, words.digest(original))
        self.assertEqual((proof["word_changes"], proof["numerical_changes"]), (1, 0))
        subnormal = struct.pack("<I", 1) + original[4:]
        proof = words.validate_candidate(original, subnormal, words.digest(original))
        self.assertEqual(Fraction(int(proof["l2_squared_exact"]["numerator"]),
                                  int(proof["l2_squared_exact"]["denominator"])), Fraction(1, 1 << 298))

    def test_17_nonfinite_candidate_and_original_identity(self):
        original = bytes(10752)
        for bit_pattern in (0x7F800000, 0xFF800000, 0x7FC00001):
            candidate = struct.pack("<I", bit_pattern) + original[4:]
            expect_reject(self, "NONFINITE_F32", lambda c=candidate: words.validate_candidate(original, c, words.digest(original)))
        expect_reject(self, "ORIGINAL_IDENTITY", lambda: words.validate_candidate(self.seed, self.seed, "0" * 64))

    def prepared(self, candidate=None):
        return words.prepare(self.images, SLICES, self.changed if candidate is None else candidate,
                             SEED_SHA, self.binding)

    def test_18_apply_and_restore_all_2688_words_and_outside(self):
        plan = self.prepared()
        model = words.ByteModel(self.images)
        transaction = words.CandidateTransaction(model, plan)
        transaction.apply()
        generation, current, identity = model.snapshot()
        self.assertEqual(generation, 1)
        self.assertEqual(words._support(current, SLICES)[0], self.changed)
        self.assertEqual(words.outside_digest(current, SLICES), words.outside_digest(self.images, SLICES))
        self.assertEqual(json.loads(plan.budget_proof_json)["word_changes"], 2688)
        transaction.restore()
        generation, restored, identity = model.snapshot()
        self.assertEqual(generation, 2)
        self.assertEqual(restored, tuple(sorted(self.images, key=lambda x: x.name)))
        self.assertEqual(identity, words.fingerprint(self.images))
        EVIDENCE.append({"kind": "local_2688_normal_transaction", "events": transaction.events,
                         "real_model_loaded": False, "all_synthetic_full_tensor_bytes_restored": True})

    def test_19_noop_still_has_generation_and_restore(self):
        model = words.ByteModel(self.images)
        plan = self.prepared(self.seed)
        with words.CandidateTransaction(model, plan) as transaction:
            self.assertEqual(model.snapshot()[0], 1)
        self.assertEqual(transaction.state, "RESTORED")
        self.assertEqual(model.snapshot()[0], 2)
        self.assertEqual(model.snapshot()[2], words.fingerprint(self.images))

    def test_20_changed_parent_is_refused_without_write(self):
        model = words.ByteModel(self.images); plan = self.prepared()
        newer = list(self.images)
        newer[-1] = words.TensorImage("toy_untouched", (2, 2), raw_f32([0.25] * 4))
        model.compare_exchange(0, words.fingerprint(self.images), tuple(newer))
        before = model.snapshot()
        expect_reject(self, "PARENT_CHANGED", lambda: words.CandidateTransaction(model, plan).apply())
        self.assertEqual(model.snapshot(), before)

    def test_21_changed_generation_cannot_be_reported_restored(self):
        model = words.ByteModel(self.images); plan = self.prepared()
        transaction = words.CandidateTransaction(model, plan); transaction.apply()
        # A normal explicit generation update with identical candidate bytes
        # demonstrates ABA/generation protection, without injecting a crash.
        generation, current, identity = model.snapshot()
        model.compare_exchange(generation, identity, current)
        before = model.snapshot()
        expect_reject(self, "STALE_STATE", transaction.restore)
        self.assertEqual(transaction.state, "RESTORE_CONFLICT")
        self.assertEqual(model.snapshot(), before)
        self.assertFalse(transaction.events[-1]["restored"])
        EVIDENCE.append({"kind": "normal_generation_conflict", "events": transaction.events})

    def test_22_changed_plan_and_overlapping_support_rejected(self):
        plan = self.prepared()
        forged = replace(plan, candidate_fingerprint="0" * 64)
        expect_reject(self, "PLAN_CHANGED", lambda: words.CandidateTransaction(words.ByteModel(self.images), forged).apply())
        overlap = (SLICES[0], words.Slice("up", "toy_gate", 0, 1), SLICES[2])
        expect_reject(self, "OVERLAPPING_SUPPORT", lambda: words.prepare(self.images, overlap, self.changed, SEED_SHA, self.binding))

    def test_23_normal_once_driver_with_os_limits(self):
        fixture = OUTPUT / "driver_fixture"
        fixture.mkdir()
        inputs_dir = fixture / "inputs"; inputs_dir.mkdir()
        metadata, inputs = capsule(base_entries(self.seed))
        document = dag.canonical(program())
        paths = {"program": fixture / "PROGRAM.json", "capsule_manifest": fixture / "CAPSULE.json",
                 "original_support": fixture / "ORIGINAL.f32le"}
        for key, raw in (("program", document), ("capsule_manifest", metadata), ("original_support", self.seed)):
            driver.write_new(paths[key], raw)
        for name, raw in inputs.items():
            driver.write_new(inputs_dir / (name + ".bin"), raw)
        request = {"schema": "wsp-local-dag-once-request-v1", "purpose": "finite-qualification",
                   "execution_key": "wsp-v4-finite-noop-driver-once", "input_directory": str(inputs_dir),
                   "output_directory": str(fixture / "actual"),
                   "source_sha256": {name: dag.sha((ROOT / "source" / name).read_bytes()) for name in driver.SOURCE_NAMES}}
        for key, path in paths.items():
            raw = path.read_bytes(); request[key] = {"path": str(path), "bytes": len(raw), "sha256": dag.sha(raw)}
        request_path = fixture / "REQUEST.json"; driver.write_new(request_path, driver.encoded(request))
        completed = subprocess.run([sys.executable, "-B", str(ROOT / "source/run_graph_once.py"),
                                    "--request", str(request_path)], capture_output=True, timeout=70)
        driver.write_new(fixture / "LAUNCH_STDOUT", completed.stdout)
        driver.write_new(fixture / "LAUNCH_STDERR", completed.stderr)
        self.assertEqual(completed.returncode, 0, completed.stderr.decode("utf-8", "replace"))
        actual = fixture / "actual"
        self.assertEqual((actual / "CANDIDATE_2688.f32le").read_bytes(), self.seed)
        self.assertTrue(json.loads((actual / "STATUS.json").read_text())["candidate_admitted"])
        # A second capture is refused at create-only admission, before any child.
        with self.assertRaises(FileExistsError):
            driver.freeze_inputs(request_path.read_bytes())
        EVIDENCE.append({"kind": "one_normal_bounded_child", "new_model_calls": 0,
                         "second_child_started": False, "driver_result": json.loads((actual / "STATUS.json").read_text())})

    def test_24_explicit_f32_ties_subnormal_zero_and_overflow(self):
        entries = base_entries()
        values = [1.0 + 2.0 ** -24, 1.0 + 3.0 * 2.0 ** -24, 2.0 ** -150, -0.0] + [0.0] * 892
        entries["W_gate"] = (struct.pack("<896d", *values), (896,), "f64le", "weight")
        actual, _ = execute(program(), entries)
        self.assertEqual(struct.unpack("<4I", actual.replacement_f32le[:16]),
                         (0x3F800000, 0x3F800002, 0, 0x80000000))
        entries["W_gate"] = (struct.pack("<896d", *([1e40] * 896)), (896,), "f64le", "weight")
        metadata, inputs = capsule(entries)
        expect_reject(self, "FloatingPointError", lambda: dag.evaluate(dag.admit(dag.canonical(program()), metadata), inputs))

    def test_25_singular_ridge_has_no_regularizer_retry(self):
        entries = base_entries()
        entries["A"] = (raw_f32([-1, 0, 0, -1]), (2, 2), "f32le", "diagnostic")
        entries["B"] = (raw_f32([1, 1]), (2,), "f32le", "diagnostic")
        extra = [input_node("a", "A"), input_node("b", "B"),
                 node("s", "solve_ridge_small", ["a", "b"], **{"lambda": 1.0}),
                 node("m", "mean", ["s"], axis=None, keepdims=False), node("lift", "multiply", ["g", "m"])]
        metadata, inputs = capsule(entries)
        admission = dag.admit(dag.canonical(program(extra, "lift")), metadata)
        expect_reject(self, "LinAlgError", lambda: dag.evaluate(admission, inputs))


def main():
    global OUTPUT
    parser = argparse.ArgumentParser(); parser.add_argument("--output", required=True, type=Path)
    arguments = parser.parse_args()
    OUTPUT = arguments.output
    if not OUTPUT.is_absolute():
        raise ValueError("absolute new output directory required")
    OUTPUT.mkdir(mode=0o700)
    sources = [ROOT / "source" / name for name in driver.SOURCE_NAMES] + [Path(__file__).resolve()]
    before = {str(path.relative_to(ROOT)): {"bytes": path.stat().st_size, "sha256": dag.sha(path.read_bytes())}
              for path in sources}
    request = {"schema": "wsp-local-finite-qualification-intent-v1", "source_files": before,
               "original_seed_sha256": SEED_SHA, "named_tests": 25, "normal_child_launches_max": 1,
               "model_calls": 0, "editor_calls": 0, "provider_calls": 0,
               "no_fault_or_resource_exhaustion_injection": True, "retry_allowed": False}
    driver.write_new(OUTPUT / "INTENT.json", driver.encoded(request)); driver.sync_directory(OUTPUT)
    started_wall, started_cpu = time.monotonic(), time.process_time()
    stream = io.StringIO()
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(LocalQualification)
    result = unittest.TextTestRunner(stream=stream, verbosity=2).run(suite)
    after = {str(path.relative_to(ROOT)): {"bytes": path.stat().st_size, "sha256": dag.sha(path.read_bytes())}
             for path in sources}
    report = {"schema": "wsp-local-finite-qualification-result-v1", "passed": result.wasSuccessful() and before == after,
              "tests_run": result.testsRun, "failures": len(result.failures), "errors": len(result.errors),
              "source_inputs_unchanged": before == after, "source_files": after,
              "wall_seconds": time.monotonic() - started_wall, "own_process_cpu_seconds": time.process_time() - started_cpu,
              "python": sys.version, "numpy": dag.np.__version__, "platform": platform.platform(),
              "new_target_calls": 0, "new_editor_calls": 0, "provider_calls": 0,
              "scope": "25 named finite local qualifications; normal tiny numeric and synthetic-state fixtures only. "
                       "Not GPT discovery, whole-Qwen validation, native3072 qualification, or universal proof."}
    driver.write_new(OUTPUT / "UNITTEST_OUTPUT.txt", stream.getvalue().encode())
    driver.write_new(OUTPUT / "EVIDENCE.json", driver.encoded(EVIDENCE))
    driver.write_new(OUTPUT / "RESULT.json", driver.encoded(report)); driver.sync_directory(OUTPUT)
    print(json.dumps(report, sort_keys=True))
    return 0 if report["passed"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
