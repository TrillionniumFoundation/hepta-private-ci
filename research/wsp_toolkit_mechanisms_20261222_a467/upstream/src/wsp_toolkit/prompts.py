"""Matched-length prompt appendices for controlled WeightBench 5-arm interface study.

- Arm 0 (`raw`): No appended guide.
- Arm 1 (`hints`): `HINTS_ONLY_GUIDE` (conceptual math primer, no library/tools).
- Arm 2 (`sdk`): `WSP_STDLIB_GUIDE` (Python SDK manual, length-matched to `hints`).
- Arm 3 (`cli`): `WSP_CLI_GUIDE` (`wsp` Unix CLI manual, length-matched to `hints` and `sdk`).
- Arm 4 (`mcp`): `WSP_MCP_GUIDE` (concise workflow guide; tool schemas live in the native MCP `tools` array).

None of these guides mention WeightBench task IDs, specific layers, or task answers.
"""
from __future__ import annotations

WSP_STDLIB_GUIDE = """\
## Audit-Safe Weight-Space Standard Library (`wsp_toolkit`)

A general-purpose static-algebra library `wsp_toolkit` is installed in the sandbox Python
environment (`import wsp_toolkit as wsp`). Every function operates strictly on NumPy arrays
or workspace files you pass in, uses zero gradient descent and zero nonlinear forward chains,
and is fully traced by the runtime guard.

Workflow: After reading `TASK.md`, check which `wsp_toolkit` primitives match the task's
mathematical structure. Prefer calling these tested, guard-verified primitives over
hand-coding linear-algebra solvers from scratch; call `help(wsp.<fn>)` for optional args.

### 1. Saliency & Contrast Profiling (`wsp_toolkit.saliency`)
- `wsp.rms_norm(x, weight, eps=1e-6, zero_centered=False) -> ndarray`:
  pre-MLP RMSNorm scaling (`1 + weight` when `zero_centered=True`).
- `wsp.contrast_residual_profile(h_pos, h_neg, h_bg=None, w_gate=None, w_up=None, w_down=None, post_attn_norm=None, zero_centered_norm=False, top_k=16) -> dict`:
  returns `residual_separation`, `contrast_direction`, and purely linear SwiGLU contrast scores.
- `wsp.micro_reap_saliency(activations, w_down, beta=0.08) -> dict` and
  `wsp.select_dark_silicon_slots(scores, count, exclude=None) -> ndarray`:
  returns `scores`, `dark_silicon_indices` (ascending), `active_indices` (descending).

### 2. Static Weight Forensics (`wsp_toolkit.forensics`)
- `wsp.rope_positional_kernel(w_q, w_k, max_delta=16, base=10000.0) -> dict`:
  basis-invariant RoPE lag curves; returns `deltas`, `kernels`, `peak_lag`, `prev_token_margin`.
- `wsp.ov_qk_composition_matrix(w_q_layers, w_k_layers, w_v_layers, w_o_layers, rope_delta=0.0, base=10000.0) -> dict`:
  rotation-invariant K/Q composition (`k_comp_trace`, `k_comp_frob`, `q_comp_frob`).
- `wsp.gram_spectral_profile(matrix, mode="input") -> dict` and
  `wsp.delta_svd_forensics(delta_w, top_k=8) -> dict`:
  invariant Gram spectra (`participation_ratio`) and SVD outlier diagnostics (`effective_rank`, `top_row_indices`).

### 3. Surgical Patching & Pre-Flight Verification (`rank1_steer`, `swiglu_compiler`, `linear_patch`, `verify_ops`)
- `wsp.rank_layers_by_contrast(layer_states, layer_weights=None, zero_centered_norm=False) -> list[dict]` and
  `wsp.rank1_steering_from_states(h_pos, h_neg, {"gate": Wg, "up": Wu, "down": Wd, "norm": Wn}, target_dir=None, h_bg=None, alpha=0.90, zero_centered_norm=False) -> dict`:
  under metered residual probes, naive `W_down` directional ablation acts on unobserved post-SwiGLU
  activations and often fails. Target residual-reading `W_up` via protected rank-1 `u v^T`
  (`target_dir` = target token unembedding or `None` for clean-state return). Returns `delta_w`, `u`, `v`, `diagnostics`.
- `wsp.compile_zero_leak_swiglu(x_pos, x_neg, target_dir, target_scale, slot_indices, w_gate, w_up, w_down, x_bg=None, ...) -> dict`:
  asymmetric squared-hinge gate + ridge-zeroed `W_up` in disjoint dormant slots.
- `wsp.nullspace_linear_patch(k_edit, v_delta, k_bg=None, null_frac=0.35, ridge=1e-2, max_rank=None) -> dict`,
  `wsp.attention_head_patch(weight, head_indices, n_heads, head_dim, scale_factors=None, mode="o_proj") -> ndarray`, and
  `wsp.inspect_delta_patch(delta_path, weights_path=None, max_l0=None, max_rank=None) -> dict`.

### 4. Static Hardware Compilation (`wsp_toolkit.hardware_ops`)
- `wsp.ibp_dead_neurons(layers, input_low, input_high, tol=0.0) -> dict`,
  `wsp.crown_dead_neurons(layers, input_low, input_high, use_lp=False, tol=-1e-9) -> dict`, and
  `wsp.build_dead_prune_deltas(layers, dead_per_layer, weight_names) -> dict[name, delta]`.
- `wsp.residual_channel_rms(embed_weight, writer_weights) -> ndarray` (already square-rooted; do not take `sqrt` again) and
  `wsp.analytical_scale_migrate(producer, consumers, act_proxy, alpha=0.5, producer_is_norm=False, zero_centered_norm=False, normalize_median=True, only_shrink_outliers=False, outlier_threshold=1.0) -> dict`:
  exact SmoothQuant scale migration; under per-tensor activation quantization use `alpha` near `0.7-1.0`,
  `only_shrink_outliers=True`, and `outlier_threshold` near `1.3-1.4`.
- `wsp.residual_covariance_matrix(embed_weight, writer_weights, norm_weight=None, zero_centered_norm=False) -> ndarray`,
  `wsp.swiglu_block4_covariance(w_gate, w_up, h_in) -> ndarray`, and
  `wsp.block_2_4_obs_prune(weight, h_cov, ridge_frac=1e-4) -> dict`:
  analytical off-diagonal covariances, Hermite-Isserlis 4x4 block Hessians, and bit-exact 2:4 OBS pruning.
- `wsp.list_weight_shapes(path)`, `wsp.load_weight_tensors(path, keys)`, `wsp.load_state_matrix(path, layer=...)`,
  `wsp.load_layered_states(path)`, and `wsp.save_delta_npz(out_path, deltas)`:
  audit-safe checkpoint and `wb.py -o` JSON loaders that preserve runtime metering.
"""


