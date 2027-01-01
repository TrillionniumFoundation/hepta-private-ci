"""Exercise the real HIA bridge against immutable MemoryBank weights."""

import argparse
import json

import numpy as np

from . import memory
from .hia_memory import NativeMatcher
from .hia_query import query_hia


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--journal", required=True)
    args = parser.parse_args()
    key = np.ones(32, dtype=memory.F32)
    value = np.arange(-16, 16, dtype=memory.F32) / np.float32(32)
    metadata = dict(
        memory_id="new-unseen-key",
        scope_id="scope",
        key32=key,
        source_id="source",
        source_revision=1,
        source_digest="a" * 64,
        expires_at=100,
    )
    bank = memory.empty()

    def edit(old, payload, **changes):
        return memory.put(
            old,
            **(metadata | changes),
            value32=payload,
            expected_generation=old.generation,
            expected_digest=old.digest,
        )[0]

    bank = edit(bank, value)
    frontiers = {"source": {"source_revision": 1, "source_digest": "a" * 64}}
    checks = []
    with NativeMatcher(args.journal) as native:

        def query(current=bank, **changes):
            options = dict(
                scope_id="scope", key32=key, now=1, source_frontiers=frontiers
            )
            return query_hia(current, native=native, **(options | changes))

        hit = query()
        assert hit["status"] == "Hit" and hit["native_calls"] == 2
        assert hit["native_row_index"] == 0 and np.array_equal(hit["value32"], value)
        assert not hit["value32"].flags.writeable
        checks.append("native_selected_immutable_value")
        updated = edit(bank, -value)
        assert np.array_equal(query(updated)["value32"], -value)
        checks.append("CPU_weight_edit_reaches_native_selected_output")
        denied = [
            query(source_frontiers={}),
            query(scope_id="other"),
            query(now=100),
            query(budget=0),
            query(edit(bank, value, memory_id="duplicate")),
            query(edit(bank, np.full(32, 0.1, dtype=memory.F32))),
            query(edit(bank, value, key32=key / 2), key32=key / 2),
        ]
        assert [r["status"] for r in denied] == [
            "Stale",
            "Miss",
            "Expired",
            "BudgetExceeded",
            "Conflict",
            "UnsupportedProfile",
            "UnsupportedProfile",
        ]
        assert all(r["value32"] is None and r["native_calls"] == 0 for r in denied)
        checks.append("seven_denials_return_no_value_and_make_no_native_call")
        tombstone = memory.revoke(
            bank,
            memory_id="new-unseen-key",
            expected_generation=bank.generation,
            expected_digest=bank.digest,
        )[0]
        denied = query(tombstone)
        assert denied["status"] == "Revoked" and denied["native_calls"] == 0
        calls = native.calls
    print(
        json.dumps(
            dict(
                status="passed", checks=checks, native_calls=calls, journal=args.journal
            ),
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
