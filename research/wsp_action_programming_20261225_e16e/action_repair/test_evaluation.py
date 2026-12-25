from fractions import Fraction
import hashlib
import io
import json
import unittest
import warnings
import zipfile

from evaluate_actions import load_fit, verify_case


class EvaluationIdentityTest(unittest.TestCase):
    def bundle(self, source="source", duplicate=False):
        protocol = {"candidate_scopes": ["root", "teacher_support", "teacher_support_no_extra_features"]}
        contract = {"fit_source_sha256": "source", "fit_input_sha256": "input", "action_protocol_sha256": "protocol",
                    "fit_solver_sha256": "solver", "fit_runner_sha256": "runner"}
        lineage = {**protocol, "input_sha256": "input", "protocol": {"sha256": "protocol"},
                   "solver": {"sha256": "solver"}, "runner": {"sha256": "runner"}}
        parameters = bytes(159 * 8)
        arms = {scope + "_" + method: {"sha256": hashlib.sha256(parameters).hexdigest()}
                for scope in protocol["candidate_scopes"] for method in ("direct", "adam")}
        stream = io.BytesIO()
        with warnings.catch_warnings(), zipfile.ZipFile(stream, "w") as archive:
            warnings.simplefilter("ignore", UserWarning)
            archive.writestr("PROTOCOL.json", json.dumps(lineage))
            archive.writestr("RESULT.json", json.dumps({"completed": True, "source_sha256": source, "arms": arms}))
            for label in arms:
                archive.writestr(label + ".f64le", parameters)
            if duplicate:
                archive.writestr("RESULT.json", "{}")
        stream.seek(0)
        return stream, contract, protocol

    def test_correct_self_consistent_fixture_is_read(self):
        stream, contract, protocol = self.bundle()
        self.assertEqual(len(load_fit(stream, Fraction(1), contract, protocol)), 6)

    def test_self_consistent_wrong_origin_is_refused(self):
        stream, contract, protocol = self.bundle(source="different-scientific-source")
        with self.assertRaises(AssertionError):
            load_fit(stream, Fraction(1), contract, protocol)

    def test_duplicate_result_member_is_refused(self):
        stream, contract, protocol = self.bundle(duplicate=True)
        with self.assertRaises(AssertionError):
            load_fit(stream, Fraction(1), contract, protocol)

    def test_reordered_case_identity_is_refused(self):
        case = {"name": "world_0", "world": {"sha256": "world"}, "features": {"sha256": "features"}}
        saved = {**case, "teacher_actions_hex": "00"}
        verify_case(case, {"name": "world_0"}, saved, [(0, Fraction(0))])
        with self.assertRaises(AssertionError):
            verify_case(case, {"name": "world_1"}, saved, [(0, Fraction(0))])


if __name__ == "__main__":
    unittest.main()
