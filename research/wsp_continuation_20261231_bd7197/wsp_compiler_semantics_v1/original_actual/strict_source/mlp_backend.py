"""
Feedforward MLP Controller Compiler + Surgical Weight-Space Patching.

Covers the non-looped side of Weight-Space Programming (Takehi et al., 2026):
  1. `FeedforwardPolicy`: compiles declarative continuous-input control rules
     (e.g., Pong paddle controller, lane-keeping car controller, decision rules)
     into an exact standard PyTorch 2-layer ReLU MLP `nn.Sequential(Linear, ReLU, Linear)`.
  2. Surgical weight-space patching utilities:
     - `patch_mlp_add_rule(...)`: surgically inject a new corrective rule into an
       existing MLP's weights without retraining or disturbing other regions.
     - `patch_linear_suppress_direction(...)`: rank-1 nullspace projection to erase
       an undesired output direction (e.g., repetition loop direction in an LLM MLP).
"""

from __future__ import annotations
from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence, Tuple, Union
import numpy as np
import torch
import torch.nn as nn
from ._validation import validate_positive_int


# ---------------------------------------------------------------------------
# Continuous Linear Expression & Half-Space Condition AST
# ---------------------------------------------------------------------------

class LinearExpr:
    """Affine function of named continuous inputs: sum_i (w_i * x_i) + bias."""

    def __init__(self, weights: Dict[str, float], bias: float = 0.0):
        self.weights = {k: float(v) for k, v in weights.items() if abs(v) > 1e-12}
        self.bias = float(bias)

    def __add__(self, other: Union["LinearExpr", float, int]) -> "LinearExpr":
        if isinstance(other, (int, float)):
            return LinearExpr(self.weights, self.bias + float(other))
        w = dict(self.weights)
        for k, v in other.weights.items():
            w[k] = w.get(k, 0.0) + v
        return LinearExpr(w, self.bias + other.bias)

    def __radd__(self, other: Union[float, int]) -> "LinearExpr":
        return self.__add__(other)

    def __sub__(self, other: Union["LinearExpr", float, int]) -> "LinearExpr":
        if isinstance(other, (int, float)):
            return LinearExpr(self.weights, self.bias - float(other))
        return self + (-other)

    def __rsub__(self, other: Union[float, int]) -> "LinearExpr":
        return (-self) + other

    def __neg__(self) -> "LinearExpr":
        return LinearExpr({k: -v for k, v in self.weights.items()}, -self.bias)

    def __mul__(self, scalar: Union[float, int]) -> "LinearExpr":
        s = float(scalar)
        return LinearExpr({k: v * s for k, v in self.weights.items()}, self.bias * s)

    def __rmul__(self, scalar: Union[float, int]) -> "LinearExpr":
        return self.__mul__(scalar)

    def __ge__(self, rhs: Union["LinearExpr", float, int]) -> "HalfSpace":
        diff = self - rhs
        return HalfSpace(diff.weights, diff.bias)

    def __le__(self, rhs: Union["LinearExpr", float, int]) -> "HalfSpace":
        diff = rhs - self
        return HalfSpace(diff.weights, diff.bias)


@dataclass(frozen=True)
class HalfSpace:
    """Continuous linear inequality: sum_i (w_i * x_i) + bias >= 0."""
    weights: Dict[str, float]
    bias: float


