import contextlib
import importlib.util
import io
import json
import pathlib
import subprocess
import sys
import tempfile
import unittest

MODULE_PATH = pathlib.Path(__file__).with_name("scale_matrix.py")
spec = importlib.util.spec_from_file_location("scale_matrix", MODULE_PATH)
assert spec and spec.loader
scale_matrix = importlib.util.module_from_spec(spec)
spec.loader.exec_module(scale_matrix)


class ScaleMatrixTests(unittest.TestCase):
    def test_plan_contains_requested_sizes_arms_and_lifecycle(self):
        plan = scale_matrix.build_plan()
        self.assertEqual(plan["sizes"], [1, 8, 64, 256, 1024, 4096])
        self.assertEqual(plan["arms"], list(scale_matrix.ARMS))
        self.assertEqual(
            plan["required_provenance"], list(scale_matrix.PROVENANCE_FIELDS)
        )
        self.assertEqual(plan["topology_lifecycle"], list(scale_matrix.LIFECYCLE))

    def test_incomplete_result_is_rejected(self):
        errors = scale_matrix.validate_result(
            {
                "schema": "hepta.cell-execution-scale-result.v1",
                "size": 8,
                "arm": "shared_encoder",
                "authority": "qualification_only",
            }
        )
        self.assertIn("evidence must be an object", errors)
        self.assertIn("provenance must be an object", errors)
        self.assertIn("evidence_receipts must be an object", errors)
        self.assertIn("metrics must be an object", errors)
        self.assertIn("metrics_receipt must be a lowercase SHA-256 digest", errors)

    def test_result_rejects_unregistered_authority_claims_at_every_depth(self):
        for scope in (
            "result",
            "provenance",
            "evidence",
            "evidence_receipts",
            "metrics",
        ):
            with self.subTest(scope=scope):
                result = self.make_record(64, "shared_encoder")
                target = result if scope == "result" else result[scope]
                target["final_use_authorized"] = True
                self.assertIn(
                    f"{scope}.final_use_authorized is not a registered field",
                    scale_matrix.validate_result(result),
                )

    def test_matrix_rejects_undeclared_release_and_row_claims(self):
        matrix = self.matrix()
        matrix["production_admission"] = True
        self.assertIn(
            "matrix.production_admission is not a registered field",
            scale_matrix.validate_matrix(matrix),
        )

        matrix = self.matrix()
        matrix["results"][3]["release_approved"] = True
        self.assertIn(
            "results[3].result.release_approved is not a registered field",
            scale_matrix.validate_matrix(matrix),
        )

    def test_cli_rejects_duplicate_nonfinite_and_oversized_json(self):
        # No parser should silently pick the last of two authority values.
        inputs = (
            b'{"authority":"production","authority":"qualification_only"}',
            b'{"authority":NaN}',
            b" " * (scale_matrix.MAX_INPUT_BYTES + 1),
        )
        with tempfile.TemporaryDirectory() as directory:
            path = pathlib.Path(directory) / "untrusted.json"
            for payload in inputs:
                with self.subTest(payload_size=len(payload)):
                    path.write_bytes(payload)
                    with contextlib.redirect_stderr(io.StringIO()):
                        self.assertEqual(scale_matrix.main(["validate", str(path)]), 1)

    def test_complete_result_is_accepted(self):
        result = {
            "schema": "hepta.cell-execution-scale-result.v1",
            "size": 4096,
            "arm": "shared_encoder",
            "authority": "qualification_only",
            "provenance": {
                "source_commit": "a" * 40,
                "source_tree": "b" * 40,
                "target_host_digest": "c" * 64,
                "runtime_digest": "d" * 64,
                "measurement_digest": "e" * 64,
            },
            "evidence": {key: True for key in scale_matrix.REQUIRED_EVIDENCE},
            "evidence_receipts": {
                key: f"{2000 + index:064x}"
                for index, key in enumerate(scale_matrix.REQUIRED_EVIDENCE)
            },
            "metrics": {key: 0 for key in scale_matrix.REQUIRED_METRICS},
            "metrics_receipt": "1" * 64,
            "topology_lifecycle": list(scale_matrix.LIFECYCLE),
        }
        self.assertEqual(scale_matrix.validate_result(result), [])

    def test_metric_requirements_match_benchmark_spec(self):
        spec_path = (
            pathlib.Path(__file__).resolve().parents[2]
            / "docs"
            / "learning"
            / "CELL_EXECUTION_BENCHMARK_MATRIX.json"
        )
        with spec_path.open(encoding="utf-8") as handle:
            benchmark = json.load(handle)
        self.assertEqual(
            list(scale_matrix.REQUIRED_METRICS),
            benchmark["metrics"],
            "P4 qualification must reject missing metrics from the benchmark contract",
        )

    def test_p4_metrics_are_required_and_rate_units_are_bounded(self):
        for key in scale_matrix.REQUIRED_METRICS:
            with self.subTest(missing=key):
                record = self.make_record(64, "shared_encoder")
                del record["metrics"][key]
                self.assertIn(
                    f"metrics.{key} is required",
                    scale_matrix.validate_result(record),
                )
        for key in ("negative_transfer_rate", "immutable_buffer_reuse_rate"):
            for invalid in (1.01, -0.01):
                with self.subTest(rate=key, invalid=invalid):
                    record = self.make_record(64, "shared_encoder")
                    record["metrics"][key] = invalid
                    self.assertTrue(
                        any(
                            message.startswith(f"metrics.{key} must be ")
                            for message in scale_matrix.validate_result(record)
                        )
                    )
        record = self.make_record(64, "shared_encoder")
        record["metrics"]["future_window_utility"] = -1.25
        self.assertEqual(scale_matrix.validate_result(record), [])

    def test_invalid_generation_evidence_cannot_be_hidden_in_metadata(self):
        result = {
            "schema": "hepta.cell-execution-scale-result.v1",
            "size": 1,
            "arm": "no_change",
            "authority": "qualification_only",
            "provenance": {
                "source_commit": "a" * 40,
                "source_tree": "b" * 40,
                "target_host_digest": "c" * 64,
                "runtime_digest": "d" * 64,
                "measurement_digest": "e" * 64,
            },
            "evidence": {key: True for key in scale_matrix.REQUIRED_EVIDENCE},
            "evidence_receipts": {
                key: f"{2000 + index:064x}"
                for index, key in enumerate(scale_matrix.REQUIRED_EVIDENCE)
            },
            "metrics": {key: 0 for key in scale_matrix.REQUIRED_METRICS},
            "metrics_receipt": "1" * 64,
            "topology_lifecycle": list(scale_matrix.LIFECYCLE),
            "metadata": {"stale_generation_rejection": True},
        }
        result["evidence"]["stale_generation_rejection"] = False
        self.assertIn(
            "evidence.stale_generation_rejection must be true",
            scale_matrix.validate_result(result),
        )

    def test_provenance_and_receipts_are_not_optional(self):
        result = {
            "schema": "hepta.cell-execution-scale-result.v1",
            "size": 64,
            "arm": "shared_encoder",
            "authority": "qualification_only",
            "evidence": {key: True for key in scale_matrix.REQUIRED_EVIDENCE},
            "metrics": {key: 0 for key in scale_matrix.REQUIRED_METRICS},
            "topology_lifecycle": list(scale_matrix.LIFECYCLE),
        }
        errors = scale_matrix.validate_result(result)
        self.assertIn("provenance must be an object", errors)
        self.assertIn("evidence_receipts must be an object", errors)
        self.assertIn("metrics_receipt must be a lowercase SHA-256 digest", errors)

    def test_zero_hash_placeholders_cannot_masquerade_as_scale_evidence(self):
        # A zero identity is an absent/uninitialized pointer, not an actual
        # Git object, signed observer receipt, runtime or measurement digest.
        for key in scale_matrix.PROVENANCE_FIELDS:
            with self.subTest(provenance=key):
                record = self.make_record(64, "shared_encoder")
                length = 40 if key in ("source_commit", "source_tree") else 64
                record["provenance"][key] = "0" * length
                self.assertIn(
                    f"provenance.{key} cannot be a zero digest",
                    scale_matrix.validate_result(record),
                )
        for key in scale_matrix.REQUIRED_EVIDENCE:
            with self.subTest(evidence_receipt=key):
                record = self.make_record(64, "shared_encoder")
                record["evidence_receipts"][key] = "0" * 64
                self.assertIn(
                    f"evidence_receipts.{key} cannot be a zero digest",
                    scale_matrix.validate_result(record),
                )
        record = self.make_record(64, "shared_encoder")
        record["metrics_receipt"] = "0" * 64
        self.assertIn(
            "metrics_receipt cannot be a zero digest",
            scale_matrix.validate_result(record),
        )
        matrix = self.matrix()
        matrix["results"][0]["provenance"]["measurement_digest"] = "0" * 64
        self.assertIn(
            "results[0].provenance.measurement_digest cannot be a zero digest",
            scale_matrix.validate_matrix(matrix),
        )

    def test_non_finite_boolean_and_negative_metrics_are_rejected(self):
        result = {
            "schema": "hepta.cell-execution-scale-result.v1",
            "size": 64,
            "arm": "shared_encoder",
            "authority": "qualification_only",
            "provenance": {
                "source_commit": "a" * 40,
                "source_tree": "b" * 40,
                "target_host_digest": "c" * 64,
                "runtime_digest": "d" * 64,
                "measurement_digest": "e" * 64,
            },
            "evidence": {key: True for key in scale_matrix.REQUIRED_EVIDENCE},
            "evidence_receipts": {
                key: f"{2000 + index:064x}"
                for index, key in enumerate(scale_matrix.REQUIRED_EVIDENCE)
            },
            "metrics": {key: 0 for key in scale_matrix.REQUIRED_METRICS},
            "metrics_receipt": "1" * 64,
            "topology_lifecycle": list(scale_matrix.LIFECYCLE),
        }
        result["metrics"]["p99_ms"] = float("nan")
        result["metrics"]["rss_bytes"] = -1
        result["metrics"]["queue_age_ms"] = True
        errors = scale_matrix.validate_result(result)
        self.assertIn("metrics.p99_ms must be a finite number", errors)
        self.assertIn("metrics.rss_bytes must be nonnegative", errors)
        self.assertIn("metrics.queue_age_ms must be a finite number", errors)
        # Finite arbitrary-size integers retain the mainline numeric contract.
        result["metrics"]["p99_ms"] = 10**1000
        errors = scale_matrix.validate_result(result)
        self.assertNotIn("metrics.p99_ms must be a finite number", errors)

    def make_record(self, size, arm):
        # Deterministic fixture digests remain distinct across experiment arms.
        index = scale_matrix.SIZES.index(size) * len(
            scale_matrix.ARMS
        ) + scale_matrix.ARMS.index(arm)
        evidence_id_base = 2000 + index * len(scale_matrix.REQUIRED_EVIDENCE)
        return {
            "schema": "hepta.cell-execution-scale-result.v1",
            "size": size,
            "arm": arm,
            "authority": "qualification_only",
            "provenance": {
                "source_commit": "a" * 40,
                "source_tree": "b" * 40,
                "target_host_digest": "c" * 64,
                "runtime_digest": "d" * 64,
                "measurement_digest": f"{100 + index:064x}",
            },
            "evidence": {key: True for key in scale_matrix.REQUIRED_EVIDENCE},
            "evidence_receipts": {
                claim: f"{evidence_id_base + offset:064x}"
                for offset, claim in enumerate(scale_matrix.REQUIRED_EVIDENCE)
            },
            "metrics": {key: 0 for key in scale_matrix.REQUIRED_METRICS},
            "metrics_receipt": f"{1000 + index:064x}",
            "topology_lifecycle": list(scale_matrix.LIFECYCLE),
        }

    def matrix(self):
        return {
            "schema": "hepta.cell-execution-scale-matrix-result.v1",
            "authority": "qualification_only",
            "results": [
                self.make_record(size, arm)
                for size in scale_matrix.SIZES
                for arm in scale_matrix.ARMS
            ],
        }

    def test_full_matrix_shape_is_qualification_only(self):
        matrix = self.matrix()
        self.assertEqual(len(matrix["results"]), 36)
        self.assertEqual(scale_matrix.validate_matrix(matrix), [])
        matrix["authority"] = "production"
        self.assertIn(
            "matrix authority must remain qualification_only",
            scale_matrix.validate_matrix(matrix),
        )

    def test_latency_percentiles_and_physical_counts_are_consistent(self):
        record = self.make_record(1024, "shared_encoder")
        record["metrics"]["p50_ms"] = 5
        record["metrics"]["p95_ms"] = 4
        record["metrics"]["p99_ms"] = 3
        self.assertIn(
            "metrics latency percentiles must satisfy p50 <= p95 <= p99",
            scale_matrix.validate_result(record),
        )
        for count in (
            "rss_bytes",
            "gpu_peak_bytes",
            "starvation_count",
            "cache_invalidation_count",
        ):
            with self.subTest(count=count):
                record = self.make_record(1024, "shared_encoder")
                record["metrics"][count] = 1.5
                self.assertIn(
                    f"metrics.{count} must be an integer",
                    scale_matrix.validate_result(record),
                )

    def test_matrix_rejects_recycled_metrics_and_measurement_receipts(self):
        matrix = self.matrix()
        self.assertEqual(scale_matrix.validate_matrix(matrix), [])
        matrix["results"][1]["metrics_receipt"] = matrix["results"][0][
            "metrics_receipt"
        ]
        errors = scale_matrix.validate_matrix(matrix)
        self.assertIn("results[1].metrics_receipt reused across matrix pairs", errors)
        matrix = self.matrix()
        matrix["results"][1]["provenance"]["measurement_digest"] = matrix["results"][0][
            "provenance"
        ]["measurement_digest"]
        errors = scale_matrix.validate_matrix(matrix)
        self.assertIn(
            "results[1].provenance.measurement_digest reused across matrix pairs",
            errors,
        )

    def test_matrix_rejects_recycled_claim_receipts_across_arms(self):
        matrix = self.matrix()
        self.assertEqual(scale_matrix.validate_matrix(matrix), [])
        # The same future-window or rollback witness cannot certify both
        # no-change and a different routed/encoder experiment pair.
        for claim in ("future_window", "rollback"):
            with self.subTest(claim=claim):
                matrix = self.matrix()
                matrix["results"][1]["evidence_receipts"][claim] = matrix["results"][0][
                    "evidence_receipts"
                ][claim]
                self.assertIn(
                    f"results[1].evidence_receipts.{claim} reused across matrix pairs",
                    scale_matrix.validate_matrix(matrix),
                )

    def test_invalid_result_root_is_a_denial_not_an_exception(self):
        for malformed in ([], None, 42, ""):
            with self.subTest(value=malformed):
                self.assertEqual(
                    scale_matrix.validate_result(malformed),
                    ["result must be an object"],
                )

    def test_matrix_rejects_omissions_and_duplicate_pairs(self):
        matrix = self.matrix()
        matrix["results"].pop()
        errors = scale_matrix.validate_matrix(matrix)
        self.assertIn("matrix must contain exactly 36 results", errors)
        self.assertIn("missing matrix pair: 4096/duplicated_encoder", errors)
        matrix["results"].append(self.make_record(1, "no_change"))
        errors = scale_matrix.validate_matrix(matrix)
        self.assertIn("duplicate matrix pair: 1/no_change", errors)
        self.assertIn("missing matrix pair: 4096/duplicated_encoder", errors)

    def test_matrix_rejects_cross_host_or_cross_commit_comparisons(self):
        for key, changed in [
            ("source_commit", "9" * 40),
            ("source_tree", "8" * 40),
            ("target_host_digest", "7" * 64),
        ]:
            with self.subTest(key=key):
                matrix = self.matrix()
                matrix["results"][1]["provenance"][key] = changed
                errors = scale_matrix.validate_matrix(matrix)
                self.assertIn(
                    "results[1].provenance differs from matrix source/host cohort",
                    errors,
                )

    def test_boolean_scale_and_invalid_rows_are_rejected(self):
        result = self.make_record(True, "no_change")
        self.assertIn(
            "size must be one of 1, 8, 64, 256, 1024, 4096",
            scale_matrix.validate_result(result),
        )
        matrix = self.matrix()
        matrix["results"][-1] = result
        self.assertTrue(scale_matrix.validate_matrix(matrix))
        matrix["results"][-1] = None
        self.assertIn(
            "results[35] must be an object",
            scale_matrix.validate_matrix(matrix),
        )

    def test_duplicate_authority_and_nested_provenance_keys_fail_closed(self):
        # A last-wins JSON decoder could hide a production authority claim
        # or a conflicting provenance digest from another verifier.
        for payload in (
            '{"authority":"production","authority":"qualification_only"}',
            '{"provenance":{"source_commit":"a","source_commit":"b"}}',
        ):
            with (
                self.subTest(payload=payload),
                self.assertRaisesRegex(ValueError, "duplicate JSON member"),
            ):
                scale_matrix.load_strict_json(io.StringIO(payload))

    def test_json_nonfinite_literals_and_nonobject_result_are_rejected(self):
        for literal in ("NaN", "Infinity", "-Infinity"):
            with (
                self.subTest(literal=literal),
                self.assertRaisesRegex(ValueError, "non-finite JSON constant"),
            ):
                scale_matrix.load_strict_json(io.StringIO('{"value":' + literal + "}"))
        self.assertEqual(
            scale_matrix.validate_result(["not", "a", "result"]),
            ["result must be an object"],
        )

    def test_bounded_json_parser_rejects_oversized_and_non_utf8_input(self):
        oversized = io.StringIO(" " * (scale_matrix.MAX_QUALIFICATION_JSON_BYTES + 1))
        with self.assertRaisesRegex(ValueError, "exceeds the 2 MiB limit"):
            scale_matrix.load_strict_json(oversized)
        with self.assertRaisesRegex(ValueError, "must be valid UTF-8"):
            scale_matrix.load_strict_json(io.BytesIO(bytes([0xFF])))

    def test_cli_rejects_duplicate_keys_without_traceback(self):
        with tempfile.TemporaryDirectory() as directory:
            path = pathlib.Path(directory) / "ambiguous.json"
            path.write_text(
                '{"schema":"hepta.cell-execution-scale-result.v1",'
                '"authority":"production","authority":"qualification_only"}',
                encoding="utf-8",
            )
            stderr = io.StringIO()
            with contextlib.redirect_stderr(stderr):
                exit_code = scale_matrix.main(["validate", str(path)])
            self.assertEqual(exit_code, 1)
            self.assertIn("duplicate JSON member: authority", stderr.getvalue())

    def test_cli_rejects_non_utf8_encoded_valid_record(self):
        record = self.make_record(64, "shared_encoder")
        with tempfile.TemporaryDirectory() as directory:
            path = pathlib.Path(directory) / "encoded.json"
            for encoding in ("utf-16", "utf-32"):
                with self.subTest(encoding=encoding):
                    path.write_bytes(json.dumps(record).encode(encoding))
                    stderr = io.StringIO()
                    with (
                        contextlib.redirect_stdout(io.StringIO()),
                        contextlib.redirect_stderr(stderr),
                    ):
                        exit_code = scale_matrix.main(["validate", str(path)])
                    self.assertEqual(exit_code, 1)
                    self.assertIn("must be valid UTF-8", stderr.getvalue())

    def test_strict_json_preserves_valid_utf8_binary_and_text(self):
        record = {"value": "qualification 证据"}
        text = json.dumps(record, ensure_ascii=False)
        for stream in (io.BytesIO(text.encode("utf-8")), io.StringIO(text)):
            with self.subTest(stream=type(stream).__name__):
                self.assertEqual(scale_matrix.load_strict_json(stream), record)

    def test_p5_exact_source_workflow_covers_input_metric_and_ndu_contracts(self):
        # A change to an imported benchmark spec or the P3 selector must not
        # leave the P5 evidence contract silently untested at the new source SHA.
        workflow = (
            pathlib.Path(__file__).resolve().parents[2]
            / ".github"
            / "workflows"
            / "hepta-p5-scale-evidence-exact.yml"
        ).read_text(encoding="utf-8")
        pull_request_paths = workflow.partition("  workflow_dispatch:")[0]
        expected = (
            "qa/meta-network-scale/**",
            "docs/learning/CELL_EXECUTION_BENCHMARK_MATRIX.json",
            "codex-rs/hepta-ndu/src/output_portfolio.rs",
            "codex-rs/hepta-ndu/src/output_portfolio_tests.rs",
            "codex-rs/hepta-ndu/src/output_portfolio_types.rs",
            ".github/workflows/hepta-p5-scale-evidence-exact.yml",
            ".github/workflows/hepta-ndu-portfolio-exact.yml",
            "scripts/test_hepta_ndu_portfolio_ci.py",
            ".github/workflows/blocking-ci.yml",
            "scripts/hepta_ci_scope.py",
            "scripts/hepta_ci_dependencies.py",
        )
        for path in expected:
            with self.subTest(path=path):
                self.assertIn(f'      - "{path}"', pull_request_paths)

    def test_one_result_rejects_reused_receipt_for_different_claims(self):
        record = self.make_record(64, "shared_encoder")
        record["evidence_receipts"]["rollback"] = record["evidence_receipts"][
            "future_window"
        ]
        self.assertIn(
            "evidence_receipts.rollback reuses the future_window claim receipt",
            scale_matrix.validate_result(record),
        )

    def test_matrix_rejects_cross_row_cross_claim_receipt_replay(self):
        matrix = self.matrix()
        self.assertEqual(scale_matrix.validate_matrix(matrix), [])
        matrix["results"][1]["evidence_receipts"]["rollback"] = matrix["results"][0][
            "evidence_receipts"
        ]["future_window"]
        self.assertIn(
            "results[1].evidence_receipts.rollback reused for a different evidence claim",
            scale_matrix.validate_matrix(matrix),
        )

    def test_metrics_receipt_must_not_reuse_an_evidence_claim(self):
        record = self.make_record(64, "shared_encoder")
        record["metrics_receipt"] = record["evidence_receipts"]["future_window"]
        self.assertIn(
            "metrics_receipt cannot reuse an evidence claim receipt",
            scale_matrix.validate_result(record),
        )

    def test_matrix_rejects_cross_category_receipt_replay_in_both_orders(self):
        matrix = self.matrix()
        matrix["results"][1]["metrics_receipt"] = matrix["results"][0][
            "evidence_receipts"
        ]["future_window"]
        self.assertIn(
            "results[1].metrics_receipt reused as an evidence claim receipt",
            scale_matrix.validate_matrix(matrix),
        )
        matrix = self.matrix()
        matrix["results"][1]["evidence_receipts"]["rollback"] = matrix["results"][0][
            "metrics_receipt"
        ]
        self.assertIn(
            "results[1].evidence_receipts.rollback reused as a metrics receipt",
            scale_matrix.validate_matrix(matrix),
        )

    def test_measurement_digest_cannot_double_as_metrics_or_evidence_receipt(self):
        for role in ("metrics", "future_window", "rollback"):
            with self.subTest(role=role):
                record = self.make_record(64, "shared_encoder")
                if role == "metrics":
                    record["provenance"]["measurement_digest"] = record[
                        "metrics_receipt"
                    ]
                    expected = (
                        "metrics_receipt cannot reuse provenance measurement digest"
                    )
                else:
                    record["provenance"]["measurement_digest"] = record[
                        "evidence_receipts"
                    ][role]
                    expected = f"evidence_receipts.{role} cannot reuse provenance measurement digest"
                self.assertIn(expected, scale_matrix.validate_result(record))

    def test_matrix_rejects_measurement_digest_replay_across_proof_roles(self):
        # Both orderings must be rejected: measurement followed by a receipt,
        # or receipt followed by a later relabelled measurement digest.
        for proof_role in ("metrics", "evidence"):
            for direction in ("measurement_first", "receipt_first"):
                with self.subTest(role=proof_role, direction=direction):
                    matrix = self.matrix()
                    first, second = matrix["results"][:2]
                    if proof_role == "metrics":
                        if direction == "measurement_first":
                            second["metrics_receipt"] = first["provenance"][
                                "measurement_digest"
                            ]
                            expected = (
                                "results[1].metrics_receipt "
                                "reused as a provenance measurement digest"
                            )
                        else:
                            second["provenance"]["measurement_digest"] = first[
                                "metrics_receipt"
                            ]
                            expected = (
                                "results[1].provenance.measurement_digest "
                                "reused as a metrics receipt"
                            )
                    else:
                        if direction == "measurement_first":
                            second["evidence_receipts"]["rollback"] = first[
                                "provenance"
                            ]["measurement_digest"]
                            expected = (
                                "results[1].evidence_receipts.rollback "
                                "reused as a provenance measurement digest"
                            )
                        else:
                            second["provenance"]["measurement_digest"] = first[
                                "evidence_receipts"
                            ]["future_window"]
                            expected = (
                                "results[1].provenance.measurement_digest "
                                "reused as an evidence claim receipt"
                            )
                    self.assertIn(expected, scale_matrix.validate_matrix(matrix))

    def test_identity_roles_cannot_be_relabelled_as_single_row_evidence(self):
        for identity in ("target_host_digest", "runtime_digest"):
            for proof in ("measurement", "metrics", "rollback"):
                with self.subTest(identity=identity, proof=proof):
                    row = self.make_record(64, "shared_encoder")
                    digest = row["provenance"][identity]
                    if proof == "measurement":
                        row["provenance"]["measurement_digest"] = digest
                        expected = (
                            f"provenance.{identity} cannot reuse measurement digest"
                        )
                    elif proof == "metrics":
                        row["metrics_receipt"] = digest
                        expected = f"metrics_receipt cannot reuse provenance {identity}"
                    else:
                        row["evidence_receipts"]["rollback"] = digest
                        expected = (
                            "evidence_receipts.rollback cannot reuse provenance "
                            f"{identity}"
                        )
                    self.assertIn(expected, scale_matrix.validate_result(row))
        row = self.make_record(64, "shared_encoder")
        row["provenance"]["runtime_digest"] = row["provenance"]["target_host_digest"]
        self.assertIn(
            "provenance.runtime_digest cannot reuse target_host_digest",
            scale_matrix.validate_result(row),
        )

    def test_matrix_denies_cross_row_identity_evidence_aliases_in_both_orders(self):
        for proof in ("measurement", "metrics", "rollback"):
            for direction in ("identity_first", "evidence_first"):
                with self.subTest(proof=proof, direction=direction):
                    matrix = self.matrix()
                    first, second = matrix["results"][:2]
                    if proof == "measurement":
                        parent, key, label = (
                            "provenance",
                            "measurement_digest",
                            "provenance.measurement_digest",
                        )
                    elif proof == "metrics":
                        parent, key, label = None, "metrics_receipt", "metrics_receipt"
                    else:
                        parent, key, label = (
                            "evidence_receipts",
                            "rollback",
                            "evidence_receipts.rollback",
                        )
                    first_value = first[parent][key] if parent else first[key]
                    if direction == "identity_first":
                        # The unmodified fixture shares one runtime identity
                        # across rows. Give the first row a unique digest, so
                        # second-row validation alone cannot reject the alias.
                        first["provenance"]["runtime_digest"] = "f" * 64
                        value = first["provenance"]["runtime_digest"]
                        if parent:
                            second[parent][key] = value
                        else:
                            second[key] = value
                        affected = f"results[1].{label}"
                    else:
                        second["provenance"]["runtime_digest"] = first_value
                        affected = f"results[0].{label}"
                    # Both individual records remain shape-valid: only the
                    # independent matrix-wide identity/proof census detects
                    # this cross-row role replay.
                    self.assertEqual(scale_matrix.validate_result(first), [])
                    self.assertEqual(scale_matrix.validate_result(second), [])
                    self.assertIn(
                        f"{affected} reused as a runtime_digest identity digest",
                        scale_matrix.validate_matrix(matrix),
                    )

    def test_matrix_denies_cross_row_host_runtime_identity_alias(self):
        matrix = self.matrix()
        matrix["results"][1]["provenance"]["runtime_digest"] = matrix["results"][0][
            "provenance"
        ]["target_host_digest"]
        self.assertIn(
            "results[1].provenance.runtime_digest "
            "reused as a target_host_digest identity digest",
            scale_matrix.validate_matrix(matrix),
        )

    def test_identity_digests_cannot_relabel_proof_roles(self):
        for identity_role in ("target_host_digest", "runtime_digest"):
            for proof_role in ("measurement", "metrics", "future_window", "rollback"):
                with self.subTest(identity=identity_role, role=proof_role):
                    record = self.make_record(64, "shared_encoder")
                    identity_digest = record["provenance"][identity_role]
                    if proof_role == "measurement":
                        record["provenance"]["measurement_digest"] = identity_digest
                        expected = (
                            f"provenance.{identity_role} cannot reuse "
                            "measurement digest"
                        )
                    elif proof_role == "metrics":
                        record["metrics_receipt"] = identity_digest
                        expected = (
                            f"metrics_receipt cannot reuse provenance {identity_role}"
                        )
                    else:
                        record["evidence_receipts"][proof_role] = identity_digest
                        expected = (
                            f"evidence_receipts.{proof_role} cannot reuse provenance "
                            f"{identity_role}"
                        )
                    self.assertIn(expected, scale_matrix.validate_result(record))
        record = self.make_record(64, "shared_encoder")
        record["provenance"]["runtime_digest"] = record["provenance"][
            "target_host_digest"
        ]
        self.assertIn(
            "provenance.runtime_digest cannot reuse target_host_digest",
            scale_matrix.validate_result(record),
        )

    def test_identity_role_replay_across_rows_is_rejected_in_both_orders(self):
        for proof_role in ("measurement", "metrics", "evidence"):
            for direction in ("identity_first", "identity_second"):
                with self.subTest(proof=proof_role, direction=direction):
                    matrix = self.matrix()
                    first, second = matrix["results"][:2]
                    identity_row, receipt_row = (
                        (first, second)
                        if direction == "identity_first"
                        else (second, first)
                    )
                    # Unique runtime identity for exactly one row: a
                    # cross-row alias cannot be caught by per-row validation.
                    identity_digest = "f" * 64
                    identity_row["provenance"]["runtime_digest"] = identity_digest
                    if proof_role == "measurement":
                        receipt_row["provenance"]["measurement_digest"] = (
                            identity_digest
                        )
                        receipt_label = "provenance.measurement_digest"
                    elif proof_role == "metrics":
                        receipt_row["metrics_receipt"] = identity_digest
                        receipt_label = "metrics_receipt"
                    else:
                        receipt_row["evidence_receipts"]["rollback"] = identity_digest
                        receipt_label = "evidence_receipts.rollback"
                    receipt_index = 1 if direction == "identity_first" else 0
                    self.assertIn(
                        f"results[{receipt_index}].{receipt_label} "
                        "reused as a runtime_digest identity digest",
                        scale_matrix.validate_matrix(matrix),
                    )

    def complete_result(self):
        return {
            "schema": "hepta.cell-execution-scale-result.v1",
            "size": 8,
            "arm": "shared_encoder",
            "authority": "qualification_only",
            "provenance": {
                "source_commit": "a" * 40,
                "source_tree": "b" * 40,
                "target_host_digest": "c" * 64,
                "runtime_digest": "d" * 64,
                "measurement_digest": "e" * 64,
            },
            "evidence_receipts": {
                key: f"{2000 + index:064x}"
                for index, key in enumerate(scale_matrix.REQUIRED_EVIDENCE)
            },
            "metrics_receipt": "1" * 64,
            "evidence": {key: True for key in scale_matrix.REQUIRED_EVIDENCE},
            "metrics": {key: 0 for key in scale_matrix.REQUIRED_METRICS},
            "topology_lifecycle": list(scale_matrix.LIFECYCLE),
        }

    def test_non_object_result_is_rejected(self):
        for value in [None, True, 1, "result", []]:
            with self.subTest(value=value):
                self.assertEqual(
                    scale_matrix.validate_result(value), ["result must be an object"]
                )

    def test_size_requires_an_integer_cell_count(self):
        for value in [True, False, 1.0, "8", [], None]:
            with self.subTest(value=value):
                result = self.complete_result()
                result["size"] = value
                self.assertEqual(
                    scale_matrix.validate_result(result),
                    ["size must be one of 1, 8, 64, 256, 1024, 4096"],
                )

    def test_metrics_reject_non_numeric_values_and_booleans(self):
        for key in scale_matrix.REQUIRED_METRICS:
            for value in [None, True, False, "0", [], {}]:
                with self.subTest(key=key, value=value):
                    result = self.complete_result()
                    result["metrics"][key] = value
                    self.assertEqual(
                        scale_matrix.validate_result(result),
                        [f"metrics.{key} must be a finite number"],
                    )

    def test_metrics_reject_non_finite_json_numbers(self):
        for key in scale_matrix.REQUIRED_METRICS:
            for token in ["NaN", "Infinity", "-Infinity", "1e309"]:
                with self.subTest(key=key, token=token):
                    result = self.complete_result()
                    result["metrics"][key] = json.loads(token)
                    self.assertEqual(
                        scale_matrix.validate_result(result),
                        [f"metrics.{key} must be a finite number"],
                    )

    def test_resource_metrics_reject_negative_values(self):
        for key in scale_matrix.REQUIRED_METRICS:
            if key in {"task_utility", "future_window_utility"}:
                continue
            with self.subTest(key=key):
                result = self.complete_result()
                result["metrics"][key] = -1
                self.assertEqual(
                    scale_matrix.validate_result(result),
                    [f"metrics.{key} must be nonnegative"],
                )

    def test_count_metrics_require_integers(self):
        for key in [
            "rss_bytes",
            "gpu_peak_bytes",
            "starvation_count",
            "cache_invalidation_count",
        ]:
            for value in [0.5, 1.0]:
                with self.subTest(key=key, value=value):
                    result = self.complete_result()
                    result["metrics"][key] = value
                    self.assertEqual(
                        scale_matrix.validate_result(result),
                        [f"metrics.{key} must be an integer"],
                    )

    def test_signed_utility_fractional_measurements_and_large_counts_are_valid(self):
        result = self.complete_result()
        result["metrics"].update(
            task_utility=-0.25,
            p99_ms=0.125,
            throughput_per_host=10.5,
            queue_age_ms=0.25,
            rss_bytes=2**64,
        )
        self.assertEqual(scale_matrix.validate_result(result), [])

    def test_integer_metrics_do_not_require_conversion_to_float(self):
        result = self.complete_result()
        result["metrics"] = {key: 10**1000 for key in scale_matrix.REQUIRED_METRICS}
        result["metrics"]["task_utility"] *= -1
        # Newly introduced rates retain their unit-interval constraint.
        for key in ("negative_transfer_rate", "immutable_buffer_reuse_rate"):
            result["metrics"][key] = 1
        self.assertEqual(scale_matrix.validate_result(result), [])

    def test_missing_metric_does_not_become_zero(self):
        result = self.complete_result()
        del result["metrics"]["rss_bytes"]
        self.assertEqual(
            scale_matrix.validate_result(result), ["metrics.rss_bytes is required"]
        )

    def test_cli_rejects_malformed_json_without_traceback(self):
        for value in ["", "{", '{"size": }']:
            with self.subTest(value=value):
                process = subprocess.run(
                    [sys.executable, str(MODULE_PATH), "validate", "-"],
                    input=value,
                    text=True,
                    capture_output=True,
                    check=False,
                )
                self.assertEqual(process.returncode, 1)
                self.assertEqual(process.stdout, "")
                self.assertIn("invalid qualification JSON:", process.stderr)
                self.assertNotIn("Traceback", process.stderr)

    def test_cli_rejects_nonfinite_metric(self):
        result = self.complete_result()
        result["metrics"]["task_utility"] = float("nan")
        process = subprocess.run(
            [sys.executable, str(MODULE_PATH), "validate", "-"],
            input=json.dumps(result),
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(process.returncode, 1)
        self.assertEqual(process.stdout, "")
        self.assertEqual(
            process.stderr,
            "invalid qualification JSON: non-finite JSON constant: NaN\n",
        )

    def test_cli_accepts_integer_metrics_beyond_float_range(self):
        result = self.complete_result()
        result["metrics"]["rss_bytes"] = 10**1000
        process = subprocess.run(
            [sys.executable, str(MODULE_PATH), "validate", "-"],
            input=json.dumps(result),
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(process.returncode, 0)
        self.assertEqual(process.stdout, "valid qualification result shape\n")
        self.assertEqual(process.stderr, "")


class ScaleMatrixEvidenceTests(unittest.TestCase):
    def test_plan_contains_requested_sizes_arms_and_lifecycle(self):
        plan = scale_matrix.build_plan()
        self.assertEqual(plan["sizes"], [1, 8, 64, 256, 1024, 4096])
        self.assertEqual(plan["arms"], list(scale_matrix.ARMS))
        self.assertEqual(
            plan["required_provenance"], list(scale_matrix.PROVENANCE_FIELDS)
        )
        self.assertEqual(plan["topology_lifecycle"], list(scale_matrix.LIFECYCLE))

    def test_incomplete_result_is_rejected(self):
        errors = scale_matrix.validate_result(
            {
                "schema": "hepta.cell-execution-scale-result.v1",
                "size": 8,
                "arm": "shared_encoder",
                "authority": "qualification_only",
            }
        )
        self.assertIn("evidence must be an object", errors)
        self.assertIn("provenance must be an object", errors)
        self.assertIn("evidence_receipts must be an object", errors)
        self.assertIn("metrics must be an object", errors)
        self.assertIn("metrics_receipt must be a lowercase SHA-256 digest", errors)

    def test_complete_result_is_accepted(self):
        result = {
            "schema": "hepta.cell-execution-scale-result.v1",
            "size": 4096,
            "arm": "shared_encoder",
            "authority": "qualification_only",
            "provenance": {
                "source_commit": "a" * 40,
                "source_tree": "b" * 40,
                "target_host_digest": "c" * 64,
                "runtime_digest": "d" * 64,
                "measurement_digest": "e" * 64,
            },
            "evidence": {key: True for key in scale_matrix.REQUIRED_EVIDENCE},
            "evidence_receipts": {
                key: f"{2000 + index:064x}"
                for index, key in enumerate(scale_matrix.REQUIRED_EVIDENCE)
            },
            "metrics": {key: 0 for key in scale_matrix.REQUIRED_METRICS},
            "metrics_receipt": "1" * 64,
            "topology_lifecycle": list(scale_matrix.LIFECYCLE),
        }
        self.assertEqual(scale_matrix.validate_result(result), [])

    def test_metric_requirements_match_benchmark_spec(self):
        spec_path = (
            pathlib.Path(__file__).resolve().parents[2]
            / "docs"
            / "learning"
            / "CELL_EXECUTION_BENCHMARK_MATRIX.json"
        )
        with spec_path.open(encoding="utf-8") as handle:
            benchmark = json.load(handle)
        self.assertEqual(
            list(scale_matrix.REQUIRED_METRICS),
            benchmark["metrics"],
            "P4 qualification must reject missing metrics from the benchmark contract",
        )

    def test_p4_metrics_are_required_and_rate_units_are_bounded(self):
        for key in scale_matrix.REQUIRED_METRICS:
            with self.subTest(missing=key):
                record = self.make_record(64, "shared_encoder")
                del record["metrics"][key]
                self.assertIn(
                    f"metrics.{key} is required",
                    scale_matrix.validate_result(record),
                )
        for key in ("negative_transfer_rate", "immutable_buffer_reuse_rate"):
            for invalid in (1.01, -0.01):
                with self.subTest(rate=key, invalid=invalid):
                    record = self.make_record(64, "shared_encoder")
                    record["metrics"][key] = invalid
                    self.assertTrue(
                        any(
                            message.startswith(f"metrics.{key} must be ")
                            for message in scale_matrix.validate_result(record)
                        )
                    )
        record = self.make_record(64, "shared_encoder")
        record["metrics"]["future_window_utility"] = -1.25
        self.assertEqual(scale_matrix.validate_result(record), [])

    def test_invalid_generation_evidence_cannot_be_hidden_in_metadata(self):
        result = {
            "schema": "hepta.cell-execution-scale-result.v1",
            "size": 1,
            "arm": "no_change",
            "authority": "qualification_only",
            "provenance": {
                "source_commit": "a" * 40,
                "source_tree": "b" * 40,
                "target_host_digest": "c" * 64,
                "runtime_digest": "d" * 64,
                "measurement_digest": "e" * 64,
            },
            "evidence": {key: True for key in scale_matrix.REQUIRED_EVIDENCE},
            "evidence_receipts": {
                key: f"{2000 + index:064x}"
                for index, key in enumerate(scale_matrix.REQUIRED_EVIDENCE)
            },
            "metrics": {key: 0 for key in scale_matrix.REQUIRED_METRICS},
            "metrics_receipt": "1" * 64,
            "topology_lifecycle": list(scale_matrix.LIFECYCLE),
            "metadata": {"stale_generation_rejection": True},
        }
        result["evidence"]["stale_generation_rejection"] = False
        self.assertIn(
            "evidence.stale_generation_rejection must be true",
            scale_matrix.validate_result(result),
        )

    def test_provenance_and_receipts_are_not_optional(self):
        result = {
            "schema": "hepta.cell-execution-scale-result.v1",
            "size": 64,
            "arm": "shared_encoder",
            "authority": "qualification_only",
            "evidence": {key: True for key in scale_matrix.REQUIRED_EVIDENCE},
            "metrics": {key: 0 for key in scale_matrix.REQUIRED_METRICS},
            "topology_lifecycle": list(scale_matrix.LIFECYCLE),
        }
        errors = scale_matrix.validate_result(result)
        self.assertIn("provenance must be an object", errors)
        self.assertIn("evidence_receipts must be an object", errors)
        self.assertIn("metrics_receipt must be a lowercase SHA-256 digest", errors)

    def test_non_finite_boolean_and_negative_metrics_are_rejected(self):
        result = {
            "schema": "hepta.cell-execution-scale-result.v1",
            "size": 64,
            "arm": "shared_encoder",
            "authority": "qualification_only",
            "provenance": {
                "source_commit": "a" * 40,
                "source_tree": "b" * 40,
                "target_host_digest": "c" * 64,
                "runtime_digest": "d" * 64,
                "measurement_digest": "e" * 64,
            },
            "evidence": {key: True for key in scale_matrix.REQUIRED_EVIDENCE},
            "evidence_receipts": {
                key: f"{2000 + index:064x}"
                for index, key in enumerate(scale_matrix.REQUIRED_EVIDENCE)
            },
            "metrics": {key: 0 for key in scale_matrix.REQUIRED_METRICS},
            "metrics_receipt": "1" * 64,
            "topology_lifecycle": list(scale_matrix.LIFECYCLE),
        }
        result["metrics"]["p99_ms"] = float("nan")
        result["metrics"]["rss_bytes"] = -1
        result["metrics"]["queue_age_ms"] = True
        errors = scale_matrix.validate_result(result)
        self.assertIn("metrics.p99_ms must be a finite number", errors)
        self.assertIn("metrics.rss_bytes must be nonnegative", errors)
        self.assertIn("metrics.queue_age_ms must be a finite number", errors)
        # Preserve current arbitrary-size integer semantics: these values
        # are finite even when conversion to an IEEE float would overflow.
        result["metrics"]["p99_ms"] = 10**1000
        errors = scale_matrix.validate_result(result)
        self.assertNotIn("metrics.p99_ms must be a finite number", errors)
        self.assertIn("metrics.rss_bytes must be nonnegative", errors)
        self.assertIn("metrics.queue_age_ms must be a finite number", errors)

    def make_record(self, size, arm):
        # Deterministic fixture digests remain distinct across experiment arms.
        index = scale_matrix.SIZES.index(size) * len(
            scale_matrix.ARMS
        ) + scale_matrix.ARMS.index(arm)
        evidence_id_base = 2000 + index * len(scale_matrix.REQUIRED_EVIDENCE)
        return {
            "schema": "hepta.cell-execution-scale-result.v1",
            "size": size,
            "arm": arm,
            "authority": "qualification_only",
            "provenance": {
                "source_commit": "a" * 40,
                "source_tree": "b" * 40,
                "target_host_digest": "c" * 64,
                "runtime_digest": "d" * 64,
                "measurement_digest": f"{100 + index:064x}",
            },
            "evidence": {key: True for key in scale_matrix.REQUIRED_EVIDENCE},
            "evidence_receipts": {
                claim: f"{evidence_id_base + offset:064x}"
                for offset, claim in enumerate(scale_matrix.REQUIRED_EVIDENCE)
            },
            "metrics": {key: 0 for key in scale_matrix.REQUIRED_METRICS},
            "metrics_receipt": f"{1000 + index:064x}",
            "topology_lifecycle": list(scale_matrix.LIFECYCLE),
        }

    def matrix(self):
        return {
            "schema": "hepta.cell-execution-scale-matrix-result.v1",
            "authority": "qualification_only",
            "results": [
                self.make_record(size, arm)
                for size in scale_matrix.SIZES
                for arm in scale_matrix.ARMS
            ],
        }

    def test_full_matrix_shape_is_qualification_only(self):
        matrix = self.matrix()
        self.assertEqual(len(matrix["results"]), 36)
        self.assertEqual(scale_matrix.validate_matrix(matrix), [])
        matrix["authority"] = "production"
        self.assertIn(
            "matrix authority must remain qualification_only",
            scale_matrix.validate_matrix(matrix),
        )

    def test_latency_percentiles_and_physical_counts_are_consistent(self):
        record = self.make_record(1024, "shared_encoder")
        record["metrics"]["p50_ms"] = 5
        record["metrics"]["p95_ms"] = 4
        record["metrics"]["p99_ms"] = 3
        self.assertIn(
            "metrics latency percentiles must satisfy p50 <= p95 <= p99",
            scale_matrix.validate_result(record),
        )
        for count in (
            "rss_bytes",
            "gpu_peak_bytes",
            "starvation_count",
            "cache_invalidation_count",
        ):
            with self.subTest(count=count):
                record = self.make_record(1024, "shared_encoder")
                record["metrics"][count] = 1.5
                self.assertIn(
                    f"metrics.{count} must be an integer",
                    scale_matrix.validate_result(record),
                )

    def test_matrix_rejects_recycled_metrics_and_measurement_receipts(self):
        matrix = self.matrix()
        self.assertEqual(scale_matrix.validate_matrix(matrix), [])
        matrix["results"][1]["metrics_receipt"] = matrix["results"][0][
            "metrics_receipt"
        ]
        errors = scale_matrix.validate_matrix(matrix)
        self.assertIn("results[1].metrics_receipt reused across matrix pairs", errors)
        matrix = self.matrix()
        matrix["results"][1]["provenance"]["measurement_digest"] = matrix["results"][0][
            "provenance"
        ]["measurement_digest"]
        errors = scale_matrix.validate_matrix(matrix)
        self.assertIn(
            "results[1].provenance.measurement_digest reused across matrix pairs",
            errors,
        )

    def test_matrix_rejects_omissions_and_duplicate_pairs(self):
        matrix = self.matrix()
        matrix["results"].pop()
        errors = scale_matrix.validate_matrix(matrix)
        self.assertIn("matrix must contain exactly 36 results", errors)
        self.assertIn("missing matrix pair: 4096/duplicated_encoder", errors)
        matrix["results"].append(self.make_record(1, "no_change"))
        errors = scale_matrix.validate_matrix(matrix)
        self.assertIn("duplicate matrix pair: 1/no_change", errors)
        self.assertIn("missing matrix pair: 4096/duplicated_encoder", errors)

    def test_matrix_rejects_cross_host_or_cross_commit_comparisons(self):
        for key, changed in [
            ("source_commit", "9" * 40),
            ("source_tree", "8" * 40),
            ("target_host_digest", "7" * 64),
        ]:
            with self.subTest(key=key):
                matrix = self.matrix()
                matrix["results"][1]["provenance"][key] = changed
                errors = scale_matrix.validate_matrix(matrix)
                self.assertIn(
                    "results[1].provenance differs from matrix source/host cohort",
                    errors,
                )

    def test_boolean_scale_and_invalid_rows_are_rejected(self):
        result = self.make_record(True, "no_change")
        self.assertIn(
            "size must be one of 1, 8, 64, 256, 1024, 4096",
            scale_matrix.validate_result(result),
        )
        matrix = self.matrix()
        matrix["results"][-1] = result
        self.assertTrue(scale_matrix.validate_matrix(matrix))
        matrix["results"][-1] = None
        self.assertIn(
            "results[35] must be an object",
            scale_matrix.validate_matrix(matrix),
        )


if __name__ == "__main__":
    unittest.main()
