"""Three manufactured controls; no private checkpoint or original dataset."""
from functools import wraps
import inspect
import types
import unittest
import numpy as np
import torch
import head_evaluation as H
import test_head_evaluation as FIXTURE
import owned_metrics as M


def observe_return(namespace, name, returns):
    original = namespace[name]
    @wraps(original)
    def observed(*args, **kwargs):
        value = original(*args, **kwargs)
        returns.append(value)
        return value
    namespace[name] = observed
    return observed


class Controls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        torch.set_num_threads(1)

    def test_full_original_calls_numpy_chunks_hooks_and_return_identity(self):
        ns, net, caches, sets, pins = FIXTURE.fixture()
        sets = [x.numpy().copy() for x in sets]
        received, emitted, collect_returns, rank_returns, six_returns = [], [], [], [], []
        def feat(self, view, ids):
            received.append((view, type(ids), len(ids)))
            return caches[view]["features"][ids]
        net.feat = types.MethodType(feat, net)
        old_feat = net.__dict__["feat"]
        collect = observe_return(ns, "collect", collect_returns)
        rank = observe_return(ns, "rank", rank_returns)
        six = observe_return(ns, "six", six_returns)
        # Existing full-BP hooks are present, but the caller's snapshot phase
        # suspends their training accounting, as the real full_bp module does.
        phase = dict(callback_active=True, training_calls=0, observed=0)
        def pre(module, args):
            phase["observed"] += 1
            if not phase["callback_active"]:
                phase["training_calls"] += 1
        handle = net.register_forward_pre_hook(pre)
        old_hooks = dict(net._forward_pre_hooks)
        work = {}
        try:
            with torch.no_grad():
                result = M.evaluate_full(net, ns, sets, work,
                    lambda kind, row: emitted.append((kind, row)), lambda: None)
            self.assertEqual(net._forward_pre_hooks, old_hooks)
        finally:
            handle.remove()
        self.assertIs(result["embeddings"], collect_returns[0])
        self.assertIs(result["metrics"], six_returns[0][0])
        self.assertIs(result["directions"], six_returns[0][1])
        for row, value in zip(M.ROLES, rank_returns):
            self.assertIs(result["directions"][row[0]], value)
        self.assertEqual([(x[0], x[2]) for x in received],
                         [(0,32),(0,1),(1,32),(1,32),(1,2),(2,32),(2,32),(2,2)])
        self.assertTrue(all(x[1] is np.ndarray for x in received))
        self.assertEqual((phase["observed"], phase["training_calls"]), (8, 0))
        for role in ("encoder", "head"):
            self.assertEqual(work[f"metric_{role}_calls_completed"], 8)
            self.assertEqual(work[f"metric_{role}_rows_completed"], 165)
        self.assertEqual(work["metric_rank_calls_completed"], 6)
        self.assertEqual(work["metric_score_entries_completed"], 17424)
        self.assertEqual([x[0] for x in emitted], ["COLLECT_RETURN"]+["RANK_RETURN"]*6)
        for raw, tensor in zip(emitted[0][1]["embeddings"], collect_returns[0]):
            self.assertEqual(raw.tobytes(), tensor.detach().numpy().tobytes())
            self.assertFalse(raw.flags.writeable)
        self.assertIs(net.__dict__["feat"], old_feat)
        self.assertTrue(all(ns[k] is v for k, v in (("collect",collect),("rank",rank),("six",six))))
        self.assertEqual(H.state_pins(net), pins)
        self.assertTrue(result["audit"]["namespace_restored"])

    def test_actual_final_head_evaluator_third_rank_failure_retains_raw_prefix(self):
        ns, net, caches, sets, pins = FIXTURE.fixture()
        sets = [x.numpy().copy() for x in sets]
        ns["fail_role"] = "ia"
        collect_returns, rank_returns, emitted, work = [], [], [], {}
        collect = observe_return(ns, "collect", collect_returns)
        rank = observe_return(ns, "rank", rank_returns)
        six = ns["six"]
        with torch.no_grad(), M.retain_outputs(ns, work,
                lambda kind, row: emitted.append((kind, row)), lambda: None) as audit:
            self.assertIs(inspect.unwrap(ns["collect"]), inspect.unwrap(collect))
            self.assertIs(inspect.unwrap(ns["rank"]), inspect.unwrap(rank))
            result = H.evaluate(net, ns, caches, sets, pins,
                                FIXTURE.proposal_for(net), work)
        self.assertEqual(result["receipt"]["status"], "FAILED")
        self.assertIsNone(result["result"])
        self.assertTrue(result["receipt"]["all_state_restored"])
        self.assertEqual(H.state_pins(net), pins)
        self.assertIs(ns["collect"], collect); self.assertIs(ns["rank"], rank)
        self.assertIs(ns["six"], six); self.assertNotIn(M._ACTIVE, ns)
        self.assertNotIn("feat", net.__dict__)
        self.assertEqual(len(net._forward_hooks)+len(net._forward_pre_hooks), 0)
        self.assertEqual([x[0] for x in emitted], ["COLLECT_RETURN", "RANK_RETURN", "RANK_RETURN"])
        self.assertEqual(len(collect_returns), 1)
        self.assertEqual(len(emitted[0][1]["embeddings"]), 3)
        for raw, tensor in zip(emitted[0][1]["embeddings"], collect_returns[0]):
            self.assertEqual(raw.tobytes(), tensor.detach().numpy().tobytes())
        for (_, record), original in zip(emitted[1:], rank_returns):
            self.assertEqual(record["values"].tobytes(), original.tobytes())
        self.assertEqual([r["role"] for r in audit["matrices"]], ["it", "ti", "ia"])
        self.assertEqual([r["completed"] for r in audit["matrices"]], [True, True, False])
        self.assertEqual([r["emit_acknowledged"] for r in audit["matrices"]], [True, True, False])
        self.assertTrue(audit["matrices"][2]["opaque_partial_matrix_work"])
        self.assertEqual((work["metric_rank_calls_attempted"], work["metric_rank_calls_completed"],
                          work["metric_rank_calls_opaque"]), (3, 2, 1))
        self.assertEqual(work["metric_score_entries_completed"], 4356)
        self.assertEqual(work["cached_head_calls_completed"], 8)
        self.assertEqual(work["cached_head_rows_completed"], 165)
        self.assertNotIn("metric_encoder_calls_attempted", work)
        self.assertTrue(audit["namespace_restored"])
        # A context that exited normally does not override the evaluator's
        # FAILED receipt or assert that the synchronous sink was durable.
        self.assertFalse(audit["sink_ack_is_durability_proof"])

    def test_sink_budget_nonfinite_prefix_and_double_wrap_restoration(self):
        ns, net, _, _, pins = FIXTURE.fixture()
        original_collect, original_rank = ns["collect"], ns["rank"]
        with M.retain_outputs(ns, {}, lambda *_: None, lambda: None):
            with self.assertRaisesRegex(ValueError, "nonnested"):
                with M.retain_outputs(ns, {}, lambda *_: None, lambda: None):
                    self.fail("nested wrapper must reject before a source call")
        self.assertEqual(ns["rank_trace"], [])
        for fault in ("sink", "budget", "nonfinite"):
            with self.subTest(fault=fault):
                emitted, work = [], {}
                def emit(kind, row):
                    emitted.append((kind, row))
                    if fault == "sink": raise OSError("manufactured lost sink acknowledgment")
                def budget():
                    if fault == "budget" and emitted: raise TimeoutError("post-ack budget")
                query = torch.full((3,16), float("nan") if fault == "nonfinite" else 0.25)
                error = OSError if fault == "sink" else TimeoutError if fault == "budget" else ValueError
                with self.assertRaises(error):
                    with M.retain_outputs(ns, work, emit, budget) as audit:
                        ns["rank"](query, query, "it", 3)
                self.assertEqual(len(emitted), 1)
                self.assertEqual(emitted[0][1]["values"].shape, (3, 4))
                self.assertEqual(len(audit["prefix"]), 1)
                self.assertTrue(audit["matrices"][0]["original_call_returned"])
                self.assertTrue(audit["matrices"][0]["completed"])
                self.assertFalse(audit["matrices"][0]["opaque_partial_matrix_work"])
                self.assertEqual(audit["matrices"][0]["emit_acknowledged"], fault != "sink")
                self.assertEqual(work["metric_rank_calls_opaque"], 0)
                self.assertEqual(work["metric_score_entries_completed"], 9)
                if fault == "nonfinite":
                    self.assertTrue(np.isnan(emitted[0][1]["values"][:, :3]).all())
                self.assertIs(ns["collect"], original_collect); self.assertIs(ns["rank"], original_rank)
                self.assertTrue(audit["namespace_restored"])
                self.assertFalse(audit["completed"])
        self.assertEqual(H.state_pins(net), pins)


if __name__ == "__main__":
    torch.set_num_threads(1)
    unittest.main()
