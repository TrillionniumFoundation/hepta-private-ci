"""Finite native and payload-selection qualification; no training or adoption."""

import argparse
import json
from pathlib import Path
import random

from .hia_memory import NativeMatcher, Q, pack_key


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--journal", required=True)
    args = parser.parse_args()
    rng = random.Random(20261228)
    words = rng.sample(range(1 << 32), 128)
    keys = [
        tuple(1 if word & (1 << bit) else -1 for bit in range(32)) for word in words
    ]
    values = [tuple(rng.randrange(-Q, Q + 1) for _ in range(32)) for _ in words]
    scopes, sources, active = [0xFFFFFFFF] * 128, [0xFFFFFFFE] * 128, [True] * 128
    options = dict(key32=keys[97], scope=0xFFFFFFFF, source=0xFFFFFFFE, budget=128)
    checks = []
    with NativeMatcher(args.journal) as native:
        workload = json.loads(Path(__file__).with_name("hia_workload.json").read_text())
        for case in workload["cases"]:
            assert (
                native.match_words(*case["arguments"]) == case["expected"]["values"][0]
            )
        checks.append("77_native_boundary_and_single_bit_cases")

        def query(**changes):
            return native.select(
                keys, values, scopes, sources, active, **(options | changes)
            )

        result = query()
        assert result == dict(status="Hit", index=97, value_q24=values[97])
        checks.append("native_return_selects_actual_value_row_after_127_distractors")
        values[97] = tuple(-x for x in values[97])
        assert query()["value_q24"] == values[97] != result["value_q24"]
        checks.append("payload_edit_changes_output_without_recompiling_native")
        assert query(scope=1)["status"] == "Miss"
        assert query(source=1)["status"] == "SourceMismatch"
        assert query(budget=127)["status"] == "BudgetExceeded"
        checks.extend(
            ["cross_scope_denial", "native_source_denial", "no_partial_scan_result"]
        )
        active[97] = False
        assert query()["status"] == "Miss"
        active[97] = True
        checks.append("inactive_row_denial")
        keys[22], sources[22] = keys[97], 123
        assert query()["status"] == "Conflict"
        checks.append("duplicate_across_sources_denied")
        active[22] = False
        assert query()["index"] == 97
        checks.append("inactive_duplicate_does_not_hide_unique_active_row")
        for bad in ([0.5] * 32, [True] * 32, [float("nan")] * 32, [1] * 31):
            try:
                query(key32=bad)
            except ValueError:
                pass
            else:
                raise AssertionError("invalid binary key profile accepted")
        checks.append("nonbinary_keys_refused_without_quantization")
        assert all(pack_key(key) == word for key, word in zip(keys[:22], words[:22]))
        calls = native.calls
    print(
        json.dumps(
            {
                "status": "passed",
                "checks": checks,
                "native_calls": calls,
                "journal": str(Path(args.journal).resolve()),
                "not_claimed": [
                    "identity_authentication",
                    "generic_F32_keys",
                    "semantic_generalization",
                    "whole_model_HIA",
                ],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
