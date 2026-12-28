"""Raw-event projective belief and exact-budget readout inside a Torch module.

This restricted known-law module is an inference implementation. Its artifact is
authored on the CPU. It is not a learned natural-language foundation model.
"""
import json

import numpy as np
import torch

from artifact import (Q, MAX_EVENTS, MAX_BATCH, State, array_identity, frozen,
                      integers, load_artifact, restore_state, start_state, state_snapshot)


class ProjectiveStem(torch.nn.Module):
    def __init__(self, artifact, device):
        super().__init__()
        self.artifact = artifact
        self.device = torch.device(device)
        for name, array in artifact.arrays.items():
            self.register_buffer(name, torch.from_numpy(array.copy()).to(self.device), persistent=True)
        self.eval()

    @property
    def identity(self):
        return self.artifact.identity

    @property
    def manifest(self):
        return json.loads(self.artifact.manifest)

    def start(self, prior_ready_q24, budget_q24, scope):
        return start_state(self.artifact, prior_ready_q24, budget_q24, scope)

    def restore(self, snapshot, scope):
        return restore_state(self.artifact, snapshot, scope)

    def snapshot(self, state):
        # The caller scope identifies a local stream; it is not authentication.
        return state_snapshot(restore_state(self.artifact, state_snapshot(state), state.scope))

    def verify_weight_identity(self):
        for name, expected in self.artifact.arrays.items():
            actual = getattr(self, name).detach().cpu().numpy()
            if array_identity(actual) != array_identity(expected):
                raise ValueError("runtime weight buffer changed: " + name)
        return self.identity

    def _inputs(self, raw_q24, price_profile, state):
        checked = restore_state(self.artifact, state_snapshot(state), state.scope)
        raw = integers(raw_q24, "raw_q24", 0, 8 * Q)
        n = len(checked.posterior)
        if raw.ndim != 3 or raw.shape[0] != n or raw.shape[2] != 6 or not 1 <= raw.shape[1] <= MAX_EVENTS:
            raise ValueError("raw events require shape [batch,time,6]")
        if np.any(checked.event_count + raw.shape[1] > MAX_EVENTS):
            raise ValueError("event count exceeds 64")
        profile = integers(price_profile, "price_profile", 0, 1, raw.shape[:2])
        if np.any((raw[..., :2] != 0) & (raw[..., :2] != Q)):
            raise ValueError("action and observation indices must be exactly zero or one in Q24")
        action = raw[..., 0] // Q
        if not np.array_equal(raw[..., 2:5], self.artifact.arrays["action_profiles_q24"][action]):
            raise ValueError("observed duration/power/resource profile is unsupported")
        if not np.array_equal(raw[..., 5], np.broadcast_to(checked.budget_q24[:, None], raw.shape[:2])):
            raise ValueError("episode budget cannot change within this scoped stream")
        return raw, profile, checked

    @torch.inference_mode()
    def forward(self, raw_q24, price_profile, state, scan="associative"):
        if scan not in ("sequential", "associative"):
            raise ValueError("scan must be sequential or associative")
        raw_np, prices_np, state = self._inputs(raw_q24, price_profile, state)
        raw = torch.from_numpy(raw_np.copy()).to(self.device)
        prices = torch.from_numpy(prices_np.copy()).to(self.device)
        action, observation = raw[..., 0] // Q, raw[..., 1] // Q
        events = self.event_weights[action, observation]
        initial = torch.from_numpy(state.posterior.copy()).to(self.device)
        n, steps = prices.shape
        if scan == "sequential":
            z, probabilities = initial, []
            for t in range(steps):
                joint = torch.bmm(z[:, None], events[:, t]).squeeze(1)
                z = joint / joint.sum(-1, keepdim=True)
                probabilities.append(z)
            posterior = torch.stack(probabilities, dim=1)
        else:
            prefixes = events
            stride = 1
            while stride < steps:
                composed = torch.matmul(prefixes[:, :-stride], prefixes[:, stride:])
                prefixes = torch.cat((prefixes[:, :stride], composed), dim=1)
                stride *= 2
            joint = torch.matmul(initial[:, None, None, :], prefixes).squeeze(-2)
            posterior = joint / joint.sum(-1, keepdim=True)
        if not bool(torch.isfinite(posterior).all().item()):
            raise ValueError("nonfinite projective normalization")
        start_count = torch.from_numpy(state.event_count.copy()).to(self.device)
        counts = start_count[:, None] + torch.arange(1, steps + 1, device=self.device, dtype=torch.int64)
        depth = torch.clamp(MAX_EVENTS - counts, max=3)
        paid = self.action_cost_units[prices, action]
        spent = torch.from_numpy(state.spent_units.copy()).to(self.device)[:, None] + torch.cumsum(paid, dim=1)
        budgets = torch.from_numpy(state.budget_q24.copy()).to(self.device) << 32
        alpha = self.alpha[prices, depth]
        policy_cost = self.policy_cost_units[prices, depth]
        policy_action = self.policy_action[prices, depth]
        # The constructor proves (64+3)*max_cost_units < 2**63. No float budget comparison occurs.
        allowed = (self.policy_valid[prices, depth] == 1) & (spent[..., None] + policy_cost <= budgets[:, None, None])
        values = torch.sum(alpha * posterior[..., None, :], dim=-1)
        roots, root_feasible = [], []
        for index in (2, 0, 1):
            available = allowed & (policy_action == index)
            root_feasible.append(available.any(dim=-1))
            root = torch.where(available, values, -torch.inf).amax(dim=-1)
            roots.append(root)
        root_values = torch.stack(roots, dim=-1)
        feasibility = torch.stack(root_feasible, dim=-1)
        scaled_roots = torch.where(feasibility, root_values / 4, -2.)
        # Forced observed histories may already be overspent. Stop is recovery, not a feasible policy claim.
        scaled_roots[..., 0] = 0.
        value = scaled_roots.amax(-1)
        endpoint = torch.matmul(posterior, self.endpoint_weights.T)
        remaining = (budgets[:, None] - spent).to(torch.float64) / self.manifest["cost_denominator"]
        features = torch.stack((posterior[..., 1], endpoint[..., 0], endpoint[..., 1],
            scaled_roots[..., 1], scaled_roots[..., 2], value, self.action_cost[prices, action] / 4,
            remaining / 256, torch.zeros_like(value)), dim=-1)
        feature_q24 = torch.round(features * Q).to(torch.int64)
        selected = feature_q24[..., [8, 3, 4]].argmax(-1)
        previous_profile = torch.from_numpy(state.price_profile.copy()).to(self.device)
        changes = prices != torch.cat((previous_profile[:, None], prices[:, :-1]), dim=1)
        epochs = torch.from_numpy(state.profile_epoch.copy()).to(self.device)[:, None] + torch.cumsum(changes.to(torch.int64), dim=1)
        def cpu(x):
            return frozen(x.detach().cpu().numpy())
        final = State(self.identity, state.scope, cpu(posterior[:, -1]), cpu(spent[:, -1]),
            state.budget_q24, cpu(counts[:, -1]), cpu(prices[:, -1]), cpu(epochs[:, -1]))
        final = restore_state(self.artifact, state_snapshot(final), state.scope)
        return dict(posterior=posterior, features=features, feature_q24=feature_q24,
                    selected_action=selected, root_values=root_values, root_feasible=feasibility,
                    spent_units=spent, remaining_budget=remaining, event_count=counts,
                    planning_horizon=depth, profile_epoch=epochs,
                    feasible_policy_count=allowed.sum(-1), state=final)


def load_model(directory, device="cpu", expected_identity=None):
    return ProjectiveStem(load_artifact(directory, expected_identity), device)
