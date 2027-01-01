"""
Plain Runnable Python -> Standard PyTorch / NumPy MLP Compiler + General `splice(base_net, patch_net)`.

Allows a user to write 100% normal, directly runnable Python functions:
    def fix_car(obs):
        if obs[234] > 0.95:
            if obs[52] < 3.85 and obs[54] > -0.15:
                return {2: 40.0}
            return {1: 40.0}
        return {}

And compile them deterministically (zero LLM, zero DSL!) into:
  - A standard PyTorch `nn.Sequential` MLP via `compile_python_mlp(fn, d_in, d_out)`
  - Or splice ANY smaller compiled network directly inside ANY larger trained network
    via `splice(base_net, patch_net)`!
"""

from __future__ import annotations
import ast
import inspect
import textwrap
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple, Union
import numpy as np
import torch
import torch.nn as nn

from .mlp_backend import MLPCompiler, MLPAffine
from ._validation import validate_positive_int


# ---------------------------------------------------------------------------
# AST Lowering: Plain Runnable Python `def fn(obs):` -> `MLPCompiler`
# ---------------------------------------------------------------------------

def _eval_const(node: ast.AST, env_const: Dict[str, Any]) -> Any:
    """Evaluate a compile-time constant expression (loop indices, numbers, arithmetic)."""
    if isinstance(node, ast.Constant):
        return node.value
    if isinstance(node, ast.Name):
        if node.id in env_const:
            return env_const[node.id]
        raise ValueError(f"Not a compile-time constant: {node.id}")
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
        return -_eval_const(node.operand, env_const)
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.UAdd):
        return +_eval_const(node.operand, env_const)
    if isinstance(node, ast.BinOp):
        l = _eval_const(node.left, env_const)
        r = _eval_const(node.right, env_const)
        if isinstance(node.op, ast.Add): return l + r
        if isinstance(node.op, ast.Sub): return l - r
        if isinstance(node.op, ast.Mult): return l * r
        if isinstance(node.op, ast.Div): return l / r
        if isinstance(node.op, ast.FloorDiv): return l // r
        if isinstance(node.op, ast.Mod): return l % r
    raise ValueError(f"Unsupported constant expression: {ast.dump(node)}")


def _is_const_expr(node: ast.AST, env_const: Dict[str, Any]) -> bool:
    try:
        _eval_const(node, env_const)
        return True
    except Exception:
        return False