class FeedforwardPolicy:
    """
    Declarative continuous-input policy compiler -> standard 2-layer PyTorch ReLU MLP.

    Each rule adds `score` to `action` whenever its HalfSpace condition holds,
    using sharp 2-ReLU snapping tau(s * (w^T x + b)) = ReLU(z) - ReLU(z - 1).
    """

    def __init__(self, name: str, actions: Sequence[str], sharpness: float = 200.0):
        self.name = name
        self.actions = list(actions)
        self.action_to_id = {a: i for i, a in enumerate(actions)}
        self.sharpness = float(sharpness)
        self.inputs: List[str] = []
        self.default_bias: Dict[int, float] = {i: 0.0 for i in range(len(actions))}
        self.rules: List[Tuple[HalfSpace, int, float]] = []  # (cond, action_id, delta_logit)

    def input(self, name: str) -> LinearExpr:
        if name not in self.inputs:
            self.inputs.append(name)
        return LinearExpr({name: 1.0}, 0.0)

    def default_action(self, action: str, bias: float = 1.0) -> None:
        self.default_bias[self.action_to_id[action]] = float(bias)

    def add_rule(self, cond: HalfSpace, action: str, score: float = 5.0) -> None:
        """If `cond` holds, add `score` to `action`'s output logit."""
        self.rules.append((cond, self.action_to_id[action], float(score)))

    def compile(self, dtype: torch.dtype = torch.float32) -> nn.Sequential:
        """Compile into a standard PyTorch nn.Sequential(Linear, ReLU, Linear)."""
        d_in = len(self.inputs)
        d_out = len(self.actions)
        d_hid = max(2 * len(self.rules), 1)
        in_idx = {name: i for i, name in enumerate(self.inputs)}

        W1 = np.zeros((d_hid, d_in), dtype=np.float64)
        b1 = np.zeros((d_hid,), dtype=np.float64)
        W2 = np.zeros((d_out, d_hid), dtype=np.float64)
        b2 = np.array([self.default_bias[i] for i in range(d_out)], dtype=np.float64)

        s = self.sharpness
        for r_idx, (cond, aid, score) in enumerate(self.rules):
            n_pos = 2 * r_idx
            n_neg = 2 * r_idx + 1
            for var, w in cond.weights.items():
                W1[n_pos, in_idx[var]] = s * w
                W1[n_neg, in_idx[var]] = s * w
            # Shift by +0.5 so exact boundary has smooth transition and margin >= 0.005 snaps to {0, 1}
            b1[n_pos] = s * cond.bias + 0.5
            b1[n_neg] = s * cond.bias - 0.5
            W2[aid, n_pos] = score
            W2[aid, n_neg] = -score

        l1 = nn.Linear(d_in, d_hid, dtype=dtype)
        l2 = nn.Linear(d_hid, d_out, dtype=dtype)
        with torch.no_grad():
            l1.weight.copy_(torch.tensor(W1, dtype=dtype))
            l1.bias.copy_(torch.tensor(b1, dtype=dtype))
            l2.weight.copy_(torch.tensor(W2, dtype=dtype))
            l2.bias.copy_(torch.tensor(b2, dtype=dtype))
        return nn.Sequential(l1, nn.ReLU(), l2)


# ---------------------------------------------------------------------------
# Surgical Weight-Space Patching Utilities (Takehi et al., 2026)
# ---------------------------------------------------------------------------

def patch_mlp_add_rule(
    mlp: nn.Sequential,
    w_cond: Sequence[float],
    b_cond: float,
    delta_logits: Sequence[float],
    sharpness: float = 200.0,
) -> nn.Sequential:
    """
    Surgically patch an existing 2-layer ReLU MLP (Linear -> ReLU -> Linear) by appending
    a single 2-ReLU snapping correction rule:
        whenever (w_cond^T x + b_cond >= 0), add `delta_logits` to the output.
    Leaves all existing neurons & behaviors untouched — zero retraining required!
    """
    l1, act, l2 = mlp[0], mlp[1], mlp[2]
    assert isinstance(l1, nn.Linear) and isinstance(l2, nn.Linear)
    dtype = l1.weight.dtype
    device = l1.weight.device

    d_in = l1.in_features
    d_hid = l1.out_features
    d_out = l2.out_features

    new_l1 = nn.Linear(d_in, d_hid + 2, dtype=dtype, device=device)
    new_l2 = nn.Linear(d_hid + 2, d_out, dtype=dtype, device=device)

    w_c = torch.tensor(w_cond, dtype=dtype, device=device) * sharpness
    d_l = torch.tensor(delta_logits, dtype=dtype, device=device)

    with torch.no_grad():
        new_l1.weight[:d_hid].copy_(l1.weight)
        new_l1.bias[:d_hid].copy_(l1.bias)
        new_l1.weight[d_hid].copy_(w_c)
        new_l1.weight[d_hid + 1].copy_(w_c)
        new_l1.bias[d_hid] = sharpness * b_cond + 0.5
        new_l1.bias[d_hid + 1] = sharpness * b_cond - 0.5

        new_l2.weight[:, :d_hid].copy_(l2.weight)
        new_l2.bias.copy_(l2.bias)
        new_l2.weight[:, d_hid].copy_(d_l)
        new_l2.weight[:, d_hid + 1].copy_(-d_l)

    return nn.Sequential(new_l1, nn.ReLU(), new_l2)


