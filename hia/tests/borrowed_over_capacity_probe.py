"""Call raw borrowed-buffer rejection at exactly one byte over the ABI limit.

This helper is only for kernels whose raw contract rejects an oversized buffer
before writing. It does not change the Rust bridge or the ordinary Probe cap.
The allocation is bounded to CAP + 1 per buffer and every byte, including both
red zones, must remain unchanged after the actual native call.
"""
import time

from test_prompt_portfolio_selection_abi import CAP, Guard


def invoke_over_capacity(probe, source, output, work, label, group="over-capacity"):
    lengths = tuple(map(len, (source, output, work)))
    assert max(lengths) == CAP + 1, (label, lengths, CAP)
    si, so, sw = Guard(source), Guard(output), Guard(work)
    before = {
        "source_before": si.complete(),
        "output_before": so.complete(),
        "work_before": sw.complete(),
    }
    started = time.monotonic()
    returned = probe.function(
        si.pointer, len(source), so.pointer, len(output), sw.pointer, len(work)
    )
    elapsed = time.monotonic() - started
    after = {
        "source_after": si.complete(),
        "output_after": so.complete(),
        "work_after": sw.complete(),
    }
    probe.evidence.record(
        dict(
            symbol=probe.symbol,
            label=label,
            group=group,
            returned=returned,
            elapsed_seconds=elapsed,
            source_bytes=len(source),
            output_capacity=len(output),
            workspace_capacity=len(work),
            raw_over_capacity=True,
            declared_capacity_limit=CAP,
        ),
        {**before, **after},
    )
    si.guards()
    so.guards()
    sw.guards()
    for name in ("source", "output", "work"):
        assert after[name + "_after"] == before[name + "_before"], (label, name)
    return returned, so.body(), sw.body()