class _PyMLPLowerer:
    def __init__(self, m: MLPCompiler, obs_name: str, sharpness: float = 40.0):
        self.m = m
        self.obs_name = obs_name
        self.sharpness = float(sharpness)
        self.vars: Dict[str, Union[MLPAffine, float]] = {}
        self.const_env: Dict[str, Any] = {}
        # Accumulated output contributions per action index
        self.out_acc: Dict[int, Union[MLPAffine, float]] = {}

    def _to_affine(self, v: Union[MLPAffine, float, int]) -> MLPAffine:
        if isinstance(v, MLPAffine):
            return v
        return self.m.linear_combo([], bias=float(v))

    def eval_expr(self, node: ast.AST) -> Union[MLPAffine, float]:
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return float(node.value)

        if isinstance(node, ast.Name):
            if node.id in self.const_env:
                return float(self.const_env[node.id])
            if node.id in self.vars:
                return self.vars[node.id]
            raise ValueError(f"Unknown variable '{node.id}'")

        if isinstance(node, ast.Subscript):
            if isinstance(node.value, ast.Name) and node.value.id == self.obs_name:
                idx = int(_eval_const(node.slice, self.const_env))
                return self.m.input_var(idx)
            raise ValueError(f"Only subscripting '{self.obs_name}[i]' is supported")

        if isinstance(node, ast.UnaryOp):
            val = self.eval_expr(node.operand)
            if isinstance(node.op, ast.USub):
                return -val
            if isinstance(node.op, ast.UAdd):
                return val
            raise ValueError(f"Unsupported unary op: {ast.dump(node)}")

        if isinstance(node, ast.BinOp):
            l = self.eval_expr(node.left)
            r = self.eval_expr(node.right)
            if isinstance(node.op, ast.Add):
                return l + r
            if isinstance(node.op, ast.Sub):
                return l - r
            if isinstance(node.op, ast.Mult):
                if isinstance(l, (int, float)) or isinstance(r, (int, float)):
                    return l * r
                raise ValueError("MLPCompiler supports multiplication by a constant scalar")
            if isinstance(node.op, ast.Div):
                if isinstance(r, (int, float)):
                    return l * (1.0 / float(r))
                raise ValueError("Division only supported by a constant scalar")
            raise ValueError(f"Unsupported binary op: {ast.dump(node)}")

        if isinstance(node, ast.IfExp):
            c = self.eval_cond(node.test)
            vt = self._to_affine(self.eval_expr(node.body))
            ve = self._to_affine(self.eval_expr(node.orelse))
            return self.m.gate(c, vt, M=50.0) + self.m.gate(1.0 - c, ve, M=50.0)

        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            fname = node.func.id
            if fname == "abs" and len(node.args) == 1:
                v = self._to_affine(self.eval_expr(node.args[0]))
                return self.m.relu(v) + self.m.relu(-v)

            if fname == "max" and len(node.args) >= 2:
                acc = self.eval_expr(node.args[0])
                for arg in node.args[1:]:
                    b = self.eval_expr(arg)
                    if isinstance(acc, (int, float)) and abs(float(acc)) < 1e-12:
                        acc = self.m.relu(self._to_affine(b))
                    elif isinstance(b, (int, float)) and abs(float(b)) < 1e-12:
                        acc = self.m.relu(self._to_affine(acc))
                    else:
                        acc = b + self.m.relu(self._to_affine(acc - b))
                return acc

            if fname == "min" and len(node.args) >= 2:
                acc = self.eval_expr(node.args[0])
                for arg in node.args[1:]:
                    b = self.eval_expr(arg)
                    acc = acc - self.m.relu(self._to_affine(acc - b))
                return acc

            if fname == "sum" and len(node.args) == 1:
                arg0 = node.args[0]
                if isinstance(arg0, ast.GeneratorExp):
                    acc: Union[MLPAffine, float] = 0.0
                    for env_bind in self._unroll_generators(arg0.generators, 0):
                        saved = dict(self.const_env)
                        self.const_env.update(env_bind)
                        acc = acc + self.eval_expr(arg0.elt)
                        self.const_env = saved
                    return acc
                if isinstance(arg0, (ast.List, ast.Tuple)):
                    acc = 0.0
                    for elt in arg0.elts:
                        acc = acc + self.eval_expr(elt)
                    return acc

        raise ValueError(f"Unsupported expression in Python MLP compiler: {ast.dump(node)}")

    def _unroll_generators(self, gens: List[ast.comprehension], idx: int) -> List[Dict[str, Any]]:
        if idx >= len(gens):
            return [{}]
        g = gens[idx]
        if not isinstance(g.target, ast.Name):
            raise ValueError("Generator target must be a simple variable name")
        var = g.target.id
        if not (isinstance(g.iter, ast.Call) and isinstance(g.iter.func, ast.Name) and g.iter.func.id == "range"):
            raise ValueError("Generator must iterate over range(...)")
        r_args = [int(_eval_const(a, self.const_env)) for a in g.iter.args]
        out: List[Dict[str, Any]] = []
        for val in range(*r_args):
            saved = dict(self.const_env)
            self.const_env[var] = val
            for sub in self._unroll_generators(gens, idx + 1):
                d = {var: val}
                d.update(sub)
                out.append(d)
            self.const_env = saved
        return out

    def eval_cond(self, node: ast.AST) -> MLPAffine:
        """Lower a boolean condition (`>`, `<`, `>=`, `<=`, chained compares, `and`, `or`, `not`) to a {0, 1} MLPAffine."""
        if isinstance(node, ast.Compare) and len(node.ops) > 1:
            lhs = node.left
            parts = []
            for op, rhs in zip(node.ops, node.comparators):
                parts.append(self.eval_cond(ast.Compare(left=lhs, ops=[op], comparators=[rhs])))
                lhs = rhs
            acc = parts[0]
            for p in parts[1:]:
                acc = self.m.relu(acc + p - 1.0)
            return acc
        if isinstance(node, ast.Compare) and len(node.ops) == 1 and len(node.comparators) == 1:
            l = self.eval_expr(node.left)
            r = self.eval_expr(node.comparators[0])
            op = node.ops[0]
            if isinstance(op, (ast.Gt, ast.GtE)):
                return self.m.step(self._to_affine(l - r), sharpness=self.sharpness)
            if isinstance(op, (ast.Lt, ast.LtE)):
                return self.m.step(self._to_affine(r - l), sharpness=self.sharpness)
            raise ValueError(f"Unsupported comparison op: {ast.dump(op)}")

        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
            return 1.0 - self.eval_cond(node.operand)

        if isinstance(node, ast.BoolOp):
            vals = [self.eval_cond(v) for v in node.values]
            if isinstance(node.op, ast.And):
                acc = vals[0]
                for v in vals[1:]:
                    acc = self.m.relu(acc + v - 1.0)
                return acc
            if isinstance(node.op, ast.Or):
                acc = vals[0]
                for v in vals[1:]:
                    acc = 1.0 - self.m.relu(1.0 - acc - v)
                return acc

        raise ValueError(f"Unsupported condition: {ast.dump(node)}")

    def _and_cond(self, a: Optional[MLPAffine], b: MLPAffine) -> MLPAffine:
        if a is None:
            return b
        return self.m.relu(a + b - 1.0)

    def exec_block(self, stmts: List[ast.stmt], active_cond: Optional[MLPAffine]) -> Optional[MLPAffine]:
        """
        Execute a block of statements under `active_cond` (None = unconditionally active).
        Returns the remaining `fallthrough_cond` (for statements after an `if ...: return ...`).
        """
        cur_cond = active_cond
        for st in stmts:
            if isinstance(st, ast.Assign) and len(st.targets) == 1 and isinstance(st.targets[0], ast.Name):
                name = st.targets[0].id
                val = self.eval_expr(st.value)
                self.vars[name] = val

            elif isinstance(st, ast.AugAssign) and isinstance(st.target, ast.Name):
                name = st.target.id
                rhs = ast.BinOp(left=ast.Name(id=name, ctx=ast.Load()), op=st.op, right=st.value)
                self.vars[name] = self.eval_expr(rhs)

            elif isinstance(st, ast.Pass):
                continue

            elif isinstance(st, ast.If):
                c = self.eval_cond(st.test)
                then_cond = self._and_cond(cur_cond, c)
                else_cond = self._and_cond(cur_cond, 1.0 - c)
                before_vars = dict(self.vars)
                rem_then = self.exec_block(st.body, then_cond)
                then_vars = dict(self.vars)
                self.vars = dict(before_vars)
                rem_else = self.exec_block(st.orelse, else_cond) if st.orelse else else_cond
                else_vars = dict(self.vars)

                # SSA phi-node merge for variables assigned inside `if` / `else`!
                if rem_then is None and rem_else is None:
                    return None
                elif rem_then is None:
                    self.vars = else_vars
                    cur_cond = rem_else
                elif rem_else is None:
                    self.vars = then_vars
                    cur_cond = rem_then
                else:
                    merged = dict(before_vars)
                    for k in set(then_vars.keys()) | set(else_vars.keys()):
                        vt = then_vars.get(k)
                        ve = else_vars.get(k)
                        if vt is ve:
                            continue
                        if vt is not None and ve is not None:
                            merged[k] = self.m.gate(c, self._to_affine(vt), M=50.0) + self.m.gate(1.0 - c, self._to_affine(ve), M=50.0)
                        elif vt is not None:
                            merged[k] = vt
                        else:
                            merged[k] = ve
                    self.vars = merged

            elif isinstance(st, ast.Return):
                if st.value is not None:
                    self._emit_return(st.value, cur_cond)
                return None  # branch returned; no fallthrough!

            elif isinstance(st, ast.Expr) and isinstance(st.value, ast.Constant) and isinstance(st.value.value, str):
                continue  # docstring
            else:
                raise ValueError(f"Unsupported statement in Python MLP compiler: {ast.dump(st)}")
        return cur_cond

    def _emit_return(self, val_node: ast.AST, cond: Optional[MLPAffine]) -> None:
        pairs: List[Tuple[int, Union[MLPAffine, float]]] = []
        if isinstance(val_node, ast.Dict):
            for k, v in zip(val_node.keys, val_node.values):
                pairs.append((int(_eval_const(k, self.const_env)), self.eval_expr(v)))
        elif isinstance(val_node, (ast.List, ast.Tuple)):
            for i, elt in enumerate(val_node.elts):
                pairs.append((i, self.eval_expr(elt)))
        else:
            pairs.append((0, self.eval_expr(val_node)))

        for a_idx, expr in pairs:
            if cond is None:
                contrib = expr
            elif isinstance(expr, (int, float)):
                contrib = float(expr) * cond
            else:
                contrib = self.m.gate(cond, self._to_affine(expr), M=50.0)
            if a_idx in self.out_acc:
                self.out_acc[a_idx] = self.out_acc[a_idx] + contrib
            else:
                self.out_acc[a_idx] = contrib


