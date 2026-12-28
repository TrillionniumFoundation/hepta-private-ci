"""D01-D08: actual task, Observer, original input, and measured-process controls."""
from fractions import Fraction
from hashlib import sha256
import base64
import os
import signal
import time

from control_base_v1 import ControlBase
from control_support_v1 import Context, old, wire
from direct_pair_collect import observed_deadline_breach
from direct_pair_process import read_ready_wait4


def read_ready_child_start(path):
    """A newline terminates the collector's bounded single JSON publication."""
    if not path.is_file():
        return None
    with path.open("rb") as handle:
        raw = handle.read(32 * 1024 + 1)
    wire.require(len(raw) <= 32 * 1024, "child-start publication exceeds bound")
    if not raw.endswith(b"\n"):
        return None
    # Framing is not part of canonical JSON. Remove exactly the confirmed
    # terminator; preserve every other byte so extra whitespace still refuses.
    value = wire.decoded(raw[:-1], 32 * 1024)
    wire.require(type(value) is dict and set(value) == {
        "collector_pid", "child_pid", "owned_pgid", "started_monotonic_ns"},
        "complete child-start fields differ")
    wire.require(all(type(value[key]) is int and value[key] > 0
                     for key in ("collector_pid", "child_pid", "owned_pgid"))
                 and value["collector_pid"] == value["owned_pgid"]
                 and type(value["started_monotonic_ns"]) is int
                 and value["started_monotonic_ns"] >= 0,
                 "complete child-start identities differ")
    return value


