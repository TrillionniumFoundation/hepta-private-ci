"""Offline envelope tests with synthetic receipts; never execute scientific code."""
import ast
import base64
import contextlib
import copy
from datetime import datetime, timezone
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

ROOT = Path(__file__).resolve().parent


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encoded(value):
    return (json.dumps(value, sort_keys=True)+"\n").encode()


class Response(io.BytesIO):
    def __init__(self, raw, url):
        super().__init__(raw)
        self.url = url

    def geturl(self):
        return self.url


class VJPCloudEnvelopeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        spec = importlib.util.spec_from_file_location("offline_builder", ROOT/"build_vjp_cloud.py")
        builder = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(builder)
        cls.first_receipt = builder.build()
        cls.payload = (ROOT/"vjp_cloud_entry.py").read_bytes()
        cls.second_receipt = builder.build()
        tree = ast.parse(cls.payload)
        cls.config = ast.literal_eval(tree.body[0].value)
        cls.bundle = ast.literal_eval(tree.body[1].value)
        cls.runtime = (ROOT/"vjp_cloud_runtime.py").read_bytes()
        cls.protocol = json.loads((ROOT/"VJP_QUALIFICATION_PROTOCOL.json").read_bytes())

    def fixture_archive(self, destination, config, mode):
        source_names = config["scientific_source_sha256"]
        files = {"candidate_source/"+name: (ROOT/name).read_bytes() for name in source_names}
        run = dict(completed=True, passed=True, qualification_passed=True, benchmark_requested=False,
            benchmark_passed=None, input_identities_unchanged=True, input_identities_unchanged_at_exit=True,
            physical_configuration_unchanged_at_exit=True, source_unchanged=True,
            source_manifest_sha256=config["source_manifest_sha256"], source_sha256=source_names,
            array_retention_verification=dict(passed=True, logical_case_count=1901, object_count=1))
        forward = dict(protocol_sha256=source_names["QUALIFICATION_PROTOCOL.json"],
            training_archive_sha256=config["inputs"]["training"]["sha256"],
            original_archive_sha256=config["inputs"]["original"]["sha256"],
            decoded_data_keys=["x", "id"], selected_ids=list(range(128)))
        inputs = dict(protocol_sha256=source_names["VJP_QUALIFICATION_PROTOCOL.json"],
            forward_loader_receipt=forward, decoded_data_keys=["x", "id", "target", "label"],
            selected_ids=list(range(128)))
        models = [(seed, arm, epoch) for seed in [1103, 2207, 3301]
                  for arm in ["phase_fixed", "phase_trainable"] for epoch in [0, 4]]
        real = [dict(case=f"real/{seed}/{arm}/epoch_{epoch}/steps_{steps}", passed=True)
                for seed, arm, epoch in models for steps in [0, 1, 4, 8]]
        synthetic = [dict(case=f"synthetic/{body}/steps_{steps}", passed=True)
                     for body in self.protocol["synthetic_kernel"]["bodies"] for steps in [0, 1, 4, 64]]
        kernel = dict(passed=True, real=real, synthetic=synthetic,
                      bridge=[dict(case="bridge/"+r["case"], passed=True) for r in real])
        names = ["repeat", "zero_seed", "row1_only", "permutation",
                 "row_composition", "time_composition", "zero_time"]
        invalid = ["terminal_shape", "margin_shape", "channel_shape", "terminal_nan", "margin_inf",
            "mutable_trace", "owned_readonly_trace", "wrong_signature", "wrong_type", "stage_shape",
            "empty_batch", "cell_epsilon", "cell_gamma", "network_dt", "network_substeps", "network_risk",
            "forward_signature", "forward_network", "scalar_network", "channel_cell", "network_first_cell"]
        structure, differences = [], []
        weights = ["encoder.0.weight", "encoder.0.bias", "encoder.2.weight", "encoder.2.bias",
                   "text_head.weight", "text_head.bias", "image_head.weight", "image_head.bias"]
        active = ["bias_0", "U_1", "bias_1"]
        for key in models:
            prefix = "structure/"+"/".join(map(str, key))
            structure.append(dict(case=prefix, passed=True, trace_unchanged=True, immutable=dict(passed=True),
                checks=[dict(case=prefix+"/"+n, passed=True) for n in names],
                invalid=[dict(case=n, passed=True) for n in invalid]))
            prefix = "finite_difference/"+"/".join(map(str, key))
            directions = dict(kernel=[prefix+"/initial_row_0", prefix+"/initial_row_1"]+
                [prefix+"/kernel_body/"+n for n in active],
                bridge=[prefix+"/bridge_weights/"+n for n in weights]+
                [prefix+"/bridge_body/"+n for n in active]+[prefix+"/bridge_inputs"])
            sections = {}
            for name, cases in directions.items():
                sections[name] = [dict(case=case, passed=True, scaled_errors=[0, 0, 0],
                    stencils=[dict(step=h, sign=sign, value=0.0, error=None, branch_labels_unchanged=True)
                              for h in [2e-5, 1e-5] for sign in [1, -1]]) for case in cases]
            differences.append(dict(model=list(key), passed=True, errors={}, **sections))
        fd = dict(passed=True, planned_directions=204, directions_retained=204, models=differences)
        if mode == "missing_direction":
            differences[0]["kernel"].pop()
        if mode == "missing_invalid":
            structure[0]["invalid"].pop()
        if mode == "unrequested_benchmark":
            run["benchmark_requested"] = True
        if mode == "physics_mutation":
            run["physical_configuration_unchanged_at_exit"] = False
        if mode == "changed_branch":
            differences[0]["kernel"][0]["stencils"][0]["branch_labels_unchanged"] = False
        files.update({"RUN_RECEIPT.json": encoded(run), "INPUT_IDENTITIES.json": encoded(inputs),
            "KERNEL_BRIDGE_RESULTS.json": encoded(kernel),
            "STRUCTURAL_RESULTS.json": encoded(dict(passed=True, models=structure)),
            "FINITE_DIFFERENCE_RESULTS.json": encoded(fd), "ARRAYS.zip": b"synthetic-not-a-real-array-archive",
            "OFFLINE_SYNTHETIC_FIXTURE.txt": b"No scientific arrays or measurements executed.\n"})
        manifest = {name: dict(bytes=len(raw), sha256=sha(raw)) for name, raw in files.items()}
        if mode == "corrupt_manifest":
            manifest["RUN_RECEIPT.json"]["sha256"] = "0"*64
        with zipfile.ZipFile(destination, "w", zipfile.ZIP_DEFLATED) as handle:
            for name, raw in files.items():
                handle.writestr(name, raw)
            handle.writestr("FILE_MANIFEST.json", encoded(dict(files=manifest)))
        capacity = mode != "scientific_capacity"
        return dict(completed=True, passed=capacity, science_passed=True,
            artifact_capacity_admissible=capacity, archive=dict(fits_32MiB=capacity,
                bytes=destination.stat().st_size, sha256=sha(destination.read_bytes())))

    def exercise(self, mode):
        config = copy.deepcopy(self.config)
        input_data = {name: ("offline test "+name).encode() for name in config["inputs"]}
        for name, spec in config["inputs"].items():
            spec.update(bytes=len(input_data[name]), sha256=sha(input_data[name]))
        if mode == "oversize":
            config["artifact_total_byte_limit"] = 1
        source_bundle = self.bundle if mode != "bad_source" else base64.b64encode(b"corrupted").decode()
        calls, preserved = [], {}

        def urlopen(request, timeout):
            calls.append(("download", request.full_url))
            name = next(name for name, spec in config["inputs"].items() if spec["url"] == request.full_url)
            raw = input_data[name]
            if mode == "bad_download":
                raw = b"x"*len(raw)
            return Response(raw, request.full_url)

        def simulated_science(path, run_name):
            calls.append(("synthetic_runner", Path(path).name))
            self.assertEqual(run_name, "__main__")
            self.assertNotIn("--benchmark", sys.argv)
            self.assertEqual(Path(path).name, "qualify_vjp.py")
            self.assertEqual(sys.argv[sys.argv.index("--source-manifest-sha256")+1], config["source_manifest_sha256"])
            output = Path(sys.argv[sys.argv.index("--output")+1])
            output.mkdir()
            print("raw synthetic stdout retained")
            print("raw synthetic stderr retained", file=sys.stderr)
            if mode == "partial_failure":
                (output/"partial.txt").write_bytes(b"exact partial evidence")
                raise SystemExit(7)
            path = output.with_suffix(".zip")
            receipt = self.fixture_archive(path, config, mode)
            preserved["scientific_zip"] = path.read_bytes()
            output.with_suffix(".archive_receipt.json").write_bytes(encoded(receipt))
            if mode == "nonzero_exit":
                raise SystemExit(3)
            if mode == "changed_source":
                (Path(sys.argv[0]).parent/"records.py").write_bytes(b"unexpected change")

        original_zip_class = zipfile.ZipFile

        def controlled_zip(file, mode="r", *args, **kwargs):
            if (mode == "w" and isinstance(file, (str, Path))
                    and Path(file).name == "vectorized_vjp_envelope.tmp" and mode_name == "archive_failure"):
                raise OSError("offline simulated envelope archive failure")
            return original_zip_class(file, mode, *args, **kwargs)

        mode_name = mode
        old_cwd, old_bytecode = Path.cwd(), sys.dont_write_bytecode
        with tempfile.TemporaryDirectory(prefix="hepta_vjp_envelope_test_") as temporary:
            try:
                os.chdir(temporary)
                captured, captured_errors = io.StringIO(), io.StringIO()
                namespace = dict(CONFIG=config, SOURCE_BUNDLE_B64=source_bundle, __name__="__main__")
                exit_code = 0
                with patch.dict(os.environ), patch("urllib.request.urlopen", urlopen), \
                        patch("runpy.run_path", simulated_science), patch("zipfile.ZipFile", controlled_zip), \
                        contextlib.redirect_stdout(captured), contextlib.redirect_stderr(captured_errors):
                    try:
                        exec(compile(self.runtime, "offline_cloud_runtime.py", "exec"), namespace)
                    except SystemExit as error:
                        exit_code = error.code
                status = json.loads(Path("execution_status.json").read_bytes())
                archive_raw = Path("vectorized_vjp_results.zip").read_bytes()
                self.assertEqual(status["artifact_sha256"], sha(archive_raw))
                self.assertEqual(status["artifact_bytes"], len(archive_raw))
                self.assertLess(len(captured.getvalue()), 8192)
                self.assertEqual(json.loads(captured.getvalue().strip().splitlines()[-1]), status)
                for log in ("runner_stdout.txt", "runner_stderr.txt"):
                    self.assertTrue(Path(log).is_file())
                self.assertEqual(Path("runner_stderr.txt").read_text(), captured_errors.getvalue())
                with original_zip_class(io.BytesIO(archive_raw)) as archive:
                    self.assertIsNone(archive.testzip())
                    members = {name: archive.read(name) for name in archive.namelist()}
                if mode != "archive_failure":
                    manifest = json.loads(members["FILE_MANIFEST.json"])["files"]
                    self.assertEqual(set(manifest), set(members)-{"FILE_MANIFEST.json"})
                    for name, identity in manifest.items():
                        self.assertEqual(identity, dict(bytes=len(members[name]), sha256=sha(members[name])))
                for log in ("runner_stdout.txt", "runner_stderr.txt"):
                    if mode != "archive_failure":
                        self.assertEqual(members[log], Path(log).read_bytes())
                return status, members, calls, preserved, exit_code
            finally:
                os.chdir(old_cwd)
                sys.dont_write_bytecode = old_bytecode

    def test_deterministic_payload_and_exact_source_bundle(self):
        self.assertEqual(self.first_receipt, self.second_receipt)
        self.assertEqual(self.payload, (ROOT/"vjp_cloud_entry.py").read_bytes())
        self.assertTrue(self.payload.endswith(self.runtime))
        raw = base64.b64decode(self.bundle, validate=True)
        self.assertEqual(sha(raw), self.config["source_bundle_sha256"])
        with zipfile.ZipFile(io.BytesIO(raw)) as bundle:
            self.assertEqual(set(bundle.namelist()), set(self.config["source_sha256"]))
            for name, expected in self.config["source_sha256"].items():
                self.assertEqual(bundle.read(name), (ROOT/name).read_bytes())
                self.assertEqual(sha(bundle.read(name)), expected)

    def test_complete_fixture_and_bounded_stdout(self):
        status, members, calls, preserved, code = self.exercise("success")
        self.assertTrue(status["completed"])
        self.assertEqual(code, 0)
        self.assertEqual(len(calls), 3)
        self.assertEqual(members["scientific_results.zip"], preserved["scientific_zip"])
        self.assertIn(b"raw synthetic stdout retained", members["runner_stdout.txt"])
        self.assertIn(b"raw synthetic stderr retained", members["runner_stderr.txt"])

    def test_corrupt_embedded_source_rejected_before_download(self):
        status, members, calls, _, code = self.exercise("bad_source")
        self.assertFalse(status["completed"])
        self.assertEqual(code, 1)
        self.assertEqual(calls, [])
        self.assertIn("wrapper_failure_traceback.txt", members)

    def test_download_identity_failure_never_runs_science(self):
        status, _, calls, _, code = self.exercise("bad_download")
        self.assertFalse(status["completed"])
        self.assertEqual(code, 1)
        self.assertEqual([x[0] for x in calls], ["download"])

    def test_nonzero_system_exit_preserves_exact_scientific_zip(self):
        status, members, _, preserved, code = self.exercise("nonzero_exit")
        self.assertFalse(status["completed"])
        self.assertEqual(status["runner_exit_code"], 3)
        self.assertEqual(code, 1)
        self.assertEqual(members["scientific_results.zip"], preserved["scientific_zip"])

    def test_partial_failure_retains_unarchived_outputs(self):
        status, members, _, _, code = self.exercise("partial_failure")
        self.assertFalse(status["completed"])
        self.assertEqual(status["runner_exit_code"], 7)
        self.assertEqual(code, 1)
        self.assertEqual(members["partial_scientific_outputs/partial.txt"], b"exact partial evidence")

    def test_missing_coverage_and_corrupt_manifest_fail_without_pruning(self):
        for mode in ["missing_direction", "missing_invalid", "corrupt_manifest"]:
            with self.subTest(mode=mode):
                status, members, _, preserved, code = self.exercise(mode)
                self.assertFalse(status["completed"])
                self.assertEqual(code, 1)
                self.assertEqual(members["scientific_results.zip"], preserved["scientific_zip"])

    def test_benchmark_physics_and_branch_changes_rejected(self):
        for mode in ["unrequested_benchmark", "physics_mutation", "changed_branch"]:
            with self.subTest(mode=mode):
                status, members, _, preserved, code = self.exercise(mode)
                self.assertFalse(status["completed"])
                self.assertEqual(code, 1)
                self.assertEqual(members["scientific_results.zip"], preserved["scientific_zip"])

    def test_scientific_capacity_failure_cannot_be_promoted_to_pass(self):
        status, members, _, preserved, code = self.exercise("scientific_capacity")
        self.assertFalse(status["completed"])
        self.assertEqual(code, 1)
        self.assertEqual(members["scientific_results.zip"], preserved["scientific_zip"])

    def test_source_mutation_rejected_after_synthetic_runner(self):
        status, members, _, preserved, code = self.exercise("changed_source")
        self.assertFalse(status["completed"])
        self.assertEqual(code, 1)
        self.assertEqual(members["scientific_results.zip"], preserved["scientific_zip"])

    def test_capacity_failure_keeps_exact_results_and_failure_receipt(self):
        status, members, _, preserved, code = self.exercise("oversize")
        self.assertFalse(status["completed"])
        self.assertEqual(code, 1)
        self.assertIn("resource_failure", status)
        self.assertFalse(json.loads(members["WRAPPER_RECEIPT.json"])["completed"])
        self.assertEqual(members["scientific_results.zip"], preserved["scientific_zip"])

    def test_archive_failure_keeps_initial_declared_artifact(self):
        status, members, _, _, code = self.exercise("archive_failure")
        self.assertFalse(status["completed"])
        self.assertEqual(code, 1)
        self.assertEqual(status["artifact_kind"], "initial_status_only_after_archive_failure")
        self.assertEqual(set(members), {"initial_execution_status.json"})


if __name__ == "__main__":
    sys.dont_write_bytecode = True
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(VJPCloudEnvelopeTests)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    receipt = dict(schema="hepta.ndu.hcsn-vectorized.vjp-cloud-offline-tests.v1",
        created_utc=datetime.now(timezone.utc).isoformat(), passed=result.wasSuccessful(),
        tests_run=result.testsRun, failures=len(result.failures), errors=len(result.errors),
        scientific_workload_executed=False, network_access=False,
        fixtures="Synthetic receipts and tiny input byte strings; no model, qualifier, profiler or benchmark is executed.",
        source_sha256={name: sha((ROOT/name).read_bytes()) for name in
            ["test_vjp_cloud_wrapper.py", "vjp_cloud_runtime.py", "build_vjp_cloud.py", "VJP_CLOUD_PROTOCOL.json", "vjp_cloud_entry.py"]})
    (ROOT/"VJP_CLOUD_OFFLINE_TESTS.json").write_text(json.dumps(receipt, indent=2, sort_keys=True)+"\n")
    if not result.wasSuccessful():
        raise SystemExit(1)
