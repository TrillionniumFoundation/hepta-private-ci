"""Bounded cross-function proofs and paired-object/image semantic refutations.

No candidate machine code is loaded or executed. The ordinary Core VM is an
independent finite check of the new source-call expansion, not its proof oracle.
"""
from __future__ import annotations

import copy
from hashlib import sha256
import json
import os
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import patch

import z3

from hepta.hia_program import execute_program, verify_program
from hepta.hia_program_native import compile_program_machine, emit_program_machine
from hepta.hia_safe_core import (ARTIFACT_OBLIGATIONS, SCALAR_CALL_ARTIFACT_PROFILE,
    SCALAR_CALL_LAYOUT, SafeCoreRejected, WIDTHS_V2, _scalar_call_profile, _Theory,
    validate_safe_core_artifact)
from hepta.hia_safe_core_elf import (_ELF, bind_scalar_calls_artifact,
                                   bind_final_image, SafeCoreELFRejected)
from hepta.hia_safe_core_x64 import decode, SafeCoreMachineRejected
from tests.test_hia_program import b, branch, c, f, i, ret
from tools.check_hia_safe_core import check


def repeated_document(typ="u32", *, schema="hepta.hia.program.v8"):
    params = [("x", typ)]
    helper = ([i("bool.not", ["x"], [("v", typ)])] if typ == "bool" else
              [c("one", typ, 1), i("int.add.wrap", ["x", "one"], [("v", typ)])])
    return {"schema": schema, "module": "scalar_calls", "exports": ["entry"], "functions": [
        f("entry", params, [typ], [], [b("entry", params, [
            i("call", ["x"], [("a", typ)], function="helper"),
            i("call", ["a"], [("v", typ)], function="helper"),
        ], ret("v"))]),
        f("helper", params, [typ], [], [b("entry", params, helper, ret("v"))]),
    ]}


def depth_document(depth=4):
    params = [("x", "u8")]
    functions = []
    for index in range(depth):
        name = "fn" + str(index)
        ops = ([i("call", ["x"], [("v", "u8")], function="fn" + str(index + 1))]
               if index + 1 < depth else
               [c("three", "u8", 3), i("int.sub.wrap", ["x", "three"], [("v", "u8")])])
        functions.append(f(name, params, ["u8"], [], [b("entry", params, ops, ret("v"))]))
    return {"schema": "hepta.hia.program.v9", "module": "depth", "exports": ["fn0"],
            "functions": functions}


