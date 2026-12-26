import json
from fractions import Fraction as F
import itertools
import math
from pathlib import Path
import unittest

import numpy as np
import torch

from frontier import (ETA, LABEL_FEE, LOG_FEE, PRICE, label_terms, quantized_loss)
from ledger import reprice
from information import price
from consistency import neighbors, repair


def read(name):
    return json.loads(Path(__file__).with_name(name + ".json").read_text())


class LawTests(unittest.TestCase):
    def test_all_1071_label_masses_and_gradients(self):
        raw = {"text":[torch.linspace(-1,2,n,dtype=torch.double)[None].requires_grad_()
                       for n in (63,17)]}
        target = {"text":torch.tensor([1,0])}
        factor,_,_,_ = label_terms(raw,target,155)
        a,b = [v[0].softmax(-1) for v in raw["text"]]
        weighted = a[:,None]*b[None,:]
        mistakes = (torch.arange(63)[:,None]!=1).long() + (torch.arange(17)[None]!=0).long()
        nll = -(a[1]*b[0]).log()
        direct = (weighted * (ETA*(155*PRICE + LOG_FEE*nll +
                                 LABEL_FEE*mistakes.double())).exp()).sum()
        self.assertAlmostEqual(float((factor-direct).detach()),0.,places=12)
        g1 = torch.autograd.grad(factor,raw["text"])
        g2 = torch.autograd.grad(direct,raw["text"])
        for left,right in zip(g1,g2,strict=True):
            torch.testing.assert_close(left,right,rtol=1e-12,atol=1e-12)

    def test_quantized_derivative_against_exact_gaussian_cdf(self):
        # Deterministic Gauss-Legendre quadrature split at the discontinuity.
        for mu in (-.7,.2,.9):
            sigma,beta = .45,.13
            x,w = np.polynomial.legendre.leggauss(64)
            theta = torch.tensor(mu,dtype=torch.double,requires_grad=True)
            total = 0.
            for lo,hi in ((-12.,-mu/sigma),(-mu/sigma,12.)):
                eps = torch.from_numpy(lo+(x+1)*.5*(hi-lo))
                prob = torch.from_numpy(w*(hi-lo)*.5)*torch.exp(-.5*eps.square())/math.sqrt(2*math.pi)
                latent = theta+sigma*eps
                q = 1. + (latent>0).double()
                score = -.5*((latent.detach()-theta)/sigma).square()
                objective = quantized_loss((beta*theta).exp(),q,1+latent.square(),score)
                total = total+(prob*objective).sum()
            expected_q = 1.5+.5*math.erf(mu/(sigma*math.sqrt(2)))
            density = math.exp(-.5*(mu/sigma)**2)/(sigma*math.sqrt(2*math.pi))
            self.assertAlmostEqual(float(total.detach()),math.exp(beta*mu)*expected_q,places=12)
            grad = torch.autograd.grad(total,theta)[0]
            self.assertAlmostEqual(float(grad),math.exp(beta*mu)*(beta*expected_q+density),places=11)

    def test_ledger_rejects_changed_bet_after_crossing(self):
        plan = dict(risk_cap="1/2",uniform_QQ_upper="0",bet_fractions=["1"],
                    mixture_weights=["1"],capital_bits=64)
        log = {"arithmetic":{"candidate_proper_risk":{"upper":"0"}},
               "risk_capital":{"blocks":1,"lambdas":["2"],"component_lower":["2"],
                               "mixture_lower":"2"},"risk_crossed":True}
        self.assertEqual(reprice([log,log],plan,"risk",F(1,2))["first_crossing"],1)
        bad = dict(log,risk_capital={**log["risk_capital"],"blocks":2})
        with self.assertRaises(ValueError):
            reprice([log,bad],plan,"risk",F(1,2))

    def test_blind_counterfactual_matched_cost(self):
        # Two equally likely prefixes. Refinement helps in just the second.
        values = np.array([[[[1.,4.]],[[4.,1.]]]])
        initial = np.zeros((1,2),dtype=bool)
        event = np.array([[False,True]])
        correct = price(values,initial,event)
        wrong = price(values,initial,~event)
        self.assertAlmostEqual(correct["matched_moment_reduction"],1.5)
        self.assertAlmostEqual(wrong["matched_moment_reduction"],-1.5)
        self.assertAlmostEqual(correct["observed_and_blind_mean_credits"],130.)
        self.assertEqual(correct["blind_matched_ce"],wrong["blind_matched_ce"])
        self.assertGreater(correct["observed_ce"],wrong["observed_ce"])

    def test_empirical_partition_optimizer(self):
        # Exhaustive comparison with arbitrary non-empty finite bins.
        rng = np.random.default_rng(781)
        for _ in range(8):
            m = rng.lognormal(0,.4,(16,5))
            tags = rng.permutation(np.arange(16)%4)
            local = [m[tags==j].mean(axis=0).argmin() for j in range(4)]
            def value(rule):
                return m[np.arange(16),np.take(rule,tags)].mean()
            brute = min(map(value,itertools.product(range(5),repeat=4)))
            self.assertAlmostEqual(brute,value(local),places=14)


    def test_projection_aligns_visibility_and_ignores_unknown_targets(self):
        rng = torch.Generator().manual_seed(77)
        for sign,prompt in ((1,b"right"),(-1,b"left")):
            image = torch.rand(3,16,16,generator=rng,dtype=torch.double)
            shifted = torch.stack([torch.roll(image,sign*i,-1) for i in range(4)])
            p = {"tokens":torch.tensor([list(prompt)]),
                 "image":torch.zeros_like(image)[None],"image_mask":torch.zeros_like(image)[None],
                 "video":torch.zeros_like(shifted)[None],"video_mask":torch.zeros_like(shifted)[None],
                 "audio":torch.zeros(1,1024),"audio_mask":torch.zeros(1,1024)}
            p["video"][0,3]=shifted[3]
            p["video_mask"][0,3]=1
            q = {"image":np.zeros(image.shape),"video":np.zeros(shifted.shape),
                 "text":np.array([0,1]),"audio":np.zeros(1024)}
            projected,coverage=repair(p,q,"projection",None)
            self.assertEqual(coverage,1.)
            np.testing.assert_array_equal(projected["video"],shifted.numpy())
            np.testing.assert_array_equal(projected["image"],image.numpy())

    def test_audio_neighbors_exclude_predicted_coordinate(self):
        impulse = np.zeros(1024)
        impulse[503] = 1.
        design = neighbors(impulse)
        self.assertEqual(design.shape,(1024,16))
        self.assertEqual(design[503].sum(),0.)
        self.assertEqual(design.sum(),16.)