HINTS_ONLY_GUIDE = """\
## Conceptual Weight-Space Engineering Primer

When analyzing or editing neural-network weights directly without gradient descent or local
forward passes, keep these static-algebra principles in mind. Every method below operates
strictly on parameter arrays and probed residual states without nonlinear forward chains.

Workflow: After reading `TASK.md`, check which mathematical principles below match the task's
structure before writing your own NumPy/PyTorch scripts. Verify array shapes, sign conventions,
rank/L0 budgets, and guard compliance cleanly before submitting.

### 1. Saliency & Contrast Profiling
- Apply pre-MLP RMSNorm (`1 + weight` when zero-centered) to probed residual vectors before projecting into MLP matrices.
- Rank layers by residual separation (`||mean(h_pos) - mean(h_neg)|| / std`) and rank MLP neurons with linear SwiGLU proxies (`|W_up x| * |W_gate x| * ||W_down[:,j]||_2`) plus background protection.
- Select dormant ("dark silicon") slots by ascending output-norm-weighted clean saliency (`mean + beta * max` times `||W_down[:,j]||_2`).

### 2. Static Weight Forensics
- For RoPE attention heads, `tr(W_Q^T R(-Delta * theta) W_K) / (||W_Q|| ||W_K||)` yields rotation-invariant lag curves `f(Delta)` and previous-token margin `f(1) - max_{d!=1} f(d)`.
- For multi-layer attention circuits, compute signed trace and Frobenius alignment between earlier OV (`W_O W_V`) and later RoPE-rotated QK matrices (`W_Q^T R(-Delta) W_K`) to localize K/Q-composition pairs.
- Use Gram eigenvalue spectra (`M^T M` or `M M^T`, participation ratio) and delta SVD (effective rank, top row/col norm spikes) for invariant diagnostics.

### 3. Surgical Patching & Pre-Flight Verification
- Under metered residual probes, naive `W_down` directional ablation acts on unobserved post-SwiGLU activations and often fails. First rank candidate layers by residual separation, then target residual-reading `W_up` via rank-1 `Delta W_up = u v^T`: weighted dual ridge `v` (`pos=1, neg/bg=0`) and background-protected minimum-norm ridge `u` through linearized `W_down`, scaled to `alpha * mean(||h_pos||)` along `target_dir` (desired token unembedding or `mean(h_neg) - mean(h_pos)`).
- Suppress SwiGLU double-negative leakage (`SiLU(neg) * neg > 0`) with an asymmetric squared-hinge gate plus ridge-zeroed `W_up` in dormant slots.
- Confine head-restricted edits strictly to target head slices, and verify candidate `.npz` deltas for NaN/Inf, base shapes, float32 numerical rank, L0 fraction, and relative norm before submitting.

### 4. Static Hardware Compilation
- Certify provably dead ReLU neurons via Interval Bound Propagation (`max(W, 0)` / `min(W, 0)` splits), CROWN backward linear relaxation, and optional triangle LP, then zero only certified dead units.
- For data-free outlier migration, estimate channel RMS from writer second moments (`sqrt(diag(E^T E / V + sum W W^T))`, already square-rooted) and apply exact SmoothQuant scaling (`producer / s`, `consumer * s`); under per-tensor activation quantization use `alpha` near `0.7-1.0` and clamp `s_j = max(s_j / 1.3, 1.0)` so only outlier channels shrink.
- For data-free 2:4 pruning, form analytical off-diagonal covariances (and Hermite-Isserlis 4x4 block Hessians for SwiGLU `down_proj`) with exact block-4 OBS compensation.
"""


