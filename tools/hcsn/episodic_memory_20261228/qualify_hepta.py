"""Evaluate CPU-authored Cell role knowledge through HIA and the full GPU stem."""

import argparse
from functools import partial
import json
from pathlib import Path
import time
import traceback

import numpy as np

from . import memory
from .adapter import MemoryStem, load_edited
from .compile_patch import digest
from .hepta_seed import decode, DECODE_MAX_ABS_ERROR
from .hia_memory import NativeMatcher, NATIVE_SHA256
from .hia_query import query_hia
from .qualify_scales import json_safe


def run(parent, prepared, seed, preset, output, device):
    root, seed = Path(output), Path(seed)
    root.mkdir(parents=True, exist_ok=False)
    report = {
        "schema": "hepta.hcsn.hepta-role-gpu.v1",
        "preset": preset,
        "status": "running",
        "checks": {},
        "gradient_steps": 0,
        "optimizer_steps": 0,
        "gpu_use": "evaluation only",
        "semantic_generalization_proved": False,
        "production_admitted": False,
    }

    def save():
        (root / "report.json").write_text(
            json.dumps(json_safe(report), indent=2) + "\n"
        )

    def check(name, passed, **data):
        report["checks"][name] = {"passed": bool(passed), **data}
        save()
        if not passed:
            raise AssertionError(name)

    def retain(label, result):
        arrays = {k: v for k, v in result.items() if isinstance(v, np.ndarray)}
        if result.get("state") is not None:
            for i, pair in enumerate(result["state"].tensors):
                for j, tensor in enumerate(pair):
                    arrays[f"state_{i}_{j}"] = tensor.cpu().numpy()
        np.savez(root / (label + ".npz"), **arrays)
        record = {
            "status": result["status"],
            "forward_calls": result["forward_calls"],
            "arrays_sha256": digest((root / (label + ".npz")).read_bytes()),
            "lookups": [
                {k: v for k, v in h.items() if k != "value32"}
                for h in result["lookups"]
            ],
        }
        (root / (label + ".json")).write_text(
            json.dumps(json_safe(record), indent=2) + "\n"
        )

    started = time.perf_counter()
    save()
    try:
        manifest_bytes = (seed / "manifest.json").read_bytes()
        manifest = json.loads(manifest_bytes)
        bank = memory.load(seed / "bank")
        check(
            "frozen_knowledge_bank",
            bank.identity == manifest["bank"]
            and digest(bank.K.tobytes()) == manifest["K_sha256"]
            and digest(bank.V.tobytes()) == manifest["V_sha256"]
            and digest((seed / "cell_role.rs").read_bytes())
            == manifest["source"]["sha256"],
        )
        report["seed_manifest_sha256"] = digest(manifest_bytes)
        report["knowledge_codec"] = manifest["codec"]
        check(
            "frozen_numeric_decoder",
            manifest["codec"]["decoder_max_abs_error"] == DECODE_MAX_ABS_ERROR,
        )
        import torch

        torch.set_num_threads(2)
        torch.set_grad_enabled(False)
        torch.set_float32_matmul_precision("highest")
        torch.backends.cuda.matmul.allow_tf32 = False
        model, loaded = load_edited(
            Path(parent) / preset, Path(prepared) / "patches" / preset
        )
        report["load_receipt"] = loaded
        protocol = json.loads((Path(prepared) / "preparation.json").read_text())
        check(
            "frozen_parent_patch", loaded["memory_patch"] == protocol["patches"][preset]
        )
        check(
            "assigned_on_cpu",
            all(
                p.device.type == "cpu" and not p.requires_grad
                for p in model.parameters()
            ),
        )
        report["parameters"] = {
            "model": sum(p.numel() for p in model.parameters()),
            "knowledge_bank": bank.K.size + bank.V.size,
        }
        report["gpu"] = torch.cuda.get_device_name(0) if device == "cuda" else None
        report["source_sha256"] = {
            p.name: digest(p.read_bytes())
            for p in sorted(Path(__file__).parent.glob("*.py"))
        }
        model.to(device)
        options = dict(
            scope_id=manifest["scope_id"],
            now=100,
            source_frontiers=manifest["source_frontiers"],
        )
        python_stem = MemoryStem(model, loaded)
        reference = python_stem.consume(bank, bank.K, **options)
        retain("python", reference)
        with NativeMatcher(root / "native_calls.jsonl") as native:
            native_stem = MemoryStem(
                model,
                loaded,
                query_backend=partial(query_hia, native=native),
                backend_identity="hia-binary-q24-v1:" + NATIVE_SHA256,
            )
            actual = native_stem.consume(bank, bank.K, **options)
            retain("hia_gpu", actual)
            report["native_calls"] = native.calls
            report["native_sha256"] = NATIVE_SHA256
            check(
                "native_path_executed",
                native.calls == len(bank.K) * (len(bank.K) + 1)
                and all(
                    h["native_calls"] == len(bank.K) + 1 for h in actual["lookups"]
                ),
            )
            check(
                "native_values_equal_actual_V",
                np.array_equal(actual["exact_value32"], bank.V),
            )
            check(
                "native_and_python_gpu_parity",
                np.array_equal(actual["decoded_value32"], reference["decoded_value32"]),
            )
            decoded = [decode(value) for value in actual["decoded_value32"]]
            expected = [
                {
                    "role": p["source_fact"]["role"],
                    "role_tag": p["source_fact"]["tag"],
                    "family": p["design_mapping"]["family"],
                    "communication": p["design_mapping"]["communication"],
                }
                for p in manifest["knowledge_propositions"]
            ]
            observed = [
                {k: v for k, v in row.items() if k != "max_code_error"}
                for row in decoded
            ]
            check(
                "eleven_role_facts_and_declared_mapping",
                observed == expected,
                decoded=decoded,
                max_abs_error=float(np.max(np.abs(actual["decoded_value32"] - bank.V))),
            )
            try:
                native_stem.consume(
                    bank, bank.K[:1], **options, state=reference["state"]
                )
            except ValueError:
                refused = True
            else:
                refused = False
            check("backend_change_requires_state_reset", refused)
        report["status"] = "passed"
    except BaseException as error:
        report["status"] = "failed"
        report["error"] = {
            "type": type(error).__name__,
            "message": str(error),
            "traceback": traceback.format_exc(),
        }
    report["wall_seconds"] = time.perf_counter() - started
    save()
    print(
        json.dumps({"preset": preset, "status": report["status"], "output": str(root)})
    )
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for flag in ("parent", "prepared", "seed", "preset", "output"):
        parser.add_argument("--" + flag, required=True)
    parser.add_argument("--device", choices=("cpu", "cuda"), default="cuda")
    args = parser.parse_args()
    raise SystemExit(
        run(
            args.parent, args.prepared, args.seed, args.preset, args.output, args.device
        )
    )
