"""Zero-dependency JSON-RPC 2.0 stdio MCP server exposing wsp_toolkit primitives.

Uses strictly Python standard library I/O (no httpx, requests, or third-party
MCP packages) so it runs natively inside WeightBench's `bubblewrap` sandbox
under `agent_guard` with zero blocked imports, zero forward chains, and full
trace reporting on exit.
"""
from __future__ import annotations

import json
import sys
from typing import Any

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

SERVER_INFO = {"name": "wsp_toolkit", "version": "0.2.0"}
PROTOCOL_VERSION = "2024-11-05"

TOOLS: list[dict[str, Any]] = [
    {
        "name": "wsp_inspect_weights",
        "description": "Inspect checkpoint parameter names, shapes, dtypes, and config.json without loading full weights.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "weights_path": {"type": "string", "description": "Path to .npz, .safetensors, or model directory."},
                "contains": {"type": "string", "description": "Optional substring filter on parameter names."},
                "limit": {"type": "integer", "default": 64},
            },
            "required": ["weights_path"],
        },
    },
    {
        "name": "wsp_static_forensics",
        "description": "Run rotation/permutation-invariant static forensics: RoPE lag curves ('rope'), cross-layer OV/QK composition ('ov_qk'), Gram spectrum ('gram'), or SVD outliers ('svd').",
        "inputSchema": {
            "type": "object",
            "properties": {
                "weights_path": {"type": "string"},
                "mode": {"type": "string", "enum": ["rope", "ov_qk", "gram", "svd"]},
                "param": {"type": "string", "description": "Parameter name for gram/svd modes."},
                "delta_path": {"type": "string", "description": "Optional delta .npz for svd mode."},
                "max_delta": {"type": "integer", "default": 16},
                "base": {"type": "number", "default": 10000.0},
                "rope_delta": {"type": "number", "default": 0.0},
                "head_dim": {"type": "integer"},
                "top_k": {"type": "integer", "default": 10},
            },
            "required": ["weights_path", "mode"],
        },
    },
    {
        "name": "wsp_rank_layers",
        "description": "Rank probed Transformer layers by residual separation and linear SwiGLU contrast from either a single combined `wb.py -o` JSON (`activations_path` + `pos_range`/`neg_range`) or separate `pos_path`/`neg_path` files.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "activations_path": {"type": "string", "description": "Single combined `wb.py probe activations -o act.json` file."},
                "pos_range": {"type": "integer", "default": 1},
                "neg_range": {"type": "integer", "default": 0},
                "pos_path": {"type": "string", "description": "Optional separate positive/failing states (.npz or JSON)."},
                "neg_path": {"type": "string", "description": "Optional separate negative/clean states (.npz or JSON)."},
                "bg_path": {"type": "string", "description": "Optional background states."},
                "weights_path": {"type": "string", "description": "Optional checkpoint for linear SwiGLU contrast."},
                "zero_centered_norm": {"type": "boolean", "default": False},
            },
            "required": [],
        },
    },
    {
        "name": "wsp_rank1_residual_steer",
        "description": "Synthesize a background-protected rank-1 residual-reading MLP edit (targeting W_up rather than unobserved W_down) from either a single combined `wb.py -o` JSON (`activations_path` + `pos_range`/`neg_range`) or separate `pos_path`/`neg_path` files. Writes float32 delta .npz and optional preview `factors_json_path`.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "weights_path": {"type": "string"},
                "layer": {"type": "integer", "description": "Target Transformer layer index."},
                "out_path": {"type": "string", "description": "Output delta .npz path."},
                "activations_path": {"type": "string", "description": "Single combined `wb.py probe activations -o act.json` file."},
                "pos_range": {"type": "integer", "default": 1},
                "neg_range": {"type": "integer", "default": 0},
                "pos_path": {"type": "string", "description": "Optional separate positive/failing states (.npz/.npy/JSON)."},
                "neg_path": {"type": "string", "description": "Optional separate negative/clean states (.npz/.npy/JSON)."},
                "bg_path": {"type": "string"},
                "target_token_id": {"type": "integer", "description": "Optional token ID in lm_head/embed_tokens to steer toward."},
                "target_text": {"type": "string", "description": "Optional single-token string resolved via nearby tokenizer.json when target_token_id is omitted."},
                "target_dir_path": {"type": "string", "description": "Optional .npy/.npz file containing a d-dim target direction."},
                "alpha": {"type": "number", "default": 0.9},
                "zero_centered_norm": {"type": "boolean", "default": False},
                "factors_out_path": {"type": "string", "description": "Optional .npz path to save rank-1 factors u, v."},
                "factors_json_path": {"type": "string", "description": "Optional JSON path writing {param: {U: [[...]], V: [[...]]}} for preview probes."},
            },
            "required": ["weights_path", "layer", "out_path"],
        },
    },
    {
        "name": "wsp_attention_head_patch",
        "description": "Scale or ablate selected attention head slices in o_proj or qkv_proj and write a float32 delta .npz.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "weights_path": {"type": "string"},
                "param": {"type": "string"},
                "heads": {"type": "array", "items": {"type": "integer"}},
                "n_heads": {"type": "integer"},
                "head_dim": {"type": "integer"},
                "out_path": {"type": "string"},
                "scale_factors": {"type": "array", "items": {"type": "number"}},
                "mode": {"type": "string", "enum": ["o_proj", "qkv_proj"], "default": "o_proj"},
                "merge_existing": {"type": "boolean", "default": False},
            },
            "required": ["weights_path", "param", "heads", "n_heads", "head_dim", "out_path"],
        },
    },
    {
        "name": "wsp_crown_dead_prune",
        "description": "Certify provably dead ReLU neurons via sound IBP + CROWN (+ optional triangle LP) and write exact zeroing delta .npz.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "weights_path": {"type": "string"},
                "out_path": {"type": "string"},
                "input_low": {"type": "number", "default": 0.0},
                "input_high": {"type": "number", "default": 1.0},
                "use_lp": {"type": "boolean", "default": True},
                "tol": {"type": "number", "default": -1e-9},
            },
            "required": ["weights_path", "out_path"],
        },
    },
    {
        "name": "wsp_migrate_outliers",
        "description": "Perform data-free analytical SmoothQuant scale migration ('norm_to_mlp' or 'up_to_down') and write float32 delta .npz with scale diagnostics.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "weights_path": {"type": "string"},
                "mode": {"type": "string", "enum": ["norm_to_mlp", "up_to_down"]},
                "out_path": {"type": "string"},
                "alpha": {"type": "number", "default": 0.85},
                "outlier_threshold": {"type": "number", "default": 1.3},
                "only_shrink_outliers": {"type": "boolean", "default": True},
                "zero_centered_norm": {"type": "boolean", "default": True},
                "layers": {"type": "array", "items": {"type": "integer"}},
            },
            "required": ["weights_path", "mode", "out_path"],
        },
    },
    {
        "name": "wsp_obs_prune",
        "description": "Perform data-free analytical covariance estimation + bit-exact block-4 OBS 2:4 pruning and save delta .npz.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "weights_path": {"type": "string"},
                "params": {"type": "array", "items": {"type": "string"}},
                "out_path": {"type": "string"},
                "ridge_frac": {"type": "number", "default": 1e-4},
                "zero_centered_norm": {"type": "boolean", "default": True},
            },
            "required": ["weights_path", "params", "out_path"],
        },
    },
    {
        "name": "wsp_check_patch",
        "description": "Run static pre-flight verification on a candidate delta .npz (NaN/Inf, shapes, L0 sparsity, float32 numerical rank, relative norm shift).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "delta_path": {"type": "string"},
                "weights_path": {"type": "string"},
                "max_l0": {"type": "number"},
                "max_rank": {"type": "integer"},
            },
            "required": ["delta_path"],
        },
    },
]

