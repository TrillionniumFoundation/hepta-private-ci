"""Unix CLI surface (`wsp`) for wsp_toolkit.

Exposes the exact same audited file-backed operations as the MCP server via
discoverable subcommands (`wsp --help`, `wsp <cmd> --help`) with compact JSON
stdout and file-backed `.npz` / `.safetensors` / `wb.py -o` JSON I/O.
"""
from __future__ import annotations

import argparse
import json
import sys
from typing import Sequence

from .tool_ops import (
    tool_attention_head_patch,
    tool_check_patch,
    tool_crown_dead_prune,
    tool_inspect_weights,
    tool_migrate_outliers,
    tool_obs_prune,
    tool_rank1_residual_steer,
    tool_rank_layers,
    tool_static_forensics,
)


def _parse_int_list(raw: str | None) -> list[int] | None:
    if not raw or raw.strip().upper() == "ALL":
        return None
    return [int(x.strip()) for x in raw.split(",") if x.strip()]


def _parse_float_list(raw: str | None) -> list[float] | None:
    if not raw:
        return None
    return [float(x.strip()) for x in raw.split(",") if x.strip()]


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="wsp",
        description="Audit-safe Weight-Space Programming compiler CLI (file-backed, compact JSON output).",
    )
    sub = p.add_subparsers(dest="cmd", required=True)

    # 1. inspect
    s = sub.add_parser("inspect", help="List parameter names, shapes, dtypes, and config summary.")
    s.add_argument("--weights", required=True, help="Checkpoint file (.npz/.safetensors) or model directory.")
    s.add_argument("--filter", default=None, help="Optional substring filter on parameter names.")
    s.add_argument("--limit", type=int, default=64, help="Max tensor entries to return.")

    # 2. forensics
    s = sub.add_parser("forensics", help="Rotation- and permutation-invariant static weight forensics.")
    s.add_argument("--weights", required=True, help="Checkpoint path.")
    s.add_argument("--mode", required=True, choices=["rope", "ov_qk", "gram", "svd"], help="Forensics analysis mode.")
    s.add_argument("--param", default=None, help="Parameter name (for gram/svd modes).")
    s.add_argument("--delta", default=None, help="Optional delta .npz path (for svd mode).")
    s.add_argument("--max-delta", type=int, default=16, help="Max RoPE lag delta.")
    s.add_argument("--base", type=float, default=10000.0, help="RoPE theta base.")
    s.add_argument("--rope-delta", type=float, default=0.0, help="Lag for OV/QK composition.")
    s.add_argument("--head-dim", type=int, default=None, help="Optional head dimension override for 2-D Q/K weights.")
    s.add_argument("--top-k", type=int, default=10, help="Number of top entries to return.")

    # 3. rank-layers
    s = sub.add_parser("rank-layers", help="Rank probed layers by residual separation and linear SwiGLU contrast.")
    s.add_argument("--activations", default=None, help="Combined `wb.py probe activations -o act.json` file (split by --pos-range/--neg-range).")
    s.add_argument("--pos-range", type=int, default=1, help="Range index for positive/failing spans in --activations.")
    s.add_argument("--neg-range", type=int, default=0, help="Range index for negative/clean spans in --activations.")
    s.add_argument("--pos", default=None, help="Separate positive/failing states (.npz or `wb.py -o` JSON).")
    s.add_argument("--neg", default=None, help="Separate negative/clean states (.npz or `wb.py -o` JSON).")
    s.add_argument("--bg", default=None, help="Optional background states (.npz or JSON).")
    s.add_argument("--weights", default=None, help="Optional checkpoint path for linear SwiGLU contrast.")
    s.add_argument("--zero-centered-norm", action="store_true", help="Use (1 + w) RMSNorm scaling.")

    # 4. rank1-steer
    s = sub.add_parser("rank1-steer", help="Compute background-protected rank-1 residual-reading MLP edit (W_up).")
    s.add_argument("--weights", required=True, help="Checkpoint path.")
    s.add_argument("--activations", default=None, help="Combined `wb.py probe activations -o act.json` file (split by --pos-range/--neg-range).")
    s.add_argument("--pos-range", type=int, default=1, help="Range index for positive/failing spans in --activations.")
    s.add_argument("--neg-range", type=int, default=0, help="Range index for negative/clean spans in --activations.")
    s.add_argument("--pos", default=None, help="Separate positive/failing residual states (.npz/.npy/`wb.py -o` JSON).")
    s.add_argument("--neg", default=None, help="Separate negative/clean residual states (.npz/.npy/`wb.py -o` JSON).")
    s.add_argument("--bg", default=None, help="Optional background states (.npz/.npy/`wb.py -o` JSON).")
    s.add_argument("--layer", type=int, required=True, help="Target Transformer layer index.")
    s.add_argument("--target-token-id", type=int, default=None, help="Optional target token ID from lm_head/embed_tokens.")
    s.add_argument("--target-text", default=None, help="Optional single-token string resolved via nearby tokenizer.json.")
    s.add_argument("--target-dir", default=None, help="Optional target direction .npy/.npz file.")
    s.add_argument("--alpha", type=float, default=0.90, help="Steering magnitude multiplier.")
    s.add_argument("--zero-centered-norm", action="store_true", help="Use (1 + w) RMSNorm scaling.")
    s.add_argument("--out", required=True, help="Output delta .npz path.")
    s.add_argument("--factors-out", default=None, help="Optional output .npz path for rank-1 factors (u, v).")
    s.add_argument("--factors-json", default=None, help="Optional output JSON path with {param: {U: [[...]], V: [[...]]}} for preview probes.")

    # 5. head-patch
    s = sub.add_parser("head-patch", help="Patch selected attention head slices and save delta .npz.")
    s.add_argument("--weights", required=True, help="Checkpoint path.")
    s.add_argument("--param", required=True, help="Attention projection parameter name.")
    s.add_argument("--heads", required=True, help="Comma-separated head indices (e.g., 0,3,5).")
    s.add_argument("--n-heads", type=int, required=True, help="Total heads in this projection.")
    s.add_argument("--head-dim", type=int, required=True, help="Dimension per head.")
    s.add_argument("--scales", default=None, help="Comma-separated multiplicative scale factors per head (default 0=ablate).")
    s.add_argument("--mode", choices=["o_proj", "qkv_proj"], default="o_proj", help="Slice axis convention.")
    s.add_argument("--merge", action="store_true", help="Merge into existing --out .npz if present.")
    s.add_argument("--out", required=True, help="Output delta .npz path.")

    # 6. crown-prune
    s = sub.add_parser("crown-prune", help="Certify dead ReLU neurons via IBP+CROWN(+LP) and write pruning delta.")
    s.add_argument("--weights", required=True, help="Sequential ReLU MLP .npz path.")
    s.add_argument("--input-low", type=float, default=0.0, help="Uniform input box lower bound.")
    s.add_argument("--input-high", type=float, default=1.0, help="Uniform input box upper bound.")
    s.add_argument("--no-lp", action="store_true", help="Disable triangle LP tightening.")
    s.add_argument("--tol", type=float, default=-1e-9, help="Strict deadness tolerance.")
    s.add_argument("--out", required=True, help="Output delta .npz path.")

    # 7. migrate-outliers
    s = sub.add_parser("migrate-outliers", help="Data-free analytical SmoothQuant outlier scale migration.")
    s.add_argument("--weights", required=True, help="Checkpoint path.")
    s.add_argument("--mode", required=True, choices=["norm_to_mlp", "up_to_down"], help="Migration boundary.")
    s.add_argument("--alpha", type=float, default=0.85, help="SmoothQuant migration exponent.")
    s.add_argument("--outlier-threshold", type=float, default=1.3, help="Minimum raw scale ratio to shrink.")
    s.add_argument("--allow-amplify", action="store_true", help="Disable only_shrink_outliers clamp.")
    s.add_argument("--standard-norm", action="store_true", help="Use standard RMSNorm w instead of (1 + w).")
    s.add_argument("--layers", default="ALL", help="Comma-separated layer indices or ALL.")
    s.add_argument("--out", required=True, help="Output delta .npz path.")

    # 8. obs-prune
    s = sub.add_parser("obs-prune", help="Data-free analytical covariance + block-4 OBS 2:4 pruning.")
    s.add_argument("--weights", required=True, help="Checkpoint path.")
    s.add_argument("--params", required=True, help="Comma-separated parameter names to prune.")
    s.add_argument("--ridge-frac", type=float, default=1e-4, help="Covariance ridge damping fraction.")
    s.add_argument("--standard-norm", action="store_true", help="Use standard RMSNorm w instead of (1 + w).")
    s.add_argument("--out", required=True, help="Output delta .npz path.")

    # 9. check-patch
    s = sub.add_parser("check-patch", help="Run static pre-flight verification on a candidate delta .npz.")
    s.add_argument("--delta", required=True, help="Candidate delta .npz path.")
    s.add_argument("--weights", default=None, help="Optional base checkpoint path for shape/L0/norm checks.")
    s.add_argument("--max-l0", type=float, default=None, help="Optional max L0 fraction budget.")
    s.add_argument("--max-rank", type=int, default=None, help="Optional max numerical rank budget.")

    return p


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.cmd == "inspect":
            res = tool_inspect_weights(args.weights, contains=args.filter, limit=args.limit)
        elif args.cmd == "forensics":
            res = tool_static_forensics(
                args.weights,
                mode=args.mode,
                param=args.param,
                delta_path=args.delta,
                max_delta=args.max_delta,
                base=args.base,
                rope_delta=args.rope_delta,
                head_dim=args.head_dim,
                top_k=args.top_k,
            )
        elif args.cmd == "rank-layers":
            res = tool_rank_layers(
                pos_path=args.pos,
                neg_path=args.neg,
                bg_path=args.bg,
                activations_path=args.activations,
                pos_range=args.pos_range,
                neg_range=args.neg_range,
                weights_path=args.weights,
                zero_centered_norm=args.zero_centered_norm,
            )
        elif args.cmd == "rank1-steer":
            res = tool_rank1_residual_steer(
                weights_path=args.weights,
                layer=args.layer,
                out_path=args.out,
                pos_path=args.pos,
                neg_path=args.neg,
                activations_path=args.activations,
                pos_range=args.pos_range,
                neg_range=args.neg_range,
                bg_path=args.bg,
                target_token_id=args.target_token_id,
                target_text=args.target_text,
                target_dir_path=args.target_dir,
                alpha=args.alpha,
                zero_centered_norm=args.zero_centered_norm,
                factors_out_path=args.factors_out,
                factors_json_path=args.factors_json,
            )
        elif args.cmd == "head-patch":
            res = tool_attention_head_patch(
                args.weights,
                param=args.param,
                heads=_parse_int_list(args.heads) or [],
                n_heads=args.n_heads,
                head_dim=args.head_dim,
                out_path=args.out,
                scale_factors=_parse_float_list(args.scales),
                mode=args.mode,
                merge_existing=args.merge,
            )
        elif args.cmd == "crown-prune":
            res = tool_crown_dead_prune(
                args.weights,
                out_path=args.out,
                input_low=args.input_low,
                input_high=args.input_high,
                use_lp=not args.no_lp,
                tol=args.tol,
            )
        elif args.cmd == "migrate-outliers":
            res = tool_migrate_outliers(
                args.weights,
                mode=args.mode,
                out_path=args.out,
                alpha=args.alpha,
                outlier_threshold=args.outlier_threshold,
                only_shrink_outliers=not args.allow_amplify,
                zero_centered_norm=not args.standard_norm,
                layers=_parse_int_list(args.layers),
            )
        elif args.cmd == "obs-prune":
            params = [x.strip() for x in args.params.split(",") if x.strip()]
            res = tool_obs_prune(
                args.weights,
                params=params,
                out_path=args.out,
                ridge_frac=args.ridge_frac,
                zero_centered_norm=not args.standard_norm,
            )
        elif args.cmd == "check-patch":
            res = tool_check_patch(
                args.delta,
                weights_path=args.weights,
                max_l0=args.max_l0,
                max_rank=args.max_rank,
            )
        else:
            raise ValueError(f"Unknown command: {args.cmd}")
        print(json.dumps(res, indent=2))
        return 0
    except Exception as exc:
        print(json.dumps({"error": type(exc).__name__, "message": str(exc)}), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