def patch_linear_suppress_direction(
    linear: nn.Linear,
    bad_direction: torch.Tensor,
    strength: float = 1.0,
) -> None:
    """
    In-place rank-1 surgical weight edit on `linear` (out_features x in_features):
    projects out `bad_direction` from the output space:
        W <- W - strength * (v v^T) W,   b <- b - strength * (v^T b) v
    where v = bad_direction / ||bad_direction||.
    """
    with torch.no_grad():
        v = bad_direction.to(dtype=linear.weight.dtype, device=linear.weight.device)
        v = v / (v.norm() + 1e-12)
        proj_w = torch.outer(v, v @ linear.weight)
        linear.weight.sub_(strength * proj_w)
        if linear.bias is not None:
            linear.bias.sub_(strength * torch.dot(v, linear.bias) * v)


# ---------------------------------------------------------------------------
# General Multi-Layer ReLU MLP Compiler (e.g. exact 600 -> 32 -> 32 -> 6!)
# ---------------------------------------------------------------------------

class MLPAffine:
    """Affine expression over either raw inputs (layer=0) or hidden ReLUs (layer=1,2,...)."""

    def __init__(self, compiler: "MLPCompiler", layer: int, coeffs: Dict[int, float], bias: float = 0.0):
        self.compiler = compiler
        self.layer = int(layer)
        self.coeffs = {int(k): float(v) for k, v in coeffs.items() if v != 0}
        self.bias = float(bias)

    def _lift_to(self, target_layer: int) -> "MLPAffine":
        cur = self
        while cur.layer < target_layer:
            # Exact identity pass-through: x = ReLU(x) - ReLU(-x)
            p = cur.compiler.relu(cur)
            n = cur.compiler.relu(-cur)
            cur = p - n
        return cur

    def __add__(self, other: Union["MLPAffine", float, int]) -> "MLPAffine":
        if isinstance(other, (int, float)):
            return MLPAffine(self.compiler, self.layer, self.coeffs, self.bias + float(other))
        L = max(self.layer, other.layer)
        a = self._lift_to(L)
        b = other._lift_to(L)
        c = dict(a.coeffs)
        for k, v in b.coeffs.items():
            c[k] = c.get(k, 0.0) + v
        return MLPAffine(self.compiler, L, c, a.bias + b.bias)

    def __radd__(self, other: Union[float, int]) -> "MLPAffine":
        return self.__add__(other)

    def __neg__(self) -> "MLPAffine":
        return MLPAffine(self.compiler, self.layer, {k: -v for k, v in self.coeffs.items()}, -self.bias)

    def __sub__(self, other: Union["MLPAffine", float, int]) -> "MLPAffine":
        return self + (-other)

    def __rsub__(self, other: Union[float, int]) -> "MLPAffine":
        return (-self) + other

    def __mul__(self, scalar: Union[float, int]) -> "MLPAffine":
        s = float(scalar)
        return MLPAffine(self.compiler, self.layer, {k: v * s for k, v in self.coeffs.items()}, self.bias * s)

    def __rmul__(self, scalar: Union[float, int]) -> "MLPAffine":
        return self.__mul__(scalar)