_DISPATCH = {
    "wsp_inspect_weights": tool_inspect_weights,
    "wsp_static_forensics": tool_static_forensics,
    "wsp_rank_layers": tool_rank_layers,
    "wsp_rank1_residual_steer": tool_rank1_residual_steer,
    "wsp_attention_head_patch": tool_attention_head_patch,
    "wsp_crown_dead_prune": tool_crown_dead_prune,
    "wsp_migrate_outliers": tool_migrate_outliers,
    "wsp_obs_prune": tool_obs_prune,
    "wsp_check_patch": tool_check_patch,
}


def _send(msg: dict[str, Any]) -> None:
    sys.stdout.write(json.dumps(msg, separators=(",", ":")) + "\n")
    sys.stdout.flush()


def handle_request(req: dict[str, Any]) -> dict[str, Any] | None:
    """Process one JSON-RPC 2.0 request and return a response dict (or None for notifications)."""
    method = req.get("method")
    req_id = req.get("id")
    params = req.get("params") or {}

    if method == "notifications/initialized" or req_id is None:
        return None

    if method == "initialize":
        client_ver = params.get("protocolVersion") or PROTOCOL_VERSION
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": client_ver,
                "capabilities": {"tools": {}},
                "serverInfo": SERVER_INFO,
            },
        }

    if method == "ping":
        return {"jsonrpc": "2.0", "id": req_id, "result": {}}

    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS}}

    if method == "tools/call":
        name = params.get("name")
        args = params.get("arguments") or {}
        fn = _DISPATCH.get(name)
        if fn is None:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [{"type": "text", "text": json.dumps({"error": "UnknownTool", "name": name})}],
                    "isError": True,
                },
            }
        try:
            out = fn(**args)
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [{"type": "text", "text": json.dumps(out, indent=2)}],
                    "isError": False,
                },
            }
        except Exception as exc:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [{"type": "text", "text": json.dumps({"error": type(exc).__name__, "message": str(exc)})}],
                    "isError": True,
                },
            }

    return {
        "jsonrpc": "2.0",
        "id": req_id,
        "error": {"code": -32601, "message": f"Method not found: {method}"},
    }


def serve_stdio() -> None:
    """Run newline-delimited JSON-RPC 2.0 MCP loop on stdin/stdout."""
    for raw in sys.stdin:
        line = raw.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except json.JSONDecodeError as exc:
            _send({"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": str(exc)}})
            continue
        resp = handle_request(req)
        if resp is not None:
            _send(resp)


if __name__ == "__main__":
    serve_stdio()