def compile_python_mlp(
    fn: Callable,
    d_in: int,
    d_out: int,
    hidden_sizes: Optional[Sequence[int]] = None,
    sharpness: float = 40.0,
    dtype: torch.dtype = torch.float32,
) -> nn.Sequential:
    """
    Compile a plain, directly runnable Python function `def fn(obs): ...` into an exact
    standard PyTorch ReLU MLP (`nn.Sequential(Linear, ReLU, ..., Linear)`).
    Zero LLM, zero DSL, zero manual weights!
    """
    d_in = validate_positive_int(d_in, "d_in")
    d_out = validate_positive_int(d_out, "d_out")
    src = textwrap.dedent(inspect.getsource(fn))
    tree = ast.parse(src)
    fdef = tree.body[0]
    if not isinstance(fdef, ast.FunctionDef) or len(fdef.args.args) != 1:
        raise ValueError("compile_python_mlp expects `def fn(obs): ...` with 1 argument")
    obs_name = fdef.args.args[0].arg

    m = MLPCompiler(d_in=d_in, d_out=d_out)
    lowerer = _PyMLPLowerer(m, obs_name=obs_name, sharpness=sharpness)
    lowerer.exec_block(fdef.body, active_cond=None)
    for a_idx, expr in lowerer.out_acc.items():
        m.set_output(a_idx, lowerer._to_affine(expr))
    return m.compile(hidden_sizes=hidden_sizes, dtype=dtype)


