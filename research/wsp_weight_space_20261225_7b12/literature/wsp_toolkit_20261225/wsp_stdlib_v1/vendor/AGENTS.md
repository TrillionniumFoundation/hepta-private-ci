# Agent setup and usage guide (`wsp-toolkit`)

This guide gives coding agents (Claude Code, Codex, Antigravity, Cursor, and MCP clients) exact instructions for installing and running `wsp-toolkit` (`import wsp_toolkit`). Interactive documentation and paper reference: https://weightspacetools.dev/

## 1. Install

Install the package (Python 3.11+, NumPy + SciPy + `safetensors`):

```bash
pip install "git+https://github.com/Exorust/wsp-toolkit.git#egg=wsp-toolkit[safetensors]"
```

Or from a local checkout:

```bash
pip install -e ".[safetensors]"
```

Or install the reusable agent skill directly:

```bash
npx skills add Exorust/wsp-toolkit
```

Verify the installation:

```bash
wsp --help
python3 -c "import wsp_toolkit as wsp; print(len(wsp.__all__), 'exports')"
```

## 2. Recommended interface: Unix CLI (`wsp`)

Across 222 verified WeightBench runs, the Unix CLI (`wsp`) reached the highest adoption and task pass rate (**92.6%** vs. **71.4%** MCP and **59.0%** Python SDK) with **0/49** runtime guard quarantines. Prefer `wsp` subcommands when working in a shell:

1. `wsp inspect --weights <path>`: scan parameter names, shapes, `config.json`, and `dominant_layer_prefix` without loading full tensors.
2. `wsp forensics --weights <path> --mode {rope,ov_qk,gram,svd}`: static weight forensics.
3. `wsp rank-layers --activations <act.json> --pos-range 1 --neg-range 0 --weights <path>`: rank layers by normalized residual separation and linear SwiGLU contrast.
4. `wsp rank1-steer --weights <path> --activations <act.json> --layer <L> --out <delta.npz>`: background-protected `0.72z` linearized SwiGLU rank-1 `W_up` steering edit.
5. `wsp head-patch --weights <path> --layer <L> --head <H> --target o_proj --scale 0.0 --out <delta.npz>`: per-head attention slice update with zero bleed into sibling heads.
6. `wsp crown-prune --weights <mlp.npz> --input-low 0.0 --input-high 1.0 --lp-margin 0.35 --out <delta.npz>`: sound IBP + CROWN + HiGHS triangle-LP dead-ReLU certification.
7. `wsp migrate-outliers --weights <path> --mode norm_to_mlp --alpha 0.85 --layers ALL --out <delta.npz>`: data-free SmoothQuant scale migration across RMSNorm and MLP projections.
8. `wsp obs-prune --weights <path> --layer <L> --target down_proj --out <delta.npz>`: block-4 Optimal Brain Surgeon 2:4 structured pruning.
9. `wsp check-patch --delta <delta.npz> --weights <path>`: mandatory pre-flight verification before applying or submitting any delta.

## 3. MCP server setup (`wsp-mcp`)

To expose all nine tools over stdio JSON-RPC 2.0 with zero manual environment setup (`uvx` caches and runs `wsp-mcp` automatically):

```bash
# Claude Code
claude mcp add wsp -- uvx --from "git+https://github.com/Exorust/wsp-toolkit.git" wsp-mcp

# Codex
codex mcp add wsp -- uvx --from "git+https://github.com/Exorust/wsp-toolkit.git" wsp-mcp
```

Or add this block to `.mcp.json`, `~/.claude.json`, or `.cursor/mcp.json`:

```json
{
  "mcpServers": {
    "wsp": {
      "command": "uvx",
      "args": ["--from", "git+https://github.com/Exorust/wsp-toolkit.git", "wsp-mcp"]
    }
  }
}
```

## 4. Closed-form operating rules

- **Zero gradient steps or hidden forward passes.** `wsp_toolkit` computes edits strictly from checkpoint arrays and pre-recorded probe outputs. Do not call `torch.load` on untrusted checkpoints or execute unlogged forward passes.
- **Inspect unfamiliar checkpoints first.** Run `wsp inspect --weights <path>` before editing so auxiliary heads (such as `mtp.layers.0` on Qwen3.5) are not confused with backbone decoder layers.
- **Pass `--target-text` on token or loop-repair tasks.** Verify token-level separation against the target string instead of generic norm heuristics.
- **Always validate generated patches.** Run `wsp check-patch --delta <delta.npz> --weights <path>` (or `wsp.inspect_delta_patch(...)`) before finalizing any patch.