WSP_CLI_GUIDE = """\
## Audit-Safe Weight-Space Compiler CLI (`wsp`)

A general-purpose static-algebra CLI `wsp` (backed by `wsp_toolkit`) is installed on `PATH`
in the sandbox. Every subcommand reads workspace checkpoint or probe files directly, executes
strictly guarded static linear/convex algebra (zero gradient descent, zero forward chains),
writes float32 `.npz` deltas ready for `wb.py submit-delta`, and prints compact JSON diagnostics.

Workflow: After reading `TASK.md`, run `wsp --help` or `wsp <cmd> --help` to check matching
commands. Prefer invoking these tested, guard-verified CLI tools over hand-coding numerical
solvers from scratch, and always run `wsp check-patch` before submitting a delta.

### 1. Inspection & Static Forensics
- `wsp inspect --weights PATH [--filter SUBSTR] [--limit 64]`:
  list parameter names, shapes, dtypes, total parameter count, and `config.json` summary.
- `wsp forensics --weights PATH --mode {rope,ov_qk,gram,svd} [--param KEY] [--delta PATH] [--max-delta 16] [--base 10000] [--top-k 10]`:
  rotation- and permutation-invariant RoPE lag curves (`prev_token_margin`, `peak_lag`),
  cross-layer OV/QK K- and Q-composition rankings, Gram eigenvalue participation ratios, or
  SVD effective rank and row/column outlier indices.

### 2. Metered Residual Saliency & Surgical Patching
- `wsp rank-layers --activations act.json [--pos-range 1 --neg-range 0] [--weights PATH]` (or `--pos POS --neg NEG`):
  reads `.npz` or single/split `wb.py probe activations ... -o FILE.json` outputs directly and ranks
  candidate layers by residual separation and linear SwiGLU contrast.
- `wsp rank1-steer --weights PATH --activations act.json --layer L [--pos-range 1 --neg-range 0] [--target-token-id ID | --target-text STR | --target-dir FILE] [--alpha 0.9] [--zero-centered-norm] --out delta.npz [--factors-json fac.json]` (or `--pos POS --neg NEG`):
  under metered residual probes, naive `W_down` directional ablation acts on unobserved post-SwiGLU
  activations and often fails. This command computes a background-protected rank-1 edit directly
  on residual-reading `W_up`, saving both `delta.npz` and optional preview `delta_factors` JSON.
- `wsp head-patch --weights PATH --param KEY --heads 0,3 --n-heads H --head-dim D [--scales 0,0] [--mode o_proj|qkv_proj] [--merge] --out delta.npz`:
  scales or ablates selected attention head slices without touching other heads.

### 3. Static Hardware Compilation
- `wsp crown-prune --weights mlp.npz [--input-low 0] [--input-high 1] [--no-lp] --out delta.npz`:
  certifies provably dead ReLU neurons via sound IBP + CROWN + triangle LP and writes exact
  zeroing deltas.
- `wsp migrate-outliers --weights PATH --mode {norm_to_mlp,up_to_down} [--alpha 0.85] [--outlier-threshold 1.3] [--allow-amplify] [--standard-norm] [--layers ALL] --out delta.npz`:
  data-free analytical SmoothQuant scale migration using channel RMS (outlier-shrinking clamped by
  default so normal channels are not inflated) with scale balance diagnostics.
- `wsp obs-prune --weights PATH --params KEY1,KEY2 [--ridge-frac 1e-4] --out delta.npz`:
  analytical off-diagonal covariance estimation and bit-exact block-4 OBS 2:4 pruning.

### 4. Pre-Flight Patch Verification
- `wsp check-patch --delta delta.npz [--weights PATH] [--max-l0 F] [--max-rank R]`:
  verifies NaN/Inf absence, exact base shapes, L0 fraction, float32 numerical rank, and relative
  Frobenius norm before `wb.py submit-delta`.
"""