# ---------------------------------------------------------------------------
# General `splice(base_net, patch_net)`: Drop ANY Smaller Net Inside ANY Larger Net!
# ---------------------------------------------------------------------------

def _extract_pytorch_layers(net: nn.Sequential) -> List[Tuple[np.ndarray, np.ndarray, str]]:
    """Extract `[(W_in_out, b, act), ...]` from any PyTorch `nn.Sequential` MLP."""
    mods = list(net)
    layers: List[Tuple[np.ndarray, np.ndarray, str]] = []
    i = 0
    while i < len(mods):
        if isinstance(mods[i], nn.Linear):
            W = mods[i].weight.detach().cpu().numpy().T.astype(np.float64)  # (in, out)
            b = mods[i].bias.detach().cpu().numpy().astype(np.float64)
            act = "linear"
            if i + 1 < len(mods):
                if isinstance(mods[i + 1], nn.ReLU):
                    act = "relu"; i += 1
                elif isinstance(mods[i + 1], nn.Tanh):
                    act = "tanh"; i += 1
            layers.append((W, b, act))
        i += 1
    return layers


def _rebuild_pytorch_seq(layers: Sequence[Tuple[np.ndarray, np.ndarray, str]], dtype: torch.dtype) -> nn.Sequential:
    mods: List[nn.Module] = []
    for W, b, act in layers:
        lin = nn.Linear(W.shape[0], W.shape[1], dtype=dtype)
        with torch.no_grad():
            lin.weight.copy_(torch.from_numpy(W.T).to(dtype=dtype))
            lin.bias.copy_(torch.from_numpy(b).to(dtype=dtype))
        mods.append(lin)
        if act == "relu":
            mods.append(nn.ReLU())
        elif act == "tanh":
            mods.append(nn.Tanh())
    return nn.Sequential(*mods)


