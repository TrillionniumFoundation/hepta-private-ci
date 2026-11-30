"""Manufactured caches/functions and an already-public original class."""
import math
import os
from pathlib import Path
import types
import unittest
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F
import head_evaluation as H

CLASS_PIN = dict(bytes=5293, sha256="ea507144a8a10db71fe2692d9845c966a297f8ff6cff0801dc450a226f0faec6")
# These functions deliberately do not implement the private retrieval metric.
# Distinct sentinel fields prove that the helper delegates to supplied functions.
MANUFACTURED = """
def collect(model, views, use_head):
    assert use_head is True
    output = []
    for view, ids in enumerate(views):
        output.append(torch.cat([model(view, ids[i:i+32]) for i in range(0, len(ids), 32)], dim=0))
    return output

def rank(query, gallery, role, n):
    rank_trace.append((role, len(query), len(gallery)))
    if role == fail_role:
        raise RuntimeError("manufactured interrupted direction")
    if mutate_protected:
        with torch.no_grad():
            mutable_net.maps[0].bias.add_(0.25)
    scores = query @ gallery.T
    row = [float(scores.mean()), float(scores.min()), float(scores.max()), 17.75]
    return np.repeat(np.array([row], dtype=np.float64), n, axis=0)

def six(values):
    output = {key: rank(values[i], values[j], key, len(values[0]))
              for key, i, j in roles}
    return {"mean_r10": 17.75, "directions": {key: value.mean(0).tolist()
            for key, value in output.items()}}, output
"""


def fixture():
    raw = Path(os.environ["WSP_PUBLIC_CLASS_EXCERPT"]).read_bytes()
    if H.pin(raw) != CLASS_PIN:
        raise ValueError("public original class identity")
    ns = dict(np=np, torch=torch, nn=nn, F=F, math=math, width=346,
              dev=torch.device("cpu"), fused=False, roles=H.ROLES,
              bank=((np.arange(12)+0.5)*0.1, 0.3+np.arange(12)*0.1,
                    1.5-np.arange(12)*0.05, {"B": 0.6}),
              rank_trace=[], fail_role=None, mutate_protected=False)
    exec(compile(raw, "public-original-class.py", "exec"), ns)
    exec(compile(MANUFACTURED, "manufactured-metric.py", "exec"), ns)
    with torch.random.fork_rng():
        torch.manual_seed(1729)
        net = ns["ScaleNet"]("full").eval()
    ns["mutable_net"] = net
    generator = torch.Generator().manual_seed(8917)
    counts = (33, 66, 66)
    sets = [torch.arange(n, dtype=torch.int64) for n in counts]
    caches = [dict(indices=ids.clone(), features=torch.randn(len(ids), 64, generator=generator))
              for ids in sets]
    return ns, net, caches, sets, H.state_pins(net)


def proposal_for(net):
    chunks = []
    for name in H.EDIT_NAMES:
        value = net.state_dict()[name].detach().clone()
        value.add_(0.125)
        chunks.append(H.words(value))
    return b"".join(chunks)


