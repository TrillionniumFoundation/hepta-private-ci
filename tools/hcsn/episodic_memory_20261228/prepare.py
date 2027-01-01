"""CPU construction of fresh episodic weights and analytical head patches."""

import argparse
import json
from pathlib import Path
import sys
import time

import numpy as np

from . import memory
from .compile_patch import compile_patch, digest


def prepare(parent, output, presets, seed):
    root = Path(output)
    root.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    rng = np.random.default_rng(seed)
    keys = (2 * rng.integers(0, 2, (64, 32)) - 1).astype("<f4")
    if len({x.tobytes() for x in keys}) != len(keys):
        raise ValueError("evaluation generated duplicate keys")
    values = (rng.integers(-2048, 2049, (64, 32)) / 2048).astype("<f4")
    bank, journal, frontiers = memory.empty(), [], {}
    for i, (key, value) in enumerate(zip(keys, values)):
        source = "source-" + str(i)
        source_digest = digest(key.tobytes() + value.tobytes())
        frontiers[source] = {"source_revision": 1, "source_digest": source_digest}
        bank, receipt = memory.put(
            bank,
            memory_id=str(i),
            scope_id="test-a",
            key32=key,
            value32=value,
            source_id=source,
            **frontiers[source],
            expected_generation=bank.generation,
            expected_digest=bank.digest,
        )
        journal.append(receipt)
    memory.save(bank, root / "bank")
    edited, edited_values, edited_frontiers = bank, values.copy(), dict(frontiers)
    for i in range(8):
        source = "source-" + str(i)
        edited_values[i] = -values[i]
        edited_frontiers[source] = {
            "source_revision": 2,
            "source_digest": digest(keys[i].tobytes() + edited_values[i].tobytes()),
        }
        edited, receipt = memory.put(
            edited,
            memory_id=str(i),
            scope_id="test-a",
            key32=keys[i],
            value32=edited_values[i],
            source_id=source,
            **edited_frontiers[source],
            expected_generation=edited.generation,
            expected_digest=edited.digest,
        )
        journal.append(receipt)
    memory.save(edited, root / "edited_bank")
    revoked, receipt = memory.revoke(
        edited,
        memory_id="0",
        expected_generation=edited.generation,
        expected_digest=edited.digest,
    )
    journal.append(receipt)
    memory.save(revoked, root / "revoked_bank")
    zeroed = memory.MemoryBank(
        bank.K, np.zeros_like(bank.V), bank.metadata, bank.generation + 1, bank.digest
    )
    memory.save(zeroed, root / "zeroed_bank")
    np.savez(
        root / "evaluation.npz", keys=keys, values=values, edited_values=edited_values
    )
    patches = {
        preset: compile_patch(Path(parent) / preset, root / "patches" / preset)
        for preset in presets
    }
    report = {
        "schema": "hepta.hcsn.episodic-preparation.v1",
        "seed": seed,
        "pair_count": len(keys),
        "corrected_pairs": 8,
        "key_dim": 32,
        "value_dim": 32,
        "data_role": "Synthetic unseen-at-construction key/value memory content, not a language corpus.",
        "frontiers": frontiers,
        "edited_frontiers": edited_frontiers,
        "bank": bank.identity,
        "edited_bank": edited.identity,
        "revoked_bank": revoked.identity,
        "zeroed_bank": zeroed.identity,
        "patches": patches,
        "edit_journal": journal,
        "memory_parameter_scalars": int(bank.K.size + bank.V.size),
        "evaluation_sha256": digest((root / "evaluation.npz").read_bytes()),
        "construction_wall_seconds": time.perf_counter() - started,
        "torch_imported": "torch" in sys.modules,
        "gpu_calls": 0,
        "model_forward_calls": 0,
        "gradient_steps": 0,
        "optimizer_steps": 0,
        "acceptance": {
            "exact_memory_error": 0,
            "decoded_max_abs_error": 0.20,
            "streaming_max_abs_error": 0.0001,
            "edit_effect_min_abs": 0.5,
            "protected_exact_payload_error": 0,
        },
    }
    if report["torch_imported"]:
        raise RuntimeError("CPU-only construction unexpectedly imported Torch")
    (root / "preparation.json").write_text(
        json.dumps(report, indent=2, allow_nan=False) + "\n"
    )
    return {
        k: report[k]
        for k in ("schema", "pair_count", "construction_wall_seconds", "torch_imported")
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--parent", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--presets", nargs="+", default=["0.1B", "0.5B", "1B"])
    parser.add_argument("--seed", type=int, default=2026122801)
    args = parser.parse_args()
    print(json.dumps(prepare(args.parent, args.output, args.presets, args.seed)))