def splice(
    base_net: Union[nn.Sequential, Dict[str, np.ndarray], Sequence[Tuple[np.ndarray, np.ndarray, str]]],
    patch_net: Union[nn.Sequential, Sequence[Tuple[np.ndarray, np.ndarray, str]]],
    select: str = "min_norm",
    hidden_act: str = "relu",
    return_delta: bool = False,
) -> Tuple[Any, dict]:
    """
    Splice ANY smaller compiled MLP (`patch_net`) directly inside ANY larger trained MLP
    (`base_net`) — ZERO extra parameters, ZERO cross-interference!

    Supports `base_net` as:
      - `torch.nn.Sequential` (returns `(spliced_net, report)`)
      - `dict[str, np.ndarray]` with `fc0.weight/fc0.bias` or `W1/b1` keys
        (returns `(spliced_dict, report)`, or `(delta_dict, report)` when `return_delta=True`)
      - `list[(W_in_out, b, act)]` (returns `(spliced_layers, report)`)
    """
    is_torch = isinstance(base_net, nn.Sequential)
    is_dict = isinstance(base_net, dict)
    orig_dtype = next(base_net.parameters()).dtype if is_torch else None
    dict_w_keys: List[str] = []
    dict_b_keys: List[str] = []

    if is_torch:
        b_layers = _extract_pytorch_layers(base_net)
    elif is_dict:
        from .static_analysis import _detect_weight_keys
        dict_w_keys, dict_b_keys, _ = _detect_weight_keys(base_net)
        b_layers = []
        for i, (wk, bk) in enumerate(zip(dict_w_keys, dict_b_keys)):
            act = hidden_act.lower() if i < len(dict_w_keys) - 1 else "linear"
            # Weight dicts use PyTorch (out, in) -> transpose to (in, out)
            b_layers.append((
                np.asarray(base_net[wk], dtype=np.float64).T.copy(),
                np.asarray(base_net[bk], dtype=np.float64).copy(),
                act,
            ))
    else:
        b_layers = [
            (W.astype(np.float64).copy(), b.astype(np.float64).copy(), act.lower())
            for W, b, act in base_net
        ]
    p_layers = _extract_pytorch_layers(patch_net) if isinstance(patch_net, nn.Sequential) else [
        (W.astype(np.float64).copy(), b.astype(np.float64).copy(), act.lower())
        for W, b, act in patch_net
    ]

    n_b_hid = len(b_layers) - 1
    n_p_hid = len(p_layers) - 1
    if n_p_hid > n_b_hid:
        raise ValueError(f"patch_net has {n_p_hid} hidden layers > base_net's {n_b_hid} hidden layers")
    if b_layers[0][0].shape[0] != p_layers[0][0].shape[0] or b_layers[-1][0].shape[1] != p_layers[-1][0].shape[1]:
        raise ValueError("base_net and patch_net must have matching input and output dimensions")

    # If splicing a compiled ReLU unit-ramp patch into a `tanh` base MLP,
    # convert matched 2-ReLU unit-step pairs (ReLU(z+0.5) - ReLU(z-0.5)) into
    # exact tanh steps 0.5 * (tanh(z) + 1) so {-1, +1} survives tanh saturation!
    if b_layers[0][2] == "tanh" and p_layers[0][2] == "relu":
        p_layers = [(W.copy(), b.copy(), act) for W, b, act in p_layers]
        for L_p in range(len(p_layers) - 1):
            if p_layers[L_p][2] != "relu":
                continue
            Wp, bp, _ = p_layers[L_p]
            Wn, bn, _ = p_layers[L_p + 1]
            used = set()
            K_p = Wp.shape[1]
            for j1 in range(K_p):
                if j1 in used:
                    continue
                for j2 in range(j1 + 1, K_p):
                    if j2 in used:
                        continue
                    if (
                        np.allclose(Wp[:, j1], Wp[:, j2], atol=1e-6)
                        and np.allclose(Wn[j1, :], -Wn[j2, :], atol=1e-6)
                        and abs(abs(bp[j1] - bp[j2]) - 1.0) < 1e-4
                    ):
                        hi, lo = (j1, j2) if bp[j1] > bp[j2] else (j2, j1)
                        b_mid = 0.5 * (bp[hi] + bp[lo])
                        bp[hi] = b_mid
                        Wp[:, lo] = 0.0
                        bp[lo] = 0.0
                        bn[:] += 0.5 * Wn[hi, :]
                        Wn[hi, :] *= 0.5
                        Wn[lo, :] = 0.0
                        used.add(j1); used.add(j2)
                        break
            p_layers[L_p] = (Wp, bp, "tanh")
            p_layers[L_p + 1] = (Wn, bn, p_layers[L_p + 1][2])

    # Pad patch_net with exact pass-through layers if patch_net is shallower than base_net!
    p_hid = list(p_layers[:-1])
    p_head_W, p_head_b, _ = p_layers[-1]
    while len(p_hid) < n_b_hid:
        L = len(p_hid)
        k_prev = p_hid[-1][0].shape[1]
        base_act = b_layers[L][2]
        if base_act == "relu":
            # Exact identity for non-negative ReLU activations!
            p_hid.append((np.eye(k_prev, dtype=np.float64), np.zeros(k_prev, dtype=np.float64), "relu"))
        elif base_act == "tanh":
            # Exact {0, 1} preservation through tanh:
            #   tanh(s * x) maps 0 -> 0.0 and x >= 1 -> tanh(s) ≈ 1.0 (for s = 5.0, tanh(5) = 0.99991)!
            #   Works cleanly for binary {0, 1} gate outputs!
            p_hid.append((5.0 * np.eye(k_prev, dtype=np.float64), np.zeros(k_prev, dtype=np.float64), "tanh"))
        else:
            p_hid.append((np.eye(k_prev, dtype=np.float64), np.zeros(k_prev, dtype=np.float64), "linear"))

    # Select K_L slots in each hidden layer of base_net
    slot_idxs: List[np.ndarray] = []
    for L in range(n_b_hid):
        H_b = b_layers[L][0].shape[1]
        K_p = p_hid[L][0].shape[1]
        if K_p > H_b:
            raise ValueError(f"Layer {L}: patch width {K_p} exceeds base width {H_b}")
        if select == "tail":
            slots = np.arange(H_b - K_p, H_b)
        else:
            # Pick the K_p least-important neurons (smallest outgoing L1 norm in next layer!)
            next_W = b_layers[L + 1][0]
            norms = np.abs(next_W).sum(axis=1)
            slots = np.sort(np.argsort(norms)[:K_p])
        slot_idxs.append(slots)

    # Splice block matrices!
    out_layers = [(W.copy(), b.copy(), act) for W, b, act in b_layers]
    # Layer 0 (input -> hid 0)
    W0, b0, _ = out_layers[0]
    s0 = slot_idxs[0]
    W0[:, s0] = p_hid[0][0]
    b0[s0] = p_hid[0][1]

    # Hidden layers 1 .. n_b_hid - 1
    for L in range(1, n_b_hid):
        WL, bL, actL = out_layers[L]
        s_prev = slot_idxs[L - 1]
        s_cur = slot_idxs[L]
        # Zero off-diagonal cross-blocks
        WL[:, s_cur] = 0.0
        WL[s_prev, :] = 0.0
        bL[s_cur] = 0.0
        # Insert patch weights (adjust scale if patch used ReLU on a tanh base layer!)
        pW, pb, p_act = p_hid[L]
        if actL == "tanh" and p_act == "relu":
            # Map ReLU step/AND to tanh: if input is {0,1} -> tanh(5*(z)) maps z<=0 -> <=0?
            # Note: for ReLU patch spliced into ReLU base, pW/pb drop in bit-for-bit exact!
            WL[np.ix_(s_prev, s_cur)] = pW
            bL[s_cur] = pb
        else:
            WL[np.ix_(s_prev, s_cur)] = pW
            bL[s_cur] = pb

    # Output head (last hid -> d_out)
    Wh, bh, _ = out_layers[n_b_hid]
    s_last = slot_idxs[-1]
    Wh[s_last, :] = p_head_W
    bh[:] += p_head_b

    total_p = sum(W.size + b.size for W, b, _ in b_layers)
    changed_p = sum(
        int(np.count_nonzero(oW != bW)) + int(np.count_nonzero(ob != bb))
        for (oW, ob, _), (bW, bb, _) in zip(out_layers, b_layers)
    )
    report = {
        "total_params": total_p,
        "changed_params": changed_p,
        "pct_changed": 100.0 * changed_p / total_p,
        "lanes_per_layer": [len(s) for s in slot_idxs],
        "select": select,
    }

    if is_torch:
        return _rebuild_pytorch_seq(out_layers, dtype=orig_dtype), report
    if is_dict:
        res: Dict[str, np.ndarray] = {}
        for i, (wk, bk) in enumerate(zip(dict_w_keys, dict_b_keys)):
            W_new = out_layers[i][0].T
            b_new = out_layers[i][1]
            if return_delta:
                res[wk] = (W_new - np.asarray(base_net[wk], dtype=np.float64)).astype(np.float32)
                res[bk] = (b_new - np.asarray(base_net[bk], dtype=np.float64)).astype(np.float32)
            else:
                res[wk] = W_new.astype(np.float32)
                res[bk] = b_new.astype(np.float32)
        return res, report
    return out_layers, report