class ScalarCallProfileTests(unittest.TestCase):
    def test_loader_export_and_internal_function_inventories_cannot_collapse(self):
        for count in (None, 2, 3, 4):
            for index in range(1 if count is None else count):
                with self.subTest(count=count, index=index), \
                        patch("hepta.hia_safe_core_elf._ELF", side_effect=AssertionError("parsed invalid role")), \
                        self.assertRaisesRegex(SafeCoreELFRejected, "distinct"):
                    bind_final_image(b"", b"", b"", "__hia_native_fn_" + str(index),
                                     scalar_call_functions=count)

    def test_strict_source_shape_and_recursion_boundaries(self):
        valid = repeated_document()
        _scalar_call_profile(verify_program(valid))
        variants = []
        missing_export = copy.deepcopy(valid)
        del missing_export["exports"]
        variants.append(missing_export)
        recursive = copy.deepcopy(valid)
        recursive["functions"][1]["blocks"][0]["ops"] = [
            i("call", ["x"], [("v", "u32")], function="entry")]
        variants.append(recursive)
        signed = repeated_document("i32")
        variants.append(signed)
        unreachable = copy.deepcopy(valid)
        unreachable["functions"].append(f("dead", [], ["u32"], [], [
            b("entry", [], [c("zero", "u32", 0)], ret("zero"))]))
        variants.append(unreachable)
        variants.append(depth_document(5))
        branching = copy.deepcopy(valid)
        branching["functions"][1] = f("helper", [("x", "u32")], ["u32"], [], [
            b("entry", [("x", "u32")], [c("yes", "bool", True)],
              branch("yes", ("left", "x"), ("right", "x"))),
            b("left", [("a", "u32")], [], ret("a")),
            b("right", [("z", "u32")], [], ret("z")),
        ])
        variants.append(branching)
        for number, document in enumerate(variants):
            with self.subTest(case=number), self.assertRaises(SafeCoreRejected):
                _scalar_call_profile(verify_program(document))

    def test_finite_expansion_budget_includes_empty_shared_callees(self):
        params = [("x", "u8")]
        functions = []
        for index in range(4):
            ops, result = [], "x"
            if index < 3:
                for call in range(9):
                    out = "r" + str(call)
                    ops.append(i("call", [result], [(out, "u8")], function="f" + str(index + 1)))
                    result = out
            functions.append(f("f" + str(index), params, ["u8"], [], [b("entry", params, ops, ret(result))]))
        document = {"schema": "hepta.hia.program.v8", "module": "expanded_budget",
                    "exports": ["f0"], "functions": functions}
        with self.assertRaisesRegex(SafeCoreRejected, "expansion budget"):
            _scalar_call_profile(verify_program(document))

    def test_source_expansion_matches_vm_and_does_not_capture_authored_names(self):
        document = repeated_document("u8")
        # Use a verifier-generated spelling as an authored input and a different
        # generated spelling as an output. The independent source expansion must
        # preserve each call's lexical environment.
        for fn in document["functions"]:
            fn["params"][0]["name"] = fn["blocks"][0]["params"][0]["name"] = "scalar_call_value_1"
            for op in fn["blocks"][0]["ops"]:
                op["args"] = ["scalar_call_value_1" if arg == "x" else arg for arg in op["args"]]
        checked = verify_program(document)
        fn, blocks, metadata = _scalar_call_profile(checked)
        theory = _Theory(z3, 15000, widths=WIDTHS_V2)
        theory.arguments(fn)
        coverage, abort, value, _ = theory.merge(theory.reference(fn, blocks, None))
        self.assertEqual(metadata["expanded_calls"], 2)
        for number in range(256):
            evaluate = lambda term: z3.simplify(z3.substitute(term,
                (theory.words[0], theory.bv(number | 0xffff0000))))
            self.assertTrue(z3.is_true(evaluate(coverage)))
            self.assertTrue(z3.is_false(evaluate(abort)))
            self.assertEqual(evaluate(value).as_long(),
                             execute_program(checked, "entry", [number])["result"])


class ScalarCallSuppliedArtifactTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        retained = os.environ.get("HIA_SAFE_CORE_CALL_EVIDENCE")
        if retained:
            cls.root = Path(retained)
            cls.root.mkdir(parents=False, exist_ok=False)
        else:
            temporary = tempfile.TemporaryDirectory(prefix="hia-safe-call-data-")
            cls.addClassCleanup(temporary.cleanup)
            cls.root = Path(temporary.name)
        cls.cache = {}

    def artifact(self, name, document):
        if name not in self.cache:
            core = verify_program(document)
            image = emit_program_machine(core)
            directory = self.root / ("build-" + name)
            directory.mkdir()
            final = directory / "candidate.so"
            compile_program_machine(image, program=core, output=final, linker="ld")
            (directory / "core.json").write_bytes(core.canonical_bytes)
            (directory / "candidate.o").write_bytes(image.object_bytes)
            self.cache[name] = core, image, final.read_bytes()
        return self.cache[name]

    def validate(self, core, obj, final, name, *, expected="smt_validated"):
        directory = self.root / name
        directory.mkdir()
        (directory / "core.json").write_bytes(core.canonical_bytes)
        (directory / "candidate.o").write_bytes(obj)
        (directory / "candidate.so").write_bytes(final)
        with patch("hepta.hia_program_native.emit_program_machine", side_effect=AssertionError("producer invoked")), \
                patch("hepta.hia_program_native.compile_program_machine", side_effect=AssertionError("producer invoked")):
            try:
                report = validate_safe_core_artifact(core, obj, final, profile_version=2,
                    artifact_layout=SCALAR_CALL_LAYOUT, timeout_ms=60000,
                    query_directory=directory / "queries")
            except SafeCoreRejected as error:
                if expected != "refuted":
                    raise
                self.assertIsNotNone(error.counterexample)
                report = error.validation
                (directory / "counterexample.json").write_text(json.dumps(error.counterexample, indent=2) + "\n")
        (directory / "validation.json").write_text(json.dumps(report, indent=2) + "\n")
        self.assertEqual(report["status"], expected)
        self.assertEqual(report["profile"], SCALAR_CALL_ARTIFACT_PROFILE)
        self.assertEqual(report["subject"]["object_sha256"], sha256(obj).hexdigest())
        self.assertEqual(report["subject"]["final_image_sha256"], sha256(final).hexdigest())
        self.assertFalse(report["checker"]["producer_reemission_used"])
        if expected == "smt_validated":
            self.assertEqual([(row["name"], row["result"]) for row in report["obligations"]],
                             list(ARTIFACT_OBLIGATIONS))
            self.assertTrue(report["claims"]["exact_nested_call_return_sites_checked"])
            self.assertFalse(report["claims"]["whole_language_soundness_proved"])
            self.assertFalse(report["claims"]["recursive_calls_proved"])
        else:
            self.assertFalse(report["complete"])
            self.assertEqual(report["claims"], {})
            self.assertEqual(report["obligations"][-1]["result"], "sat")
        return report

    def mutate_pair(self, image, final, offset, replacement):
        pair = []
        for data, kind in ((image.object_bytes, 1), (final, 3)):
            elf = _ELF(data, kind)
            changed = bytearray(data)
            at = elf.section(".text")["offset"] + offset
            changed[at:at + len(replacement)] = replacement
            pair.append(bytes(changed))
        return pair

    def test_repeated_helper_all_unsigned_widths_and_dirty_abi_words(self):
        for typ in WIDTHS_V2:
            core, image, final = self.artifact("repeat-" + typ, repeated_document(typ))
            with self.subTest(type=typ):
                proof = self.validate(core, image.object_bytes, final, "proof-repeat-" + typ)
                self.assertEqual(proof["scalar_call_profile"]["expanded_calls"], 2)

    def test_existing_direct_call_encoder_independently_checks_the_source_expansion(self):
        # This pre-existing Core-to-Core checker symbolically executes ORIGINAL
        # calls; it does not use the new hygienic expansion to interpret them.
        from hepta.hia_scalar_call_validation import _Calls, _closure, validate_scalar_calls
        documents = [repeated_document(typ) for typ in WIDTHS_V2]
        documents.append(depth_document())
        directory = self.root / "independent-source-call-checks"
        directory.mkdir()

        def compare(before, after, label):
            checked = [verify_program(before), verify_program(after)]
            closures = [_closure(program.as_dict(), expanded["name"]) for program in checked]
            selected = [functions[expanded["name"]] for functions, _ in closures]
            encoder = _Calls(z3)
            inputs = [encoder.input(n, p["type"]) for n, p in enumerate(selected[0]["params"])]
            encoded, incomplete = [], []
            for function, (functions, graphs) in zip(selected, closures):
                encoder.configure(functions, graphs)
                encoded.append(encoder.function(function, inputs, *graphs[function["name"]]))
                incomplete.extend(encoder.incomplete)
            (left_tag, left), (right_tag, right) = encoded
            solver = z3.Solver(ctx=encoder.context)
            solver.set(timeout=10000)
            solver.add(z3.Or(encoder.any(incomplete), left_tag < 0, right_tag < 0,
                left_tag != right_tag, z3.And(left_tag == 0, right_tag == 0,
                                            encoder.any([a != b for a, b in zip(left, right)]))))
            query = solver.sexpr() + "\n(check-sat)\n"
            (directory / (label + ".smt2")).write_text(query)
            result = {"check": "unit-level independent direct-call encoder crosscheck",
                      "before_sha256": checked[0].sha256, "after_sha256": checked[1].sha256,
                      "solver_result": str(solver.check()), "native_refinement_claimed": False}
            if result["solver_result"] == "sat":
                model = solver.model()
                arguments = [encoder.concrete(model, value, p["type"])
                             for value, p in zip(inputs, selected[0]["params"])]
                result["counterexample"] = {"arguments": arguments,
                    "before": execute_program(checked[0], expanded["name"], arguments)["result"],
                    "after": execute_program(checked[1], expanded["name"], arguments)["result"]}
            (directory / (label + ".json")).write_text(json.dumps(result, indent=2) + "\n")
            return result

        for index, document in enumerate(documents):
            core = verify_program(document)
            expanded, _, _ = _scalar_call_profile(core)
            after = {"schema": document["schema"], "module": "independent_expansion",
                     "exports": [expanded["name"]], "functions": [expanded]}
            result = compare(core, after, str(index))
            with self.subTest(case=index):
                self.assertEqual(result["solver_result"], "unsat", result)
        # Its older public v1-v7 contract is not widened by this unit-level
        # formula comparison. Preserve the actual v8/v9 source versions.
        public = validate_scalar_calls(core, after, function=expanded["name"])
        self.assertEqual(public["status"], "unknown")
        self.assertEqual(public["reason"], "public_primitive_scalar_function_required")
        wrong = copy.deepcopy(after)
        constant = wrong["functions"][0]["blocks"][0]["ops"][0]
        self.assertEqual(constant["op"], "const")
        constant["attrs"]["value"] += 1
        refused = compare(core, wrong, "refuted-expansion")
        self.assertEqual(refused["solver_result"], "sat", refused)
        self.assertNotEqual(refused["counterexample"]["before"], refused["counterexample"]["after"])

    def test_four_nested_functions_with_entry_last_in_symbol_order(self):
        document = depth_document()
        document["functions"] = list(reversed(document["functions"]))
        core, image, final = self.artifact("four", document)
        proof = self.validate(core, image.object_bytes, final, "proof-four")
        self.assertEqual(proof["scalar_call_profile"]["entry"], "fn0")
        self.assertEqual(proof["scalar_call_profile"]["expanded_calls"], 3)

    def test_six_arguments_are_simultaneously_bound_and_permuted(self):
        params = [("x" + str(n), "u32") for n in range(6)]
        names = [name for name, _ in params]
        document = {"schema": "hepta.hia.program.v8", "module": "permutation", "exports": ["entry"],
                    "functions": [
            f("entry", params, ["u32"], [], [b("entry", params, [
                i("call", list(reversed(names)), [("answer", "u32")], function="combine"),
            ], ret("answer"))]),
            f("combine", params, ["u32"], [], [b("entry", params, [
                i("int.sub.wrap", ["x0", "x5"], [("difference", "u32")]),
                i("bit.xor", ["difference", "x2"], [("answer", "u32")]),
            ], ret("answer"))]),
        ]}
        core, image, final = self.artifact("permutation", document)
        self.validate(core, image.object_bytes, final, "proof-permutation")

    def test_callee_checked_abort_and_unconditional_trap_propagate(self):
        for unconditional in (False, True):
            params = [("x", "u64")]
            doc = {"schema": "hepta.hia.program.v9", "module": "trap_call", "exports": ["entry"],
                   "functions": [
                f("entry", params, ["u8"], ["trap"], [b("entry", params, [
                    i("call", ["x"], [("v", "u8")], function="narrow"),
                    c("one", "u8", 1), i("int.add.wrap", ["v", "one"], [("answer", "u8")]),
                ], ret("answer"))]),
                f("narrow", params, ["u8"], ["trap"], [b("entry", params,
                    [] if unconditional else [i("int.cast", ["x"], [("value", "u8")], mode="checked")],
                    {"op": "trap", "code": "user"} if unconditional else ret("value"))]),
            ]}
            name = "trap" if unconditional else "checked"
            core, image, final = self.artifact(name, doc)
            self.validate(core, image.object_bytes, final, "proof-" + name)

    def test_original_profiles_and_nonexplicit_calls_layout_stay_closed(self):
        core, image, final = self.artifact("closed", repeated_document())
        for version in (1, 2, 3):
            with self.subTest(default=version), self.assertRaises(SafeCoreRejected):
                validate_safe_core_artifact(core, image.object_bytes, final, profile_version=version)
        for version in (1, 3):
            with self.subTest(layout=version), self.assertRaises(SafeCoreRejected):
                validate_safe_core_artifact(core, image.object_bytes, final, profile_version=version,
                                           artifact_layout=SCALAR_CALL_LAYOUT)

    def test_joint_callee_add_to_sub_mutation_is_semantically_refuted(self):
        core, image, final = self.artifact("mutate", repeated_document())
        offsets = [at for at, op in decode(image.text_bytes).items() if op.op == "add" and op.args == (0, 1)]
        self.assertEqual(len(offsets), 1)
        obj, changed = self.mutate_pair(image, final, offsets[0], bytes.fromhex("4829c8"))
        proof = self.validate(core, obj, changed, "refute-callee-sub", expected="refuted")
        self.assertEqual(proof["obligations"][-1]["name"], "core_to_final_image_return_abort_and_caller_bytes")

    def test_joint_callee_stack_escape_is_refuted(self):
        core, image, final = self.artifact("stack", repeated_document())
        instructions = decode(image.text_bytes)
        stores = [at for at, op in instructions.items() if op.op == "store" and op.args[:2] == (5, -8)]
        self.assertTrue(stores)
        at = stores[0]
        original = image.text_bytes[at:at + instructions[at].size]
        self.assertEqual(len(original), 7)
        obj, changed = self.mutate_pair(image, final, at, original[:3] + struct.pack("<i", 4096))
        proof = self.validate(core, obj, changed, "refute-stack-escape", expected="refuted")
        self.assertEqual(proof["obligations"][-1]["name"], "machine_memory_access_bounds")

    def test_relocated_machine_recursion_is_rejected(self):
        core, image, final = self.artifact("recursion", repeated_document())
        objelf = _ELF(image.object_bytes, 1)
        symbols = objelf.symbols(".symtab")
        root_index = next(n for n, row in enumerate(symbols) if row["name"] == "__hia_native_fn_0")
        helper_index = next(n for n, row in enumerate(symbols) if row["name"] == "__hia_native_fn_1")
        rel = objelf.section(".rela.text")
        changed_obj, changed_final = bytearray(image.object_bytes), bytearray(final)
        finalelf = _ELF(final, 3)
        text = finalelf.section(".text")
        for index in range(0, rel["size"], 24):
            offset, info, addend = struct.unpack_from("<QQq", rel["data"], index)
            if info >> 32 == helper_index:
                struct.pack_into("<Q", changed_obj, rel["offset"] + index + 8, root_index << 32 | 4)
                target = symbols[root_index]["value"]
                struct.pack_into("<i", changed_final, text["offset"] + offset, target - offset - 4)
                break
        obj, supplied = bytes(changed_obj), bytes(changed_final)
        # The new pair still satisfies exact ELF relocation identity. Its
        # executable call graph is rejected by the independent machine model.
        bind_scalar_calls_artifact(obj, supplied, "entry", 2)
        directory = self.root / "reject-machine-recursion"
        directory.mkdir()
        (directory / "candidate.o").write_bytes(obj)
        (directory / "candidate.so").write_bytes(supplied)
        with self.assertRaisesRegex(SafeCoreMachineRejected, "recursive machine call") as caught:
            validate_safe_core_artifact(core, obj, supplied, profile_version=2,
                                       artifact_layout=SCALAR_CALL_LAYOUT)
        (directory / "rejection.json").write_text(json.dumps({"error": str(caught.exception)}) + "\n")

    def test_public_checker_requires_explicit_layout_and_retains_its_scope(self):
        core, image, final = self.artifact("public", repeated_document())
        inputs = self.root / "build-public"
        refused = check(inputs / "core.json", inputs / "candidate.o", inputs / "candidate.so",
                        self.root / "public-default", profile_version=2)
        self.assertFalse(refused["ok"])
        passed = check(inputs / "core.json", inputs / "candidate.o", inputs / "candidate.so",
                       self.root / "public-calls", profile_version=2, artifact_layout=SCALAR_CALL_LAYOUT)
        self.assertTrue(passed["ok"], passed)
        self.assertFalse(passed["compiler_invoked"])
        self.assertFalse(passed["native_execution_observed"])
        self.assertEqual(passed["validation"]["subject"]["artifact_layout"], SCALAR_CALL_LAYOUT)


if __name__ == "__main__":
    unittest.main()
