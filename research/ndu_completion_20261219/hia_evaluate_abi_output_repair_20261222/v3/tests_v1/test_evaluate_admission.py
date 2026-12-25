"""Admission regressions against the real fixed service methods and validators.

Context/artifact/lease lookup is a fixture; every child runner is prohibited or
replaced with a literal response. These tests do not execute Core or Native.
"""
from copy import deepcopy
import unittest
from unittest.mock import patch

from hepta import hia_agent_buffers as buffers
from hepta import hia_agent_runner as runner
from hepta.hia_agent_contract import WORKLOAD_SCHEMA, validate
from hepta.hia_agent_service import HIAAgentService
from hepta.hia_agent_store import AgentRejected
from abi_output_support import FUNCTION, SIGNATURE, PINS, fixture, service_fixture


class StopBeforeChild(Exception):
    pass


class AdmissionTests(unittest.TestCase):
    def test_original_twelve_exact_u64_arguments(self):
        workload = fixture("workload_positive_12.json")
        self.assertEqual(len(workload["cases"]), 12)
        validate(workload, WORKLOAD_SCHEMA, "workload")
        for case in workload["cases"]:
            with self.subTest(case=case["arguments"]):
                self.assertEqual(buffers.validate_arguments(SIGNATURE, case["arguments"]), 0)
                self.assertEqual(buffers.validate_cases({FUNCTION: SIGNATURE}, [case]), 0)

    def test_four_original_negatives_reject_before_either_runner(self):
        names = [name for name in PINS if name != "workload_positive_12.json"]
        self.assertEqual(len(names), 4)
        for name in names:
            with self.subTest(name=name):
                workload = fixture(name)
                # JSON Schema alone admits these; exact scalar typing rejects.
                validate(workload, WORKLOAD_SCHEMA, "workload")
                fake, args, _metas, lease = service_fixture(workload)
                with patch.object(runner, "run_reference_batch") as reference, \
                     patch.object(runner, "run_native_batch") as native:
                    with self.assertRaises(AgentRejected) as raised:
                        HIAAgentService._hia_evaluate(fake, args)
                    self.assertEqual(raised.exception.code, "E_HIA_ARGUMENTS")
                    self.assertEqual(raised.exception.phase, "admission")
                    error = HIAAgentService._error(fake, "fixture", raised.exception)
                    self.assertEqual(error["status"], "rejected")
                    self.assertEqual(error["error"]["code"], "E_HIA_ARGUMENTS")
                    with self.assertRaises(AgentRejected) as invoked:
                        HIAAgentService.invoke_lease(fake, lease, FUNCTION,
                                                    workload["cases"][0]["arguments"])
                    self.assertEqual(invoked.exception.code, "E_HIA_ARGUMENTS")
                    self.assertEqual(invoked.exception.phase, "admission")
                    reference.assert_not_called()
                    native.assert_not_called()
                self.assertEqual(fake.store.rows, [])

    def test_evaluate_validates_both_retained_signature_objects(self):
        workload = fixture("workload_positive_12.json")
        fake, args, metas, _lease = service_fixture(workload)
        seen, original = [], buffers.validate_cases
        def guarded(signatures, cases):
            seen.append(signatures)
            return original(signatures, cases)
        def first_reference(*_args, **_kwargs):
            self.assertEqual(len(seen), 2)
            self.assertIs(seen[0], metas[0]["signatures"])
            self.assertIs(seen[1], metas[1]["signatures"])
            raise StopBeforeChild()
        with patch.object(buffers, "validate_cases", side_effect=guarded), \
             patch.object(runner, "run_reference_batch", side_effect=first_reference) as reference, \
             patch.object(runner, "run_native_batch") as native:
            with self.assertRaises(StopBeforeChild):
                HIAAgentService._hia_evaluate(fake, args)
            reference.assert_called_once()
            native.assert_not_called()

    def test_candidate_guard_failure_cannot_start_reference(self):
        fake, args, _metas, _lease = service_fixture(fixture("workload_positive_12.json"))
        original, calls = buffers.validate_cases, []
        def guarded(signatures, cases):
            calls.append(signatures)
            if len(calls) == 2:
                raise AgentRejected("E_HIA_ARGUMENTS", "literal candidate guard failure")
            return original(signatures, cases)
        with patch.object(buffers, "validate_cases", side_effect=guarded), \
             patch.object(runner, "run_reference_batch") as reference, \
             patch.object(runner, "run_native_batch") as native:
            with self.assertRaises(AgentRejected) as raised:
                HIAAgentService._hia_evaluate(fake, args)
            self.assertEqual(raised.exception.code, "E_HIA_ARGUMENTS")
            self.assertEqual(len(calls), 2)
            reference.assert_not_called()
            native.assert_not_called()

    def test_mismatched_retained_abi_rejects_without_children(self):
        fake, args, metas, _lease = service_fixture(fixture("workload_positive_12.json"))
        metas[1]["signatures"][FUNCTION]["params"][0] = "i64"
        with patch.object(runner, "run_reference_batch") as reference, \
             patch.object(runner, "run_native_batch") as native:
            with self.assertRaises(AgentRejected) as raised:
                HIAAgentService._hia_evaluate(fake, args)
            self.assertEqual(raised.exception.code, "E_HIA_ABI")
            reference.assert_not_called()
            native.assert_not_called()

    def test_invoke_clones_arguments_and_exposes_ordinary_stream_receipt(self):
        workload = fixture("workload_positive_12.json")
        fake, _args, _metas, lease = service_fixture(workload)
        caller_args = deepcopy(workload["cases"][0]["arguments"])
        expected_args = tuple(caller_args)
        def observed(_data, _signatures, cases, **options):
            caller_args[0] = 0
            self.assertEqual(tuple(cases[0]["arguments"]), expected_args)
            output = options["_output_retainer"](b"literal reply", b"literal diagnostic", {
                "pipes_drained": True, "returncode": 0})
            return {"status": "returned", "termination_confirmed": True,
                    "report": {"observations": [{"status": "returned", "values": [7]}]},
                    "process_output": output}
        with patch.object(runner, "run_native_batch", side_effect=observed):
            answer = HIAAgentService.invoke_lease(fake, lease, FUNCTION, caller_args)
        self.assertEqual(answer["values"], [7])
        self.assertTrue(answer["process_output"]["complete"])
        record = fake.store.receipt(answer["process_output"]["receipt"])
        self.assertEqual(record["binding"]["lease"], lease)
        self.assertEqual(record["streams"]["stderr"]["retained_bytes"], 18)

    def test_scalar_boundary_types_arity_and_unknown_entry(self):
        for value in (0, 2**64 - 1):
            self.assertEqual(buffers.validate_arguments(SIGNATURE, [value, 0, 0]), 0)
        for value in (-1, 2**64, True, False, 0.0, None, "0"):
            with self.subTest(value=repr(value)):
                with self.assertRaises(AgentRejected) as raised:
                    buffers.validate_arguments(SIGNATURE, [value, 0, 0])
                self.assertEqual(raised.exception.code, "E_HIA_ARGUMENTS")
        for args in ([0, 0], [0, 0, 0, 0], {"0": 0}):
            with self.assertRaises(AgentRejected):
                buffers.validate_arguments(SIGNATURE, args)
        with self.assertRaises(AgentRejected) as raised:
            buffers.validate_cases({}, [{"function": FUNCTION, "arguments": [0, 0, 0]}])
        self.assertEqual(raised.exception.code, "E_HIA_ABI")


if __name__ == "__main__":
    unittest.main()