class MLPCompiler:
    """
    Deterministic Multi-Layer ReLU MLP Compiler.

    Write high-level algebraic expressions over raw inputs (e.g. a 10x10x6 MinAtar grid),
    apply `relu`, `clamp01`, `step`, `gate`, `mux`, and compile directly into a fixed-shape
    standard PyTorch MLP: `nn.Sequential(Linear(d_in, h1), ReLU(), Linear(h1, h2), ReLU(), Linear(h2, d_out))`.
    """

    def __init__(self, d_in: int, d_out: int):
        self.d_in = validate_positive_int(d_in, "d_in")
        self.d_out = validate_positive_int(d_out, "d_out")
        # neurons[L] = list of (coeffs_dict_from_layer_L, bias) producing layer L+1
        self.neurons: Dict[int, List[Tuple[Dict[int, float], float]]] = {}
        self.outputs: List[MLPAffine] = [MLPAffine(self, 0, {}, 0.0) for _ in range(d_out)]

    def input_var(self, idx: int) -> MLPAffine:
        return MLPAffine(self, 0, {int(idx): 1.0}, 0.0)

    def linear_combo(self, terms: Sequence[Tuple[int, float]], bias: float = 0.0) -> MLPAffine:
        coeffs: Dict[int, float] = {}
        for idx, w in terms:
            coeffs[int(idx)] = coeffs.get(int(idx), 0.0) + float(w)
        return MLPAffine(self, 0, coeffs, float(bias))

    def relu(self, expr: MLPAffine) -> MLPAffine:
        """Allocate a ReLU neuron in layer (expr.layer + 1), with automatic CSE deduplication."""
        L = expr.layer
        bucket = self.neurons.setdefault(L, [])
        key = (tuple(sorted((k, float(v).hex()) for k, v in expr.coeffs.items())), float(expr.bias).hex())
        for idx, (c, b) in enumerate(bucket):
            ck = (tuple(sorted((k, float(v).hex()) for k, v in c.items())), float(b).hex())
            if ck == key:
                return MLPAffine(self, L + 1, {idx: 1.0}, 0.0)
        idx = len(bucket)
        bucket.append((dict(expr.coeffs), float(expr.bias)))
        return MLPAffine(self, L + 1, {idx: 1.0}, 0.0)

    def clamp01(self, expr: MLPAffine) -> MLPAffine:
        """Exact hard-sigmoid: ReLU(expr) - ReLU(expr - 1) in [0, 1]."""
        return self.relu(expr) - self.relu(expr - 1.0)

    def step(self, expr: MLPAffine, sharpness: float = 20.0) -> MLPAffine:
        """Sharp 0/1 indicator: ~1 when expr > 0, ~0 when expr < 0."""
        return self.clamp01(sharpness * expr + 0.5)

    def gate(self, flag01: MLPAffine, val: MLPAffine, M: float = 30.0) -> MLPAffine:
        """Exact 2-ReLU gated value: returns `val` when flag01=1, and 0 when flag01=0 (|val| <= M)."""
        return self.relu(val + M * flag01 - M) - self.relu(-val + M * flag01 - M)

    def set_output(self, action_idx: int, expr: MLPAffine) -> None:
        self.outputs[int(action_idx)] = expr

    def compile(
        self,
        hidden_sizes: Optional[Sequence[int]] = None,
        dtype: torch.dtype = torch.float32,
    ) -> nn.Sequential:
        """
        Compile into exact `nn.Sequential(Linear, ReLU, ..., Linear)`.
        If `hidden_sizes` is None, automatically uses the exact minimal neuron count per layer!
        """
        if hidden_sizes is not None:
            hidden_sizes = tuple(
                validate_positive_int(size, f"hidden_sizes[{index}]")
                for index, size in enumerate(hidden_sizes)
            )
        if hidden_sizes is None:
            n_hid = max((max(self.neurons.keys()) + 1) if self.neurons else 1, max(o.layer for o in self.outputs))
            # Lift outputs first so any pass-through neurons are accounted for
            final_outs = [o._lift_to(n_hid) for o in self.outputs]
            hidden_sizes = tuple(max(len(self.neurons.get(L, [])), 1) for L in range(n_hid))
        else:
            n_hid = len(hidden_sizes)
            final_outs = [o._lift_to(n_hid) for o in self.outputs]

        # Validate neuron counts fit within requested hidden_sizes
        for L, h_max in enumerate(hidden_sizes):
            used = len(self.neurons.get(L, []))
            if used > h_max:
                raise ValueError(f"Layer {L+1} used {used} ReLU neurons, exceeding hidden_size={h_max}")

        layers: List[nn.Module] = []
        prev_dim = self.d_in
        for L, h_dim in enumerate(hidden_sizes):
            lin = nn.Linear(prev_dim, h_dim, dtype=dtype)
            with torch.no_grad():
                lin.weight.zero_()
                lin.bias.zero_()
                for j, (coeffs, bias) in enumerate(self.neurons.get(L, [])):
                    for i, w in coeffs.items():
                        lin.weight[j, i] = w
                    lin.bias[j] = bias
            layers.append(lin)
            layers.append(nn.ReLU())
            prev_dim = h_dim

        out_lin = nn.Linear(prev_dim, self.d_out, dtype=dtype)
        with torch.no_grad():
            out_lin.weight.zero_()
            out_lin.bias.zero_()
            for a, expr in enumerate(final_outs):
                for i, w in expr.coeffs.items():
                    out_lin.weight[a, i] = w
                out_lin.bias[a] = expr.bias
        layers.append(out_lin)
        return nn.Sequential(*layers)


