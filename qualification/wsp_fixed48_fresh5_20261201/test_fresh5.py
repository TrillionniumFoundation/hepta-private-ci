"""Four new public interface/retention controls, never original science.

The evaluator seam below returns predeclared manufactured arrays. No original
head, graph, H, policy DP, exact policy DP, solver or sampler function is called.
Physical journaling/grouping/fsync and the new controller/guard code are real.
This suite does not qualify a provider, private input, numeric capsule or owner.
"""
import contextlib
from fractions import Fraction
from pathlib import Path
import json
import os
import struct
import sys
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent / "source"))
import numpy as np
import controller as C
import family as F
import sequential_statistics as E
import policy_guards as Q
import capacity as K
import paired_world as P
import world_journal as J
import frame_groups as G

COUNTS = dict(real_model_calls=0, real_H_calls=0, real_head_calls=0,
              real_policy_DPs=0, real_exact_DPs=0, real_solver_calls=0,
              scientific_entropy_calls=0, mocked_head_returns=0,
              mocked_policy_returns=0, mocked_certificate_returns=0,
              physical_worlds_committed=0, physical_checkpoint_acks=0)


def pair(q):
    q = Fraction(q)
    return dict(numerator=str(q.numerator), denominator=str(q.denominator))


def write(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    return C.record(path, value)


@contextlib.contextmanager
def public_root(name):
    base = Path(os.environ["FRESH5_PUBLIC_CONTROL_ROOT"])
    root = base / name
    root.mkdir(parents=True, exist_ok=False)
    # Complete manufactured failure/success bytes remain in the official
    # artifact. No cleanup deletes an unexpected test-failure prefix.
    yield str(root)


def make_controller_root(path):
    """Public metadata only; no real source, private input or owner execution."""
    root = Path(path)
    root.mkdir()
    marker = b"# public controller source-binding fixture\n"
    method = dict(source_files={"marker.py": C.pin(marker)})
    write(root / "METHOD_PROTOCOL.json", method)
    entries = {}
    present = {"draw", "batches/000", "batches/007", "batches/008", "batches/009"}
    for name in ["draw"] + [f"batches/{i:03}" for i in range(64)]:
        request = dict(public_fixture=name)
        config = dict(no_private_inputs=True)
        protocol = dict(public_fixture=name)
        entries[name] = dict(name=name, request=C.pin(C.canonical(request)),
                             config=C.pin(C.canonical(config)),
                             protocol=C.pin(C.canonical(protocol)))
        if name in present:
            job = root / name
            (job / "source").mkdir(parents=True)
            (job / "source/marker.py").write_bytes(marker)
            write(job / "REQUEST.json", request)
            write(job / "INPUTS.json", config)
            write(job / "source/PROTOCOL.json", protocol)
    # Only the admitted job's source/config plus prior-prefix metadata are
    # exercised. Receipt completion is an explicit mock, not scientific proof.
    for i in range(10):
        write(root / f"batches/{i:03}/READBACK.json",
              dict(public_fixture=f"batches/{i:03}", no_science=True))
    write(root / "PRE_ENTROPY_SEAL.json", dict(draw=entries["draw"]))
    write(root / "BATCH_PLAN_SEAL.json",
          dict(jobs=[entries[f"batches/{i:03}"] for i in range(64)]))
    return root


def cycle_record(root, last, allow=True, failed=False):
    return dict(last_completed_batch=last, complete_batches=last + 1,
                method_protocol=C.pin((root / "METHOD_PROTOCOL.json").read_bytes()),
                decision=dict(allow_next_complete_cycle=allow,
                              empirical_qualification_failed=failed),
                lineage=[dict(index=i, readback=C.pin(
                    (root / f"batches/{i:03}/READBACK.json").read_bytes()))
                    for i in range(last + 1)])


def control_seams():
    """Caller-trusted previous receipts are seams, not mocked scientific success."""
    return (
        patch.object(C.shutil, "disk_usage", return_value=SimpleNamespace(free=C.CAP)),
        patch.object(C, "saved", return_value={"manufactured_receipt_seam": True}),
        patch.object(C, "qualified", return_value={"manufactured_owner_seam": True}),
        patch.object(C, "complete", return_value={"manufactured_readback_seam": True}),
        patch.object(C, "observed", return_value={"never_spawned": True}),
    )


class FakeVG:
    """Only deterministic literal-array callbacks; no numeric model or DP."""
    def __init__(self, fail_fifth=False):
        self.WORK = dict(hidden_forward_calls=0, own_graphs=0, own_optimal_DPs=0)
        self.last = None
        self.fail_fifth = fail_fifth

    def strict_scores(self, head, hidden):
        self.last = int(head[0, 0])
        n = len(hidden)
        scores = np.zeros((n, 6), dtype="<f8")
        scores[:, 0] = -0.0
        scores[:, 1] = self.last / 8.0
        belief = np.full(n, 0.5, dtype="<f8")
        logits = np.zeros((n, 4), dtype="<f8")
        logits[:, 2] = -0.0
        COUNTS["mocked_head_returns"] += 1
        return scores, belief, logits

    def evaluate(self, graph, scores, occupancy):
        if self.fail_fifth and self.last == 4:
            raise ArithmeticError("manufactured fifth-policy failure after returned head")
        n = len(graph["states"])
        actions = np.full(n, self.last % 2, dtype="<i8")
        values = np.full(n, self.last / 8.0, dtype="<f8")
        occ = np.zeros(n, dtype="<f8")
        occ[0] = 1.0
        occ[-1] = -0.0
        advantages = np.full(n, self.last / 8.0, dtype="<f8")
        COUNTS["mocked_policy_returns"] += 1
        return (dict(utility=self.last / 8.0, manufactured=True),
                dict(actions=actions, values=values, occupancy=occ,
                     advantages=advantages))


class FakeExact:
    def __init__(self, vg):
        self.vg = vg

    @staticmethod
    def pair(q):
        return pair(q)

    def certify(self, graph, keep, candidate):
        COUNTS["mocked_certificate_returns"] += 1
        return dict(status="EXACT_STORED_GRAPH_ALGEBRA_COMPLETED",
                    initial_delta=pair(Fraction(self.vg.last, 8)),
                    exact_PDI_residual=pair(0),
                    reached_negative_advantage_nodes=int(self.vg.last == 4),
                    manufactured=True)


def public_world(groups, index, fail_fifth=False):
    graph = dict(states=[dict(tick=0), dict(tick=1)],
                 public=dict(manufactured_world=index))
    hidden = np.zeros((2, 49), dtype="<f8")
    hidden[:, 0] = -0.0
    hidden[:, 48] = 1.0
    heads = {name: np.zeros((4, 49), dtype="<f8") for name in P.ARMS}
    for i, name in enumerate(P.ARMS):
        heads[name][0, 0] = float(i)
    pins = {name: P.array_hash(head) for name, head in heads.items()}
    journal = J.Journal(groups.root / "CURRENT_WORLD.bin", index,
                        graph["public"], groups.work)
    journal.register("graph", graph)
    journal.register("hidden", hidden)
    for stage in ("GRAPH_STARTED", "GRAPH_RETURNED", "GRAPH_COMPLETED",
                  "FEATURES_STARTED", "FEATURES_COMPLETED",
                  "HIDDEN_STARTED", "HIDDEN_COMPLETED"):
        journal.register("observation_" + stage, dict(manufactured=True))
        journal.checkpoint(stage, None)
    prefix = {}
    vg = FakeVG(fail_fifth)
    try:
        with patch.object(P, "graph_contract",
                          return_value=dict(states=2, manufactured=True)):
            result, raw = P.evaluate_world(graph, hidden, heads, pins, "IID",
                                          vg, FakeExact(vg), groups.work,
                                          prefix=prefix, sink=journal)
        return result, raw, prefix
    finally:
        journal.close()


class Fresh5InterfaceControls(unittest.TestCase):
    def test_01_preexecution_refusal_is_terminal_and_claim_is_not_replayed(self):
        with public_root("control_1") as td:
            root = make_controller_root(Path(td) / "disk")
            with patch.object(C.shutil, "disk_usage",
                              return_value=SimpleNamespace(free=C.CAP - 1)), \
                 patch.object(C, "observed") as start:
                with self.assertRaisesRegex(ValueError, "disk backpressure"):
                    C.invoke(root, "draw")
                first = (root / "STUDY_STOP.json").read_bytes()
                stopped = C.read(root / "STUDY_STOP.json")
                self.assertEqual(stopped["phase"], "PRE_EXECUTION_ADMISSION")
                self.assertFalse(stopped["scientific_execution_may_have_started"])
                self.assertFalse(stopped["science_owner_launch_attempted"])
                self.assertFalse(stopped["preexecution_claim_acknowledged"])
                self.assertFalse((root / "draw/PREEXECUTION.json").exists())
                with self.assertRaisesRegex(ValueError, "whole study stopped"):
                    C.invoke(root, "draw")
                self.assertEqual((root / "STUDY_STOP.json").read_bytes(), first)
                start.assert_not_called()
            root = make_controller_root(Path(td) / "source")
            (root / "draw/source/marker.py").write_bytes(b"# changed after seal\n")
            with patch.object(C.shutil, "disk_usage",
                              return_value=SimpleNamespace(free=C.CAP)), \
                 patch.object(C, "observed") as start:
                with self.assertRaisesRegex(ValueError, "frozen source changed"):
                    C.invoke(root, "draw")
                self.assertFalse(C.read(root / "STUDY_STOP.json")[
                    "scientific_execution_may_have_started"])
                start.assert_not_called()
            root = make_controller_root(Path(td) / "claim")
            original_claim = write(root / "draw/PREEXECUTION.json",
                                   dict(attempt=1, outcome="UNKNOWN"))
            with patch.object(C, "observed") as start:
                with self.assertRaisesRegex(ValueError, "no replay"):
                    C.invoke(root, "draw")
                stopped = C.read(root / "STUDY_STOP.json")
                self.assertEqual(stopped["phase"], "PREVIOUS_CLAIM_PRESENT")
                self.assertTrue(stopped["scientific_execution_may_have_started"])
                self.assertFalse(stopped["science_owner_launch_attempted"])
                self.assertEqual(C.pin((root / "draw/PREEXECUTION.json").read_bytes()),
                                 original_claim)
                start.assert_not_called()

    def test_02_first_eight_and_balanced_cycle_admission(self):
        with public_root("control_2") as td:
            with patch.object(F, "collect") as collect:
                for last in (-1, 0, 5, 6, 8):
                    with self.assertRaisesRegex(ValueError, "first full128"):
                        F.checkpoint(Path(td), last, {}, lambda: None)
                collect.assert_not_called()
            for index in (0, 7):
                root = make_controller_root(Path(td) / f"first_{index}")
                a, b, c, d, e = control_seams()
                with a, b, c, d, e as start:
                    C.invoke(root, f"batches/{index:03}")
                    self.assertEqual(start.call_count, 2)
                    self.assertFalse((root / "STUDY_STOP.json").exists())
                    self.assertIsNone(C.read(root / f"batches/{index:03}/PREEXECUTION.json")[
                        "previous_cycle"])
            root = make_controller_root(Path(td) / "missing_cycle")
            a, b, c, d, e = control_seams()
            with a, b, c, d, e as start:
                with self.assertRaises(FileNotFoundError):
                    C.invoke(root, "batches/008")
                start.assert_not_called()
                self.assertFalse(C.read(root / "STUDY_STOP.json")[
                    "scientific_execution_may_have_started"])
            root = make_controller_root(Path(td) / "continue_pair")
            write(root / "CYCLE_007.json", cycle_record(root, 7))
            a, b, c, d, e = control_seams()
            with a, b, c, d, e as start:
                C.invoke(root, "batches/008")
                C.invoke(root, "batches/009")
                self.assertEqual(start.call_count, 4)
                for index in (8, 9):
                    self.assertEqual(C.read(root / f"batches/{index:03}/PREEXECUTION.json")[
                        "previous_cycle"], C.pin((root / "CYCLE_007.json").read_bytes()))
            root = make_controller_root(Path(td) / "harm")
            write(root / "CYCLE_007.json", cycle_record(root, 7, allow=False, failed=True))
            a, b, c, d, e = control_seams()
            with a, b, c, d, e as start:
                with self.assertRaisesRegex(ValueError, "continuation gate"):
                    C.invoke(root, "batches/008")
                start.assert_not_called()

    def test_03_guard_semantics_and_partial_statistics_are_retained(self):
        reports = {"KEEP": dict(utility=0.0), "FIXED48": dict(utility=0.125)}
        cert = dict(status="EXACT_STORED_GRAPH_ALGEBRA_COMPLETED",
                    initial_delta=pair(Fraction(1, 8)),
                    exact_PDI_residual=pair(0), reached_negative_advantage_nodes=1)
        guards = Q.derive(reports, {"FIXED48": cert})
        self.assertTrue(guards["PDI_GUARD"]["accepted_fixed48"])
        self.assertFalse(guards["REACHED_A_GUARD"]["accepted_fixed48"])
        compact = Q.summary(guards)
        self.assertEqual(set(compact), {"PDI_GUARD", "REACHED_A_GUARD"})
        for row in compact.values():
            self.assertEqual(set(row), {"selected_policy", "accepted_fixed48",
                                       "utility_f64_le_hex", "difference_f64_le_hex"})
        negative = Q.derive({"KEEP": dict(utility=0.125), "FIXED48": dict(utility=0.0)},
                            {"FIXED48": dict(cert, reached_negative_advantage_nodes=0)})
        self.assertTrue(all(not row["accepted_fixed48"] for row in negative.values()))
        bad = dict(cert, exact_PDI_residual=pair(1))
        with self.assertRaisesRegex(ValueError, "exact PDI identity"):
            Q.derive(reports, {"FIXED48": bad})
        with public_root("control_3") as td:
            values = {d: [0.125] * 128 for d in E.DOMAINS}
            data = dict(differences={d: {"FIXED48": values[d]} for d in E.DOMAINS})
            with patch.object(F, "available", return_value=8), \
                 patch.object(F, "collect", return_value=data), \
                 patch.object(E, "mean_numbers", return_value=(81, 1, [81])) as mean, \
                 patch.object(E, "tail_numbers",
                              side_effect=TimeoutError("manufactured after returned mean")) as tail:
                with self.assertRaisesRegex(TimeoutError, "after returned mean"):
                    F.main(td)
                failure = C.read(Path(td) / "FAMILY_FAILURE.json")
                prefix = failure["progress"]["statistical_prefix"]
                self.assertEqual(failure["status"], "FAILED")
                self.assertFalse(failure["positive_confirmation"])
                self.assertFalse(failure["automatic_retry"])
                self.assertEqual(prefix["stage"], "TAIL_CERTIFICATE")
                self.assertTrue(prefix["results"]["IID"]["mean_gate"])
                self.assertIn("mean_certificate", prefix["results"]["IID"])
                self.assertNotIn("tail_gate", prefix["results"]["IID"])
                self.assertNotIn("OOD", prefix["results"])
                self.assertGreater(failure["work"]["paired_words_authenticated"], 0)
                self.assertFalse(list(Path(td).glob("FAMILY_RESULT_*.json")))
                mean.assert_called_once()
                tail.assert_called_once()

    def test_04_real_five_arm_frames_and_fifth_failure_prefix(self):
        with public_root("control_4") as td:
            work = {}
            groups = G.Groups(Path(td) / "complete", work)
            expected = {}
            for index in range(32):
                result, arrays, prefix = public_world(groups, index)
                raw = (groups.root / "CURRENT_WORLD.bin").read_bytes()
                recovered = J.recover(raw, {})
                self.assertEqual(recovered["tail"], "COMPLETE")
                self.assertEqual(recovered["checkpoint"]["sequence"], 43)
                self.assertEqual(recovered["checkpoint"]["stage"], "WORLD_COMPLETED")
                saved = recovered["checkpoint"]["prefix"]["raw"]
                self.assertEqual(sum(len(row) for row in saved.values()), 35)
                for arm in P.ARMS:
                    self.assertEqual(set(saved[arm]), set(arrays[arm]))
                    for name, value in arrays[arm].items():
                        self.assertEqual(saved[arm][name].dtype.str, value.dtype.str)
                        self.assertEqual(saved[arm][name].shape, value.shape)
                        self.assertEqual(saved[arm][name].tobytes(), value.tobytes())
                self.assertEqual(saved["FIXED48"]["scores"][0, 0].tobytes(),
                                 struct.pack("<d", -0.0))
                self.assertEqual(len(result["fixed48_descriptive_comparisons"]), 3)
                self.assertEqual(set(result["differences"]), set(P.ARMS[1:]))
                self.assertEqual(set(result["oracle_whole_policy_guards"]),
                                 {"PDI_GUARD", "REACHED_A_GUARD"})
                expected[index] = C.pin(raw)
                groups.commit(index)
                COUNTS["physical_worlds_committed"] += 1
            receipt = groups.finish(dict(manufactured=True, complete_worlds=32))
            self.assertEqual(receipt["worlds"], 32)
            self.assertTrue(C.read(groups.root / "MANIFEST.json")["complete"])
            self.assertEqual((groups.root / "CURRENT_WORLD.bin").read_bytes(), b"")
            self.assertEqual(work["journal_checkpoints_completed"], 32 * 43)
            COUNTS["physical_checkpoint_acks"] += work["journal_checkpoints_completed"]
            for group in groups.manifest["groups"]:
                raw = G.read(groups.root / group["name"], G.GROUP_CAP)
                members = [m for m in groups.manifest["worlds"] if m["group"] == group["name"]]
                self.assertEqual(G.inspect_group(raw, group, members, {})["tail_status"], "EMPTY")
                for member in members:
                    index, world = G.decode(raw[member["start"]:member["end"]], {}, lambda: None)
                    self.assertEqual(C.pin(world), expected[index])
            fail_work = {}
            failed = G.Groups(Path(td) / "failed", fail_work)
            with self.assertRaisesRegex(ArithmeticError, "fifth-policy failure"):
                public_world(failed, 0, fail_fifth=True)
            raw = (failed.root / "CURRENT_WORLD.bin").read_bytes()
            recovered = J.recover(raw, {})
            retained = recovered["checkpoint"]["prefix"]
            self.assertEqual(recovered["checkpoint"]["stage"], "WORLD_FAILED")
            self.assertIsNone(retained["result"])
            self.assertEqual(len(retained["reports"]), 4)
            self.assertEqual(len(retained["exact_certificates"]), 3)
            self.assertEqual(set(retained["raw"]["FIXED48"]), {"scores", "belief", "logits"})
            self.assertEqual(retained["error"]["at_checkpoint"]["stage"], "POLICY_STARTED")
            with self.assertRaisesRegex(ValueError, "only completed original world"):
                failed.commit(0)
            self.assertFalse(C.read(failed.root / "MANIFEST.json")["complete"])
            self.assertEqual((failed.root / "CURRENT_WORLD.bin").read_bytes(), raw)
            self.assertEqual(failed.manifest["worlds"], [])
            b = K.bounds()
            self.assertEqual(b["current_upper_bytes"], 7399499)
            self.assertEqual(b["thirty_two_groups_upper_bytes"], 236788644)
            self.assertEqual(b["with_additional_pending_manifest"], 308091812)
            self.assertLess(b["with_additional_pending_manifest"], 512 << 20)
            self.assertLess(b["current_upper_bytes"], J.CAP)
            self.assertEqual(K.BATCH_RECORD_CAP, 48 << 10)
            self.assertTrue(b["logs_are_post_reap_admission_cap_not_a_log_truncation_mechanism"])


if __name__ == "__main__":
    started = time.monotonic()
    cpu = time.process_time()
    names = [
        "test_01_preexecution_refusal_is_terminal_and_claim_is_not_replayed",
        "test_02_first_eight_and_balanced_cycle_admission",
        "test_03_guard_semantics_and_partial_statistics_are_retained",
        "test_04_real_five_arm_frames_and_fifth_failure_prefix",
    ]
    suite = unittest.TestSuite(Fresh5InterfaceControls(name) for name in names)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    final = dict(schema="hepta-fresh5-public-interface-control-result-v1",
                 status="PASS" if result.wasSuccessful() else "FAIL",
                 controls=names, tests_run=result.testsRun,
                 failures=len(result.failures), errors=len(result.errors),
                 counts=COUNTS, self_cpu_before_final=time.process_time() - cpu,
                 wall_before_final=time.monotonic() - started,
                 prior_tests_repeated=False, private_inputs=False,
                 numeric_or_provider_qualification=False,
                 source_root_admission=False, production_adoption=False)
    write(Path(os.environ["FRESH5_PUBLIC_CONTROL_ROOT"]).parent /
          "CONTROL_RESULT.json", final)
    print(json.dumps(final, sort_keys=True, allow_nan=False), flush=True)
    raise SystemExit(0 if result.wasSuccessful() and result.testsRun == 4 else 1)
