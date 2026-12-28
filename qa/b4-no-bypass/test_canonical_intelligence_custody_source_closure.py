"""Mutation controls for the actual Published -> retained owner worker path.

The public typed entry and its private source dispatcher are one composition.
Keep the existing custody/deadline/finish/drop order in the real semantic branch,
where a later physical branch cannot supply a missing custody release marker.
These checks inspect source; they grant no runtime authority or native-test pass.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path
import sys
import tempfile
import tomllib
import unittest


ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location(
    "canonical_custody_caller_proof", ROOT / "scripts/verify_hepta_callers.py"
)
assert SPEC is not None and SPEC.loader is not None
PROOF = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = PROOF
SPEC.loader.exec_module(PROOF)
STATE = "codex-rs/hepta-agentd/src/state.rs"
ENTRY = "fn start_canonical_intelligence("
SOURCE = "fn start_canonical_intelligence_source("
CUSTODY = "let custody = physical_custody.or(invocation_custody)"
DELEGATE = (
    "self.start_canonical_intelligence_source("
    "CanonicalRunStartSource::Published(published))"
)


def normalized(source: str) -> str:
    return PROOF._strip_cfg_test_items(PROOF._strip_rust_non_code(source))


def function_span(source: str, function: str) -> tuple[int, int]:
    code = normalized(source)
    if code.count(function) != 1:
        raise PROOF.VerificationFailure("canonical function is not unique")
    start = code.index(function)
    end = PROOF._rust_item_end(code, start)
    if end is None or code[end] != "}":
        raise PROOF.VerificationFailure("canonical function body is missing")
    return start, end + 1


class CanonicalIntelligenceCustodySourceClosureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        manifest = tomllib.loads((ROOT / "CALLERS.toml").read_text())
        cls.rows = [row for row in manifest["protected_file"] if row["path"] == STATE]
        cls.source = (ROOT / STATE).read_text()
        cls.worker_rule = next(
            rule
            for row in cls.rows
            for rule in row.get("required_function_order", [])
            if rule["function"] == SOURCE
        )

    def verify(self, source: str) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            target = root / STATE
            target.parent.mkdir(parents=True)
            target.write_text(source)
            PROOF._verify_protected_files(root, {"protected_file": self.rows})

        # Check the same original sequence within the actual semantic branch as
        # well as the original function. Otherwise a removed semantic drop can
        # borrow the later physical branch's drop and falsely satisfy the order.
        start, end = function_span(source, SOURCE)
        body = source[start:end]
        code = normalized(body)
        branch = "if let Some(semantic) = semantic {"
        if code.count(branch) != 1:
            raise PROOF.VerificationFailure("canonical semantic branch is not unique")
        opening = code.index(branch) + len(branch) - 1
        closing = PROOF._matching_delimiter(code, opening, "{", "}")
        if closing is None:
            raise PROOF.VerificationFailure("canonical semantic branch is not closed")
        sliced = "fn semantic_owner_boundary() {" + body[opening + 1 : closing] + "}"
        rule = {**self.worker_rule, "function": "fn semantic_owner_boundary("}
        PROOF._verify_function_order(
            {"required_function_order": [rule]}, normalized(sliced), STATE, sliced
        )

    def rewrite(
        self,
        function: str,
        old: str,
        new: str,
        *,
        source: str | None = None,
        after: str | None = None,
    ) -> str:
        original = self.source if source is None else source
        start, end = function_span(original, function)
        body = original[start:end]
        search_start = body.index(after) if after is not None else 0
        self.assertIn(old, body[search_start:])
        offset = body.index(old, search_start)
        return original[: start + offset] + new + original[start + offset + len(old) :]

    def rejects(self, source: str) -> None:
        with self.assertRaises(PROOF.VerificationFailure):
            self.verify(source)

    def test_current_typed_entry_and_actual_semantic_worker_pass(self):
        self.verify(self.source)

    def test_foreign_published_identity_guard_cannot_be_removed_or_inverted(self):
        for replacement in ("if false", "if published.identity() == self.identity()"):
            with self.subTest(replacement=replacement):
                self.rejects(
                    self.rewrite(ENTRY, "if published.identity() != self.identity()", replacement)
                )

    def test_identity_rejection_must_precede_the_typed_handoff(self):
        changed = self.rewrite(ENTRY, DELEGATE, "self.bypassed_published_admission()")
        changed = self.rewrite(
            ENTRY,
            "if published.identity() != self.identity()",
            DELEGATE + ".await?; if published.identity() != self.identity()",
            source=changed,
        )
        self.rejects(changed)

    def test_published_handoff_cannot_be_replaced_by_a_raw_record_or_fixture(self):
        for replacement in (
            "self.start_canonical_intelligence_record(published.record())",
            "self.start_canonical_intelligence_source(CanonicalRunStartSource::Fixture(published.record()))",
        ):
            with self.subTest(replacement=replacement):
                self.rejects(self.rewrite(ENTRY, DELEGATE, replacement))

    def test_the_only_handoff_cannot_be_hidden_in_an_uncalled_branch_or_closure(self):
        awaited = DELEGATE + "\n            .await"
        for replacement in (
            "if false { " + awaited + " } else { Ok(None) }",
            "let unused = async { " + awaited + " }; Ok(None)",
        ):
            with self.subTest(replacement=replacement):
                self.rejects(self.rewrite(ENTRY, awaited, replacement))

    def test_every_original_semantic_owner_boundary_remains_effective(self):
        for old, new in (
            (CUSTODY, "let custody = invocation_custody"),
            ("deadline.min(invocation_context.deadline())", "invocation_context.deadline()"),
            (".run_retained_owner_work_until(deadline, move ||", ".run_owner_work_until(deadline, move ||"),
            ("custody.state.finish_canonical_semantic_owner_work(", "custody.state.bypassed_semantic_owner_work("),
            ("custody.state.finish_registered_software_owner_work(", "custody.state.bypassed_registered_software_owner_work("),
            ("drop(custody);", ""),
        ):
            with self.subTest(boundary=old):
                self.rejects(self.rewrite(SOURCE, old, new, after=CUSTODY))

    def test_comment_cannot_supply_the_original_deadline_clamp(self):
        marker = "deadline.min(invocation_context.deadline())"
        self.rejects(
            self.rewrite(
                SOURCE, marker, "deadline /* " + marker + " */", after=CUSTODY
            )
        )

    def test_semantic_custody_cannot_be_dropped_before_owner_completion(self):
        changed = self.rewrite(SOURCE, "drop(custody);", "", after=CUSTODY)
        finish = "let result = custody.state.finish_canonical_semantic_owner_work("
        changed = self.rewrite(
            SOURCE,
            finish,
            "drop(custody);\n                    " + finish,
            source=changed,
            after=CUSTODY,
        )
        self.rejects(changed)

    def test_later_physical_branch_cannot_supply_a_missing_semantic_drop(self):
        changed = self.rewrite(SOURCE, "drop(custody);", "", after=CUSTODY)
        self.assertIn("drop(custody);", changed)
        self.rejects(changed)


if __name__ == "__main__":
    unittest.main()