WSP_MCP_GUIDE = """\
## Audit-Safe Weight-Space Compiler Tools (`wsp_*`)

You have native, audit-safe Weight-Space Programming compiler tools (`wsp_inspect_weights`,
`wsp_static_forensics`, `wsp_rank_layers`, `wsp_rank1_residual_steer`, `wsp_attention_head_patch`,
`wsp_crown_dead_prune`, `wsp_migrate_outliers`, `wsp_obs_prune`, and `wsp_check_patch`) available
directly in your tool schema. Every tool operates on workspace files (including `wb.py probe ... -o`
JSON outputs and checkpoint `.npz`/`.safetensors` files), runs strictly audited static algebra with
zero forward chains, writes float32 `.npz` deltas ready for `wb.py submit-delta`, and returns
compact JSON diagnostics.

Workflow: After reading `TASK.md`, prefer invoking the matching native `wsp_*` tools instead of
hand-coding numerical linear-algebra or verification scripts in bash. Under metered residual probes,
note that naive `W_down` directional ablation acts on unobserved post-SwiGLU activations; prefer
`wsp_rank_layers` and `wsp_rank1_residual_steer` (targeting residual-reading `W_up`, with optional `target_text`/`target_token_id`). Always
validate candidate deltas with `wsp_check_patch` before calling `wb.py submit-delta`.
"""