class ReceiptTests(unittest.TestCase):
    def test_historical_replay_and_diagnostic_masks(self):
        p = read("probe")
        self.assertTrue(p["altered_delivery_rejected"])
        self.assertTrue(p["label_invariance_and_grad_mode_parity"])
        self.assertTrue(all(p["historical"]["file_hashes_match"].values()))
        self.assertEqual(p["historical"]["checked_scalars"],589968)
        self.assertEqual(p["historical"]["original_gate"],55)
        for trace in p["ablations"].values():
            terms = trace["terms_removed"]
            self.assertEqual(terms["none"]["reachable"],67)
            for k in ("actor","critic","delivery_critic"):
                self.assertEqual(terms[k]["reachable"],63)
                self.assertGreater(terms[k]["delta_l2"],0)
            self.assertEqual(terms["actor,critic,delivery_critic"]["reachable"],55)
            self.assertGreater(terms["kernel"]["delta_l2"],0)

    def test_matched_adam_updates(self):
        a,b = read("main"),read("freeze")
        for k in ("initial_sha256","source_sha256","split_sha256",
                  "train_test_tensor_sha256","train_seed","test_seed"):
            self.assertEqual(a[k],b[k])
        self.assertNotEqual(a["final_sha256"],b["final_sha256"])
        for row,changed in ((a,67),(b,55)):
            self.assertEqual(row["optimizer_updates"],96)
            self.assertEqual(row["all_blocks_gated_each_update"],67)
            self.assertEqual(row["parameter_blocks_changed"],changed)
            self.assertEqual(row["parameters_with_adam_state"],changed)
            self.assertEqual(len(row["nonzero_update_counts"]),67)
            self.assertGreater(min(row["nonzero_update_counts"].values()),0)
            self.assertEqual(row["train"]["actions"]["stop"],96)
        self.assertEqual(set(b["unchanged"]),set(read("probe")["historical"]["none"]))

    def test_independent_action_enumeration_and_codec(self):
        tree,d = read("tree"),read("main")
        self.assertEqual(tree["checkpoint_sha256"],d["final_sha256"])
        # A fresh verify cannot follow another one. Every prefix may stop.
        paths = []
        costs = {"shared":40,"image":25,"audio":25,"video":25,"text":25,"verify":30}
        for h in range(4):
            for suffix in itertools.product(costs,repeat=h):
                if (105+sum(costs[k] for k in suffix)<=190 and
                    "verify verify" not in " ".join(suffix)):
                    paths.append(suffix)
        self.assertEqual(len(paths),tree["paths"])
        self.assertLess(tree["max_mass_error"],1e-12)
        for baseline,key in (("test","draw_moments"),("stop_after_shared","stop_moments"),
                             ("historical_two_shared","two_shared_moments")):
            np.testing.assert_allclose(d[baseline]["marginal_moments"],tree["at_tariff"][key],
                                       rtol=0,atol=1e-12)
        for key in ("at_tariff","zero_price"):
            v = tree[key]
            self.assertGreaterEqual(v["clairvoyant_ce"],v["best_fixed_ce"]-1e-12)
            self.assertGreaterEqual(v["clairvoyant_ce"],v["policy_action_marginal_ce"]-1e-12)

    def test_received_ledger(self):
        gate = read("ledger")
        self.assertEqual(gate["rows"],541)
        self.assertEqual(gate["distinct_public_hashes"],252)
        for key,t in (("ndu",541),("risk",307)):
            self.assertEqual(gate[key]["first_crossing"],t)
            self.assertGreaterEqual(F(gate[key]["lower_capital"]),80)

    def test_train_only_routes_and_hindsight(self):
        results = read("route")
        self.assertEqual(results["model_sha256"],read("main")["final_sha256"])
        for split,count in (("held_speakers",20),("fresh_recordings",40)):
            panel = results[split]
            self.assertEqual(panel["samples"],count)
            for name in ("initial","after_shared","immediate","fixed"):
                row = panel[name]
                self.assertLess(row["max_batch_codec_error"],1e-10)
                self.assertEqual(sum(row["paths"].values()),count)
                self.assertGreaterEqual(panel["clairvoyant_ce"]+1e-12,row["marginal_ce"])
                if name in ("initial","after_shared"):
                    self.assertLessEqual(set(row["paths"]),set(results["route_table"][name]))
        self.assertAlmostEqual(results["held_speakers"]["actor_ce"],
                               read("tree")["at_tariff"]["policy_action_marginal_ce"],places=12)


    def test_prefix_information_upper_bounds(self):
        d = read("information")
        self.assertEqual(d["model_sha256"],read("main")["final_sha256"])
        for split in ("train","fresh_recordings","held_speakers"):
            panel = d[split]
            self.assertGreaterEqual(panel["full_oracle_bound_ce"]+1e-12,
                                    panel["prefix_oracle_bound_ce"])
            self.assertGreaterEqual(panel["prefix_oracle_bound_ce"]+1e-12,
                                    panel["public_oracle_ce"])
            self.assertGreaterEqual(panel["prefix_oracle_bound_ce"]+1e-12,
                                    panel["observed_ce"])
            self.assertGreaterEqual(panel["public_oracle_ce"]+1e-12,
                                    panel["initial_ce"])
            self.assertAlmostEqual(panel["matched_moment_reduction"],
                                   -panel["within_input_covariance"],places=12)

    def test_consistency_receipts_and_raw_comparators(self):
        d=read("consistency")
        routes=read("route")
        self.assertEqual(d["checkpoint"],routes["model_sha256"])
        for k in ("fresh_recordings","held_speakers"):
            trial=d[k]
            self.assertEqual(trial["original"]["receipts_sha256"],
                             routes[k]["after_shared"]["episode_sha256"])
            self.assertLess(trial["projection"]["audio"],trial["original"]["audio"])
            self.assertEqual(trial["ridge"]["sync"],0.)
            self.assertLess(trial["ridge"]["audio"],trial["silence_mse"])
            self.assertLess(trial["ridge"]["audio"],trial["linear"]["audio"])
            self.assertLess(trial["ridge"]["image"],trial["zero_visual_ridge"]["image"])
            self.assertEqual(trial["ridge"]["sample_hashes"]["text"],
                             trial["original"]["sample_hashes"]["text"])


if __name__ == "__main__":
    unittest.main()