# ---------------------------------------------------------------------------
# General Surgical Weight-Space Patcher (`splice_patch`) for ANY ReLU/Tanh MLP
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Cond:
    """Atomic threshold condition on raw input: `sign * (x[obs_idx] - threshold) > 0`."""
    obs_idx: int
    sign: float        # +1.0 for x > threshold, -1.0 for x < threshold
    threshold: float


@dataclass(frozen=True)
class PatchRule:
    """
    High-level corrective rule compiled into an existing MLP:
      When ALL `conds` hold (and optionally NOT `unless_rule`), add `gain` to `action_idx`.
    """
    conds: Tuple[Cond, ...]
    action_idx: int
    gain: float = 40.0
    unless_rule: Optional[int] = None


def splice_patch(
    layers: Sequence[Tuple[np.ndarray, np.ndarray, str]],
    rules: Sequence[PatchRule],
    slot_start: Optional[int] = None,
) -> Tuple[List[Tuple[np.ndarray, np.ndarray]], dict]:
    """
    Deterministically compile high-level `PatchRule`s into a minimal K-neuron express lane
    and splice it into ANY existing multi-layer MLP (any depth >= 4, ReLU or tanh!).

    Args:
      layers: list of `(W, b, act)` with `W` shape `(in_dim, out_dim)`, `b` shape `(out_dim,)`,
              `act` in `{"relu", "tanh", "linear"}` (last layer must be `"linear"`).
      rules:  list of `PatchRule` objects.
      slot_start: optional starting hidden neuron index (defaults to `H - K`, tail lanes).

    Returns:
      `(patched_wb_list, report_dict)` with zero manual matrix edits required!
    """
    if len(layers) < 4:
        raise ValueError("splice_patch requires at least 3 hidden layers + 1 linear head")

    # 1. Collect unique atomic conditions
    atoms: List[Cond] = []
    for r in rules:
        for c in r.conds:
            if c not in atoms:
                atoms.append(c)

    n_atoms = len(atoms)
    n_rules = len(rules)
    K = max(n_atoms, n_rules + 1)  # +1 for constant reference slot in tanh heads

    # Copy weights and isolate ONLY K lanes in every hidden layer
    patched = [(W.astype(np.float64).copy(), b.astype(np.float64).copy()) for W, b, _ in layers]
    acts = [act.lower() for _, _, act in layers]
    n_hid = len(layers) - 1
    H = patched[0][0].shape[1]
    s0 = (H - K) if slot_start is None else int(slot_start)
    sl = slice(s0, s0 + K)

    # Zero cross-connections only for the K carved-out lanes (leaving H - K neurons untouched!)
    patched[0][0][:, sl] = 0.0
    patched[0][1][sl] = 0.0
    for L in range(1, n_hid):
        patched[L][0][:, sl] = 0.0
        patched[L][0][sl, :] = 0.0
        patched[L][1][sl] = 0.0
    patched[n_hid][0][sl, :] = 0.0

    # Layer 0: extract shifted atomic features u_i = sign_i * (x[idx] - thr)
    W0, b0 = patched[0]
    for i, c in enumerate(atoms):
        W0[c.obs_idx, s0 + i] = c.sign
        b0[s0 + i] = -c.sign * c.threshold

    # Layer 1: sharpen each atom into a clean {-1, +1} (tanh) or {0, 1} (relu) logic bit
    W1, b1 = patched[1]
    for i in range(n_atoms):
        if acts[1] == "tanh":
            W1[s0 + i, s0 + i] = 20.0
            b1[s0 + i] = -1.0
        else:
            W1[s0 + i, s0 + i] = 20.0
            b1[s0 + i] = 0.0

    # Layer 2: compile base AND gates for all rules (those without `unless_rule` first)
    W2, b2 = patched[2]
    const_slot = s0 + n_rules  # constant +1 reference lane for tanh -> {0, 1} conversion
    for ri, rule in enumerate(rules):
        idxs = [atoms.index(c) for c in rule.conds]
        if acts[2] == "tanh":
            for ai in idxs:
                W2[s0 + ai, s0 + ri] = 4.0
            b2[s0 + ri] = -4.0 * (len(idxs) - 1.0)
        else:
            for ai in idxs:
                W2[s0 + ai, s0 + ri] = 1.0
            b2[s0 + ri] = -(len(idxs) - 1.0)
    if acts[2] == "tanh":
        b2[const_slot] = 5.0

    # Layer 3: apply any `unless_rule` exclusions (`rule_i AND NOT rule_j`), else propagate!
    W3, b3 = patched[3]
    for ri, rule in enumerate(rules):
        if rule.unless_rule is not None:
            uj = rule.unless_rule
            if acts[3] == "tanh":
                W3[s0 + ri, s0 + ri] = 4.0
                W3[s0 + uj, s0 + ri] = -4.0
                b3[s0 + ri] = -4.0
            else:
                W3[s0 + ri, s0 + ri] = 1.0
                W3[s0 + uj, s0 + ri] = -1.0
        else:
            W3[s0 + ri, s0 + ri] = 4.0 if acts[3] == "tanh" else 1.0
    if acts[3] == "tanh":
        W3[const_slot, const_slot] = 4.0

    # Layers 4 .. n_hid-1: auto-propagate all rule lanes + const lane to the output head!
    for L in range(4, n_hid):
        WL, bL = patched[L]
        gain_p = 4.0 if acts[L] == "tanh" else 1.0
        for ri in range(n_rules):
            WL[s0 + ri, s0 + ri] = gain_p
        if acts[L] == "tanh":
            WL[const_slot, const_slot] = gain_p

    # Output Head: add `+gain * 0.5 * (rule_pm + 1)` (tanh) or `+gain * rule_01` (relu)
    Wh, _ = patched[n_hid]
    last_hid_act = acts[n_hid - 1]
    for ri, rule in enumerate(rules):
        if last_hid_act == "tanh":
            Wh[s0 + ri, rule.action_idx] += 0.5 * rule.gain
            Wh[const_slot, rule.action_idx] += 0.5 * rule.gain
        else:
            Wh[s0 + ri, rule.action_idx] += rule.gain

    total_p = sum(W.size + b.size for W, b, _ in layers)
    changed_p = sum(
        int(np.count_nonzero(pW != oW)) + int(np.count_nonzero(pb != ob))
        for (pW, pb), (oW, ob, _) in zip(patched, layers)
    )
    report = {
        "total_params": total_p,
        "changed_params": changed_p,
        "pct_changed": 100.0 * changed_p / total_p,
        "lanes_used": K,
        "slot_range": (s0, s0 + K - 1),
    }
    return patched, report