class Controls(unittest.TestCase):
    def test_keep_original_forward_unequal_views_and_restoration(self):
        ns, net, caches, sets, pins = fixture()
        sets = [value.numpy().copy() for value in sets]
        caches[1]["indices"] = caches[1]["indices"].numpy().copy()
        original_feat = types.MethodType(lambda self, j, ids: caches[j]["features"][ids], net)
        net.feat = original_feat
        with torch.no_grad():
            expected = ns["collect"](net, sets, True)
        original_rank = ns["rank"]
        result = H.evaluate(net, ns, caches, sets, pins, None, {})
        self.assertEqual(result["receipt"]["status"], "COMPLETED")
        self.assertEqual(result["receipt"]["before_state"], result["receipt"]["restored_state"])
        self.assertEqual(result["receipt"]["evaluated_state"], pins)
        self.assertIs(net.__dict__["feat"], original_feat)
        self.assertIs(ns["rank"], original_rank)
        for observed, wanted in zip(result["result"]["embeddings"], expected):
            self.assertTrue(torch.equal(observed, wanted))
        self.assertEqual(result["result"]["metrics"]["mean_r10"], 17.75)
        work = result["receipt"]["work"]
        self.assertEqual((work["cached_head_calls_completed"], work["cached_head_rows_completed"],
                          work["original_rank_calls_completed"], work["score_entries_completed"]),
                         (8, 165, 6, 17424))
        self.assertEqual(H.state_pins(net), pins)

    def test_four_tensor_proposal_changes_only_readout_and_restores_class_feat(self):
        ns, net, caches, sets, pins = fixture()
        proposal = proposal_for(net)
        before_feat = type(net).feat
        result = H.evaluate(net, ns, caches, sets, pins, proposal, {})
        receipt = result["receipt"]
        self.assertEqual(receipt["status"], "COMPLETED")
        changed = {n for n in pins if receipt["evaluated_state"][n] != pins[n]}
        self.assertEqual(changed, set(H.EDIT_NAMES))
        self.assertEqual(receipt["work"]["proposal_words_written"], 3264)
        self.assertNotIn("feat", net.__dict__)
        self.assertIs(type(net).feat, before_feat)
        self.assertEqual(H.state_pins(net), pins)
        self.assertEqual(len(net._forward_hooks)+len(net._forward_pre_hooks), 0)

    def test_direction_failure_preserves_completed_prefix_and_restores_every_word(self):
        ns, net, caches, sets, pins = fixture()
        ns["fail_role"] = "ti"
        rank = ns["rank"]
        result = H.evaluate(net, ns, caches, sets, pins, proposal_for(net), {})
        receipt = result["receipt"]
        self.assertEqual(receipt["status"], "FAILED")
        self.assertIsNone(result["result"])
        self.assertEqual(receipt["work"]["original_rank_calls_attempted"], 2)
        self.assertEqual(receipt["work"]["original_rank_calls_completed"], 1)
        self.assertEqual(receipt["work"]["score_entries_completed"], 2178)
        self.assertEqual([x["completed"] for x in receipt["score_matrices"]], [True, False])
        self.assertTrue(receipt["score_matrices"][1]["incomplete_matrix_work_unknown"])
        self.assertIs(ns["rank"], rank)
        self.assertEqual(H.state_pins(net), pins)
        self.assertTrue(receipt["all_state_restored"])

    def test_wrong_order_nonfinite_proposal_and_budget_failure_do_not_leave_edits(self):
        ns, net, caches, sets, pins = fixture()
        caches[1]["indices"] = caches[1]["indices"].flip(0)
        result = H.evaluate(net, ns, caches, sets, pins, None, {})
        self.assertEqual(result["receipt"]["status"], "FAILED")
        self.assertNotIn("cached_head_calls_attempted", result["receipt"]["work"])
        caches[1]["indices"] = sets[1].clone()
        bad = np.zeros(3264, dtype="<f4")
        bad[12] = np.nan
        result = H.evaluate(net, ns, caches, sets, pins, bad.tobytes(), {})
        self.assertEqual(result["receipt"]["status"], "FAILED")
        self.assertNotIn("proposal_tensor_writes_completed", result["receipt"]["work"])
        work = {}
        def budget():
            if work.get("cached_head_calls_completed", 0):
                raise TimeoutError("manufactured boundary after first complete head")
        result = H.evaluate(net, ns, caches, sets, pins, proposal_for(net), work, budget)
        self.assertEqual(result["receipt"]["status"], "FAILED")
        self.assertEqual(result["receipt"]["work"]["cached_head_calls_completed"], 1)
        self.assertEqual(H.state_pins(net), pins)
        self.assertNotIn("feat", net.__dict__)
        self.assertEqual(len(net._forward_hooks)+len(net._forward_pre_hooks), 0)

    def test_unexpected_proposal_or_protected_tensor_mutation_is_detected_and_restored(self):
        ns, net, caches, sets, pins = fixture()
        work, injected = {}, []
        def fault():
            if work.get("proposal_words_written") == 3264 and not injected:
                with torch.no_grad():
                    net.center[0, 0].add_(0.25)
                injected.append(True)
        rejected = H.evaluate(net, ns, caches, sets, pins, proposal_for(net), work, fault)
        self.assertEqual(rejected["receipt"]["status"], "FAILED")
        self.assertTrue(rejected["receipt"]["all_state_restored"])
        self.assertEqual(len(injected), 1)
        self.assertNotIn("cached_head_calls_attempted", rejected["receipt"]["work"])
        self.assertIn("proposal tensor words", rejected["receipt"]["errors"][0]["message"])
        self.assertEqual(H.state_pins(net), pins)
        ns["mutate_protected"] = True
        result = H.evaluate(net, ns, caches, sets, pins, None, {})
        self.assertEqual(result["receipt"]["status"], "FAILED")
        self.assertTrue(result["receipt"]["all_state_restored"])
        self.assertEqual(H.state_pins(net), pins)


if __name__ == "__main__":
    torch.set_num_threads(1)
    unittest.main()
