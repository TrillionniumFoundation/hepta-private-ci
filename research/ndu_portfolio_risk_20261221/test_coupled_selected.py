"""Selected-only qualification: no complete tree, optimizer update, or new evaluation data."""
import copy
import json
from pathlib import Path
import unittest
from unittest.mock import patch

import numpy as np
import torch

from coupled_uniforms import DRAW_COUNTS, GRID_SIZE, quantile_choose, uniform_table
from model import JointLowCost
from path_math import Work, score
from selected_coupled import coupled_batch, zero_baseline_oce
from selected_paths import draft, rollout
from selected_risk import leaf_indices
from selected_train import load_inputs
from torch_objective import ConditionalCritic


OUTPUT = None
RECORDS = []


def force_history(path):
    n = len(path["token"])
    actions = torch.full((n, 2), -1, dtype=torch.int64)
    text = torch.full((n,), -1, dtype=torch.int64)
    for row in path["decisions"]:
        actions[row["rows"], row["step"]] = row["action"]
    for row in path["draws"]:
        if row["kind"] == "T":
            text[row["rows"]] = row["index"]
    return dict(initial=path["draws"][0]["index"].clone(), actions=actions, text=text)


def manual_losses(reward, logp, critic):
    exponent = -5*(reward.detach()-critic.detach()[:, None])
    model_loss = -(exponent.exp()*reward-exponent.expm1()*logp/5).mean()
    critic_loss = -(critic[:, None]-(-5*(reward.detach()-critic[:, None])).expm1()/5).mean()
    return model_loss, critic_loss