class AcceptanceControls(ControlBase):
    def test_D01_unknown_propensity_is_not_ope(self):
        context = self.context()
        context.register()
        intent, request = context.prepare(do_prepare=False)
        row = wire.decoded(request, wire.MAX_REQUEST)
        self.assertNotIn("propensity", row)
        self.assertNotIn("candidate_set", row)
        self.altered_native_request(context, "unknown-propensity", intent, request,
                                    lambda value: value.update({"propensity": "unknown"}))
        self.altered_native_request(context, "ope-type-substitution", intent, request,
                                    lambda value: value.update({"record_type": "ProductionDecisionV2"}))
        # These two rejections reach the actual closed Rust reader; no arm or
        # existing OPE evaluator is called.
        self.assertEqual([kind for _, kind in context.commands()], ["bridge-admit", "bridge-admit"])
        self.snapshot(context, "closed-type-evidence")

    def test_D02_two_real_arms_one_whole_batch(self):
        context = self.ready()
        result, saved, report = self.successful(context)
        envelope = wire.decoded(saved["original"], wire.MAX_ORIGINAL)
        old_run, new_run = envelope["arms"]["Parent"], envelope["arms"]["Candidate"]
        self.assertEqual(old_run["input_b64"], new_run["input_b64"])
        self.assertNotEqual(old_run["stdout_b64"], new_run["stdout_b64"])
        self.assertEqual(len(report["components"]), 2)
        self.assertEqual((report["planned_tasks"], report["observed_pairs"], report["missing_pairs"]), (2, 2, 0))
        trial = context.state()[0]["trial-one"]
        self.assertEqual(len(trial["units"]), 1)
        unit = trial["units"][0]
        self.assertEqual((unit.parent_quality, unit.candidate_quality), (Fraction(0), Fraction(1)))
        for role, field, costs in [("Parent", "parent_costs", unit.parent_costs),
                                   ("Candidate", "candidate_costs", unit.candidate_costs)]:
            receipt = wire.decoded(base64.b64decode(envelope["arms"][role]["receipt_b64"]), 32 * 1024)
            self.assertEqual(costs, (Fraction(receipt["reported_owned_cpu_ns"]), Fraction(receipt["wall_ns"])))
            self.assertEqual([old.fraction_read(row["amount"]) for row in report[field]], list(costs))
            self.assertTrue(receipt["scope_complete"])
            self.assertEqual(receipt["schema"], "hepta-direct-owned-wait4-v2")
            self.assertFalse(receipt["timed_out"])
            self.assertFalse(receipt["kill_requested"])
            command = wire.decoded(base64.b64decode(envelope["arms"][role]["collector_request_b64"]), wire.MAX_REQUEST)
            self.assertLess(receipt["wall_ns"], command["wall_budget_ns"])
            self.assertFalse(receipt["collector_cpu_included"])
            self.assertFalse(receipt["persistence_cost_included"])
            self.assertGreater(receipt["wall_ns"], 0)
        self.assertEqual(len(report["cost_receipt_sha256"]), 6)
        self.assertEqual(len(envelope["common_processes"]), 3)
        postlude = wire.decoded(result.original_postlude, wire.MAX_POSTLUDE)
        self.assertTrue(postlude["phase_complete"])
        self.assertGreater(postlude["wall_ns"], 0)
        self.assertGreaterEqual(postlude["current_process_cpu_ns"], 0)
        self.assertIn("later-replays", postlude["excludes"])
        self.assertTrue(all(postlude[field] is False for field in wire.FALSE_FLAGS))
        self.assertEqual({key: value for key, value in self.counts(context).items() if key != "total"},
                         {"Parent": 1, "Candidate": 1, "Observer": 1})
        self.snapshot(context, "original-two-arm-one-unit")

    def test_D03_exact_input_environment_artifact_call(self):
        context = self.context("request-fields")
        context.register()
        intent, request = context.prepare(do_prepare=False)
        for field in ("input_sha256", "environment_sha256", "candidate_call_id"):
            def change(value, field=field):
                value["plan"]["tasks"][0][field] = "changed-call" if field.endswith("call_id") else "a" * 64
            self.altered_native_request(context, field, intent, request, change)
        changed_artifact = self.ready("artifact-changed")
        original = changed_artifact.candidate_path.read_bytes()
        (changed_artifact.root / "original-candidate.bin").write_bytes(original)
        changed_artifact.candidate_path.write_bytes(wire.canonical({"offset": 9}))
        self.deny("actual-artifact-pin", lambda: changed_artifact.owner.execute_once("trial-one", "attempt-one"))
        self.no_execution(changed_artifact)
        self.snapshot(changed_artifact, "actual-artifact-refusal")
        wrong_input = self.ready("signed-wrong-input", fault="wrong-input")
        self.failed_original(wrong_input, "signed-actual-input-mismatch")
        self.assertEqual(self.counts(wrong_input)["Observer"], 1)
        self.snapshot(wrong_input, "signed-input-failure-retained")

    def test_D04_actual_role_and_signature_checks(self):
        for name, kwargs in [("signature", {"fault": "bad-signature"}),
                             ("controller", {"collision": True})]:
            with self.subTest(name=name):
                context = self.ready(name, **kwargs)
                saved, envelope = self.failed_original(context, name + "-actual-verifier")
                self.assertIsNotNone(envelope["observer"])
                self.assertEqual(self.counts(context)["Parent"], 1)
                self.assertEqual(self.counts(context)["Candidate"], 1)
                self.snapshot(context, name + "-originals")

    def test_D05_confirmed_failure_uses_frozen_zero_rule(self):
        context = self.ready(candidate={"offset": 1, "exit_code": 7})
        _, saved, report = self.successful(context)
        self.assertEqual(report["candidate_physical"]["failed"], 2)
        self.assertEqual(sum(row["candidate_accepted"] for row in report["components"]), 0)
        envelope = wire.decoded(saved["original"], wire.MAX_ORIGINAL)
        receipt = wire.decoded(base64.b64decode(envelope["arms"]["Candidate"]["receipt_b64"]), 32 * 1024)
        self.assertEqual(receipt["exit_code"], 7)
        self.assertTrue(receipt["scope_complete"])
        self.assertEqual(len(report["candidate_costs"]), 2)
        self.snapshot(context, "known-failure-still-charged")

    def test_D06_timeout_and_missing_are_distinct(self):
        # Pure classifier boundaries add no process, arm, model or Observer.
        budget = 100_000_000
        boundaries = []
        for wall, expected in ((budget - 1, False), (budget, True), (budget + 1, True)):
            self.assertEqual(observed_deadline_breach(wall, budget), expected)
            boundaries.append({"wall_ns": wall, "budget_ns": budget, "timed_out": expected})
        self.note("pure-deadline-boundaries", {
            "scope": "pure-receipt-policy-validation-not-execution-or-quality",
            "rows": boundaries, "additional_arm_starts": 0,
        })
        timeout = self.ready("confirmed-timeout", candidate={"offset": 1, "sleep_ms": 1500},
                             budget_ns=100_000_000)
        _, timed_saved, report = self.successful(timeout)
        timed_envelope = wire.decoded(timed_saved["original"], wire.MAX_ORIGINAL)
        timed_receipt = wire.decoded(base64.b64decode(timed_envelope["arms"]["Candidate"]["receipt_b64"]), 32 * 1024)
        self.assertTrue(timed_receipt["timed_out"])
        self.assertGreaterEqual(timed_receipt["wall_ns"], budget)
        self.assertIs(type(timed_receipt["kill_requested"]), bool)
        # A late natural exit remains timed out without claiming it was killed.
        self.assertEqual(report["candidate_physical"]["timed_out"], 2)
        self.assertEqual(sum(row["candidate_accepted"] for row in report["components"]), 0)
        self.snapshot(timeout, "actual-deadline-failure")
        pending = self.ready("missing-observation", fault="missing-quality")
        saved, _ = self.failed_original(pending, "unknown-quality-not-zero")
        diagnostic = wire.decoded(saved["report"], wire.MAX_REPORT)
        self.assertEqual((diagnostic["usability"], diagnostic["missing_pairs"]), ("MissingQuality", 1))
        self.assertEqual(diagnostic["components"], [])
        cancelled = self.ready("confirmed-cancellation", candidate={"offset": 1, "signal_self": 15})
        saved, _ = self.failed_original(cancelled, "cancelled-is-not-known-task-failure")
        diagnostic = wire.decoded(saved["report"], wire.MAX_REPORT)
        self.assertEqual((diagnostic["candidate_physical"]["cancelled"], diagnostic["missing_pairs"]), (2, 2))
        self.assertEqual(diagnostic["components"], [])
        self.snapshot(cancelled, "actual-signal-status-stays-nonnumeric")
        no_zero = self.context("unregistered-failure", candidate={"offset": 1, "exit_code": 7})
        no_zero.register()
        no_zero.prepare(rule="NoNumericFailure")
        saved, _ = self.failed_original(no_zero, "failure-rule-not-retrofitted")
        diagnostic = wire.decoded(saved["report"], wire.MAX_REPORT)
        self.assertEqual(diagnostic["missing_pairs"], 2)
        self.assertEqual(diagnostic["components"], [])
        self.snapshot(no_zero, "unregistered-failure-stays-pending")

    def test_D07_full_task_manifest_is_required(self):
        for name, kwargs in [
            ("observer-omit", {"fault": "omit-task"}),
            ("observer-duplicate", {"fault": "duplicate-task"}),
            ("output-extra", {"candidate": {"offset": 1, "extra_task": True}}),
            ("output-missing", {"candidate": {"offset": 1, "omit_last": True}}),
        ]:
            with self.subTest(name=name):
                context = self.ready(name, **kwargs)
                saved, envelope = self.failed_original(context, name + "-closed-cohort")
                self.assertEqual(len(envelope["arms"]), 2)
                if name == "output-missing":
                    report = wire.decoded(saved["report"], wire.MAX_REPORT)
                    self.assertEqual((report["planned_tasks"], report["missing_pairs"]), (2, 1))
                    self.assertEqual(report["candidate_physical"]["indeterminate"], 1)
                self.snapshot(context, name + "-no-dropped-row")

    def test_D08_missing_wait4_is_not_complete_cost(self):
        # Bounded file-publication checks are pure fixture controls, not OS
        # execution receipts. They are never passed to an Observer or a prefix.
        pure = self.root / "pure-publication-boundaries"
        pure.mkdir()
        raw = wire.canonical({"scope": "pure-marker-validation-only"})
        (pure / "wait4.json").write_bytes(raw)
        marker = sha256(raw).hexdigest().encode("ascii")
        for size in (0, 17, 63):
            (pure / "wait4.complete").write_bytes(marker[:size])
            self.assertIsNone(read_ready_wait4(pure))
        (pure / "wait4.complete").write_bytes(marker)
        self.assertEqual(read_ready_wait4(pure), raw)
        (pure / "wait4.complete").write_bytes(b"z" * 64)
        self.deny("pure-complete-marker-mismatch", lambda: read_ready_wait4(pure))
        (pure / "wait4.complete").write_bytes(marker + b"x")
        self.deny("pure-oversized-marker", lambda: read_ready_wait4(pure))
        start_path = pure / "child-started.json"
        pure_start = {"collector_pid": 1, "child_pid": 2, "owned_pgid": 1, "started_monotonic_ns": 0}
        start_raw = wire.canonical(pure_start)
        start_path.write_bytes(start_raw[:17])
        self.assertIsNone(read_ready_child_start(start_path))
        start_path.write_bytes(start_raw)
        self.assertIsNone(read_ready_child_start(start_path))
        start_path.write_bytes(start_raw + b"\n")
        self.assertEqual(read_ready_child_start(start_path), pure_start)
        start_path.write_bytes(wire.canonical({"not": "a complete child record"}) + b"\n")
        self.deny("pure-complete-child-start-mismatch", lambda: read_ready_child_start(start_path))
        self.note("pure-publication-boundaries", {
            "scope": "file-format-validation-with-synthetic-bytes-not-process-provenance",
            "wait4_marker_checks": 6, "child_start_checks": 4, "additional_arm_starts": 0,
        })
        context = self.ready(parent={"offset": 0, "sleep_ms": 2000})
        child = context.child("normal", "missing-collector-child")
        owned, started = None, None
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline:
            for command, kind in context.commands():
                if kind == "arm-Parent":
                    candidate = context.root / "host-archive" / command / "owned"
                    ready = read_ready_child_start(candidate / "child-started.json")
                    if ready is not None:
                        owned, started = candidate, ready
                        break
            if owned is not None:
                break
            time.sleep(0.002)
        self.assertIsNotNone(owned)
        self.assertFalse((owned / "wait4.complete").exists())
        self.assertEqual(started["collector_pid"], started["owned_pgid"])
        self.note("actual-owned-group-termination-request", {
            "owned": str(owned), "original_child_started": started,
            "no_original_wait4_marker_at_request": True,
        })
        os.killpg(started["owned_pgid"], signal.SIGKILL)
        Context.join(child, (1,))
        self.assertFalse((owned / "wait4.complete").exists())
        cleanup = wire.decoded((owned / "collector-cleanup.json").read_bytes(), 32 * 1024)
        self.assertEqual(cleanup["schema"], "hepta-direct-owned-cleanup-v3")
        self.assertFalse(cleanup["original_wait4_confirmed"])
        self.assertEqual(cleanup["failure"]["type"], "Refusal")
        self.assertTrue(cleanup["signal"]["attempted"])
        self.assertEqual(cleanup["wait4"]["returned_pid"], started["collector_pid"])
        self.assertEqual(cleanup["wait4_pid"], started["collector_pid"])
        self.assertIsInstance(cleanup["wait4_status"], int)
        self.assertFalse(cleanup["owned_handle_quarantined"])
        # A returned second group signal and actual collector reap do not
        # reconstruct the missing command-child completion/cost original.
        self.assertTrue(cleanup["collector_reaped"])
        self.assertEqual(cleanup["group_signal_acknowledged"], cleanup["signal"]["returned"])
        self.assertFalse(cleanup["cleanup_confirmed"])
        self.assertTrue(cleanup["unknown_group_tail"])
        controller = wire.decoded((owned.parent / "controller-failure.json").read_bytes(), 32 * 1024)
        self.assertEqual(controller["type"], "Refusal")
        self.assertTrue(controller["owned_cleanup"]["publication"]["result"]["returned"])
        self.assertEqual(controller["owned_cleanup"]["attempted_cleanup_frame_sha256"],
                         sha256((owned / "collector-cleanup.json").read_bytes()).hexdigest())
        saved, envelope = self.original(context)
        self.assertIsNotNone(saved["failure"])
        self.assertIsNone(saved["sealed"])
        self.assertEqual(context.owner.readback("trial-one").committed_units, 0)
        self.assertEqual(envelope["arms"], {})
        self.assertIsNone(envelope["observer"])
        before_commands = context.commands()
        before_counts = self.counts(context)
        before_claims = self.claims(context)
        archive = context.root / "host-archive"

        def prefix_bytes(commands):
            result = {}
            for name, _ in commands:
                directory = archive / name
                self.assertFalse(directory.is_symlink())
                for path in sorted(directory.rglob("*")):
                    self.assertFalse(path.is_symlink())
                    if path.is_file():
                        result[path.relative_to(archive).as_posix()] = path.read_bytes()
            return result

        before_bytes = prefix_bytes(before_commands)
        self.note("before-recovery-original-command-bytes", {
            "commands": before_commands,
            "files": {name: {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}
                      for name, raw in before_bytes.items()},
            "scope": "actual complete command-prefix bytes before the one recovery read",
        })
        retry = Context.open(context.root).owner.execute_once("trial-one", "attempt-one")
        after_commands = context.commands()
        self.assertEqual(after_commands[:-1], before_commands)
        self.assertEqual(after_commands[-1], (retry.completion_call_id, "completion-cost"))
        self.assertEqual(prefix_bytes(before_commands), before_bytes)
        self.assertEqual(self.counts(context), {**before_counts, "total": before_counts["total"] + 1})
        self.assertEqual(self.counts(context)["Parent"], 1)
        self.assertEqual(self.counts(context)["Candidate"], 0)
        self.assertEqual(self.counts(context)["Observer"], 0)
        self.assertEqual(self.claims(context), before_claims)
        after_saved = context.state()[1]["attempt-one"]
        for field in ("claim", "original", "report", "sealed", "receipt", "failure", "postlude"):
            self.assertEqual(after_saved[field], saved[field], field)
        self.assertEqual(retry.original_postlude, saved["postlude"])
        self.assertFalse(retry.current_complete)
        self.assertEqual(retry.committed_units, 0)
        self.assertTrue(wire.decoded(
            (owned / "collector-cleanup.json").read_bytes(), 32 * 1024)["unknown_group_tail"])

        completion = archive / retry.completion_call_id
        self.assertEqual({path.name for path in completion.iterdir()}, {
            "kind.txt", "completion.request.json", "completion.finish.json"})
        self.assertTrue(all(path.is_file() and not path.is_symlink() for path in completion.iterdir()))
        self.assertFalse((completion / "owned").exists())
        request = wire.decoded((completion / "completion.request.json").read_bytes(), wire.MAX_POSTLUDE)
        finish = wire.decoded((completion / "completion.finish.json").read_bytes(), wire.MAX_POSTLUDE)
        self.assertEqual(request["schema"], "hepta-direct-completion-cost-request-v1")
        self.assertEqual(request["trial_id"], "trial-one")
        self.assertEqual(request["attempt_id"], "attempt-one")
        self.assertEqual(request["entry"], "recover-original")
        self.assertTrue(request["missing_finish_means_unknown_cost"])
        self.assertEqual(finish["schema"], "hepta-direct-pair-postlude-v1")
        self.assertEqual(finish["completion_call_id"], retry.completion_call_id)
        self.assertEqual(finish["attempt_id"], "attempt-one")
        self.assertEqual(finish["entry"], "retained-original-recovery")
        self.assertEqual(finish["last_phase"], "recover-original")
        self.assertFalse(finish["phase_complete"])
        self.assertEqual(request["pid"], os.getpid())
        self.assertEqual(finish["pid"], os.getpid())
        self.assertEqual(finish["cpu_scope"], "current-python-process-only-no-descendant-subtraction")
        self.assertEqual(finish["end"], "before-postlude-state-read-and-write")
        self.assertEqual(finish["excludes"], [
            "postlude-record-read-write", "other-process-cpu", "prior-lifecycle", "later-replays"])
        for field in ("wall_ns", "current_process_cpu_ns"):
            self.assertIs(type(finish[field]), int)
            self.assertGreaterEqual(finish[field], 0)
        for field in wire.FALSE_FLAGS:
            self.assertIs(request[field], False)
            self.assertIs(finish[field], False)
        self.note("one-recovery-cost-without-new-process", {
            "new_entry": after_commands[-1], "request": request, "finish": finish,
            "old_command_prefix_bytes_equal": True, "old_claimed_original_fields_equal": True,
            "permanent_claims_equal": True, "new_owned_processes": 0,
            "original_unknown_tail_retained": True, "production_reward_authorized": False,
        })
        self.snapshot(context, "unconfirmed-cost-original-failure")