class CoupledQualification(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        torch.set_num_threads(1)
        torch.use_deterministic_algorithms(True)
        data, cls.generator_arrays, cls.actor_arrays = load_inputs(Path(__file__).parent)
        cls.data = {key: value[:8] for key, value in data.items()}

    def model(self, balanced=False):
        model = JointLowCost(self.generator_arrays, self.actor_arrays)
        model.set_arm("joint")
        if balanced:
            with torch.no_grad():
                model.alpha.zero_()
                model.beta.zero_()
        def forbidden(*args, **kwargs):
            raise AssertionError("New coupled qualification entered the full tree")
        model.tree = model.action_probabilities = forbidden
        return model

    def close(self, first, second):
        self.assertEqual(first.shape, second.shape)
        self.assertTrue(bool(torch.allclose(first, second, rtol=2e-11, atol=2e-11)),
                        float((first-second).detach().abs().max()))

    def gradients(self, name, first, second, models, critics):
        arrays, comparisons, unused = {}, [], {}
        for side, loss, model, critic in zip(("sampled", "forced"), (first, second), models, critics):
            named = [("model."+key, value) for key, value in model.named_parameters()]
            named += [("critic."+key, value) for key, value in critic.named_parameters()]
            self.assertEqual(len(named), 22)
            derivatives = torch.autograd.grad(sum(loss), [p for _, p in named], allow_unused=True)
            for (key, parameter), derivative in zip(named, derivatives):
                value = torch.zeros_like(parameter) if derivative is None else derivative
                arrays[side+"."+key] = value.detach().numpy().copy()
                unused[side+"."+key] = derivative is None
        if OUTPUT is not None:
            np.savez(OUTPUT / (name+".gradients.npz"), **arrays)
        RECORDS.append(dict(name=name, gradient_comparisons=comparisons))
        for key, _ in named:
            observed, reference = (torch.from_numpy(arrays[side+"."+key]) for side in ("sampled", "forced"))
            comparisons.append(dict(parameter=key, max_absolute=float((observed-reference).abs().max()),
                                    sampled_unused=unused["sampled."+key], forced_unused=unused["forced."+key]))
            self.close(observed, reference)

    def test_midpoint_tables_and_random_state_restoration(self):
        for scheme in ("iid_grid", "lhs_grid"):
            for count in DRAW_COUNTS:
                stream = torch.Generator().manual_seed(27191)
                state = stream.get_state().clone()
                first = uniform_table(3, count, stream, scheme)
                after = stream.get_state().clone()
                stream.set_state(state)
                second = uniform_table(3, count, stream, scheme)
                self.assertTrue(torch.equal(first["cells"], second["cells"]))
                self.assertTrue(torch.equal(after, stream.get_state()))
                self.assertTrue(torch.equal((first["uniforms"]*GRID_SIZE-.5).to(torch.int64), first["cells"]))
                if scheme == "lhs_grid":
                    strata = (first["cells"]//(GRID_SIZE//count)).sort(dim=1).values
                    self.assertTrue(torch.equal(strata, torch.arange(count)[None, :, None].expand(3, count, 4)))
        RECORDS.append(dict(name="midpoint_tables", configurations=14, table_calls=28))

    def test_quantile_boundaries_and_finite_grid_support_defect(self):
        p = torch.tensor([[0., .25, 0., .75]], dtype=torch.float64).expand(4, -1)
        edge = torch.tensor(.25, dtype=torch.float64)
        u = torch.stack((edge*0, torch.nextafter(edge, edge*0), edge, torch.nextafter(edge*0+1, edge*0)))
        index, logp = quantile_choose(p.log(), p, u)
        self.assertEqual(index.tolist(), [1, 1, 3, 3])
        self.assertTrue(torch.equal(logp, p.log().gather(1, index[:, None])[:, 0]))
        tiny = torch.tensor([[2.**-54, 1.]], dtype=torch.float64)
        actual, _ = quantile_choose(tiny.log(), tiny, torch.tensor([2.**-53], dtype=torch.float64))
        self.assertEqual(actual.item(), 1)
        RECORDS.append(dict(name="finite_grid_missing_support", positive_probability_hex=(2.**-54).hex(),
                            smallest_midpoint_hex=(2.**-53).hex(), chosen=1, is_expected_negative=True))

    def test_quantile_rejections(self):
        p = torch.tensor([[.5, .5]], dtype=torch.float64)
        for u in (-1., 1., float("nan"), float("inf")):
            with self.assertRaises((ValueError, FloatingPointError, AssertionError)):
                quantile_choose(p.log(), p, torch.tensor([u], dtype=torch.float64))
        bad = (torch.tensor([[.5, 2.**-55, .5]], dtype=torch.float64),
               torch.tensor([[.2, .2]], dtype=torch.float64),
               torch.tensor([[float("nan"), .5]], dtype=torch.float64))
        for probability in bad:
            with self.assertRaises((ValueError, FloatingPointError, AssertionError)):
                quantile_choose(probability.log(), probability, torch.tensor([.2], dtype=torch.float64))
        for count in (0, 3, 65, True):
            with self.assertRaises((ValueError, FloatingPointError, AssertionError)):
                uniform_table(1, count, torch.Generator(), "lhs_grid")

    def test_uniform_mode_rejects_other_control_sources(self):
        model = self.model()
        work = Work(model)
        shared = draft(model, self.data["x"][:2], work)
        uniforms = torch.full((2, 4), .25, dtype=torch.float64)
        forced = dict(initial=torch.zeros(2, dtype=torch.int64), actions=torch.tensor([[0, -1]]*2),
                      text=torch.full((2,), -1, dtype=torch.int64))
        for kwargs in (dict(generator=torch.Generator()), dict(mode="greedy"), dict(mode="forced", forced=forced)):
            with self.assertRaises((ValueError, FloatingPointError, AssertionError)):
                rollout(model, shared, work, uniforms=uniforms, **kwargs)
        for invalid in (uniforms[:, :3], uniforms.float(), uniforms.clone().requires_grad_(True)):
            with self.assertRaises((ValueError, FloatingPointError, AssertionError)):
                rollout(model, shared, work, uniforms=invalid)

    def test_all_five_routes_use_fixed_semantic_coordinates(self):
        models = [self.model(True), self.model(True)]
        x, target, label = (self.data[key][:5] for key in ("x", "target", "label"))
        forced = dict(initial=torch.arange(5), actions=torch.tensor([[0, -1], [1, 0], [1, 2], [2, 0], [2, 1]]),
                      text=torch.tensor([-1, 2, 3, -1, 5]))
        work = Work(models[1])
        reference = rollout(models[1], draft(models[1], x, work), work, mode="forced", forced=forced)
        uniforms = torch.full((5, 4), .125, dtype=torch.float64)
        def assign(rows, p, index, coordinate):
            cdf = p.detach().cumsum(-1)
            cdf = cdf/cdf[:, -1:]
            low = torch.cat((torch.zeros_like(cdf[:, :1]), cdf[:, :-1]), -1)
            lo, hi = (v.gather(1, index[:, None])[:, 0] for v in (low, cdf))
            midpoint = (lo+hi)/2
            self.assertTrue(bool(((midpoint >= lo) & (midpoint < hi)).all()))
            uniforms[rows, coordinate] = midpoint
        for draw in reference["draws"]:
            if draw["kind"] != "actor":
                assign(draw["rows"], draw["probabilities"], draw["index"], 0 if draw["kind"] == "draft" else 2)
        for decision in reference["decisions"]:
            assign(decision["rows"], decision["probabilities"], decision["action"], 1 if decision["step"] == 0 else 3)
        work = Work(models[0])
        actual = rollout(models[0], draft(models[0], x, work), work, uniforms=uniforms)
        self.assertEqual(actual["route"].tolist(), [0, 1, 2, 3, 4])
        for key in ("token", "route", "inference_macs", "image", "pi_logp"):
            self.close(actual[key], reference[key])
        torch.manual_seed(2781)
        critics = [ConditionalCritic().double()]
        critics.append(copy.deepcopy(critics[0]))
        values = [score(p, target, label)["value"][:, None] for p in (actual, reference)]
        first = zero_baseline_oce(values[0], actual["pi_logp"][:, None], critics[0](x))
        second = manual_losses(values[1], reference["pi_logp"][:, None], critics[1](x))
        self.gradients("semantic_five_routes", first, second, models, critics)

    def test_actual_sample_target_blindness_and_full_partial_gradients(self):
        x, target, label = (self.data[key] for key in ("x", "target", "label"))
        for scheme in ("iid_grid", "lhs_grid"):
            models = [self.model(), self.model()]
            stream = torch.Generator().manual_seed(7193)
            state = stream.get_state().clone()
            captured = []
            def observe(*args, **kwargs):
                path = rollout(*args, **kwargs)
                captured.append(path)
                return path
            with patch("selected_coupled.rollout", side_effect=observe):
                sampled = coupled_batch(models[0], x, target, label, 4, stream, scheme)
            self.assertEqual(len(captured), 4)
            end = stream.get_state().clone()
            stream.set_state(state)
            with torch.no_grad():
                blind = coupled_batch(models[1], x, 1-target, (label+1)%10, 4, stream, scheme)
            self.assertTrue(torch.equal(end, stream.get_state()))
            for key in ("leaf", "route", "inference_macs", "sampling_cells", "log_probability"):
                self.assertTrue(torch.equal(sampled[key], blind[key]))
            work = Work(models[1])
            shared = draft(models[1], x, work)
            paths = [rollout(models[1], shared, work, mode="forced", forced=force_history(p)) for p in captured]
            reward = torch.stack([score(p, target, label)["value"] for p in paths], -1)
            logp = torch.stack([p["pi_logp"] for p in paths], -1)
            self.close(sampled["reward"], reward)
            self.close(sampled["log_probability"], logp)
            self.assertEqual(sampled["forward_macs"], work.macs)
            self.assertTrue(torch.equal(sampled["leaf"], torch.stack([leaf_indices(p) for p in paths], -1)))
            torch.manual_seed(3729)
            critics = [ConditionalCritic().double()]
            critics.append(copy.deepcopy(critics[0]))
            self.gradients(scheme, zero_baseline_oce(sampled["reward"], sampled["log_probability"], critics[0](x)),
                           manual_losses(reward, logp, critics[1](x)), models, critics)
            if OUTPUT is not None:
                np.savez(OUTPUT / (scheme+".sampled.npz"), cells=sampled["sampling_cells"].numpy(),
                         reward=sampled["reward"].detach().numpy(), logp=sampled["log_probability"].detach().numpy(),
                         leaf=sampled["leaf"].numpy(), costs=sampled["inference_macs"].numpy(),
                         rng_before=state.numpy(), rng_after=end.numpy())
            RECORDS.append(dict(name=scheme+".actual_paths", lanes=4, inputs=8, paths=32,
                                forward_macs=work.macs, full_tree_calls=0))

    def test_zero_baseline_interface_errors(self):
        reward = torch.ones((2, 4), dtype=torch.float64)
        for logp, critic in ((reward[:, :1], torch.ones(2, dtype=torch.float64)),
                            (reward, torch.ones((2, 1), dtype=torch.float64))):
            with self.assertRaises(ValueError):
                zero_baseline_oce(reward, logp, critic)


if __name__ == "__main__":
    unittest.main()
