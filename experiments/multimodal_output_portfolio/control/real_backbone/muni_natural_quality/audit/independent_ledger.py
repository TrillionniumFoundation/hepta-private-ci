"""Independent call-shape ledger validator for the fixed CLIP/MUNI cohort."""
import math
import re

def audit_ledger(ledger, report):
    clip = ledger["clip"]
    kinds, total, names = {}, 0, set()
    for row in clip["events"]:
        kind, name = row["kind"], row["name"]
        if name in names:
            raise AssertionError("Duplicate CLIP invocation: " + name)
        names.add(name)
        kinds[kind] = kinds.get(kind, 0) + 1
        x, y = row["input"], row["output"]
        if kind == "patch_conv":
            assert x == [8, 3, 224, 224] and y == [8, 1024, 16, 16]
            mac = math.prod(y) * 3 * 14 ** 2
        elif kind == "mlp_linear":
            assert x[:-1] == y[:-1] == [257, 8]
            assert (x[-1], y[-1]) in ((1024, 4096), (4096, 1024))
            mac = math.prod(y) * x[-1]
        elif kind == "attention":
            assert x == y == [257, 8, 1024]
            projection = 4 * 8 * 257 * 1024 ** 2
            pair = 2 * 8 * 257 ** 2 * 1024
            assert row["projection_mac"] == projection and row["pair_mac"] == pair
            mac = projection + pair
        elif kind == "final_projection":
            assert x == [8, 1024] and y == [8, 768]
            mac = 8 * 1024 * 768
        else:
            raise AssertionError("Unknown CLIP dense operation: " + kind)
        assert row["mac"] == mac
        total += mac
    assert kinds == clip["calls"] == {
        "patch_conv": 1, "mlp_linear": 48, "attention": 24, "final_projection": 1}
    assert total == clip["dense_mac"] == 648102150144
    encoder, flow = ledger["image_encoder"], ledger["image_flow"]
    for name, obj in (("encoder", encoder), ("flow", flow)):
        assert sum(x["calls"] for x in obj["layers"].values()) == obj["linear_calls"]
        assert sum(x["mac"] for x in obj["layers"].values()) == obj["linear_mac"]
        for row in obj["layers"].values():
            assert row["calls"] > 0
            assert row["mac"] == row["calls"] * 8 * row["in_features"] * row["out_features"]
    assert encoder["batch_calls"] == 1 and encoder["linear_mac"] == 239075328
    assert flow["batch_calls"] == 792 and len(flow["trace"]) == 792
    assert flow["linear_mac"] == 434752192512
    assert sum(x["batch_calls"] for x in flow["contexts"].values()) == 792
    for mode, per_sample in (("conditional", 69206016), ("unconditional_context_none", 68026368)):
        row = flow["contexts"][mode]
        assert row["batch_calls"] == 396 and row["sample_calls"] == 3168
        assert row["mac"] == 3168 * per_sample
    assert len(report["rows"]) == 36
    seen, cursor = set(), 0
    for row in report["rows"]:
        key = (row["seed"], row["posterior"], row["context"], row["steps"])
        assert key not in seen
        seen.add(key)
        steps = row["steps"]
        assert row["flow_trace_start"] == cursor
        cursor += 2 * steps
        assert row["flow_trace_stop"] == cursor and row["batch_nfe"] == 2 * steps
        assert row["dense_mac"] == steps * 8 * (69206016 + 68026368)
        trace = flow["trace"][row["flow_trace_start"]:row["flow_trace_stop"]]
        for k, item in enumerate(trace):
            assert item["call"] == row["flow_trace_start"] + k + 1
            assert item["raw_shape"] == [8, 1, 768] and item["class_labels"] == [0] * 8
            expected = "conditional" if k % 2 == 0 else "unconditional_context_none"
            assert item["context"] == expected
            assert item["context_sha256"] == (row["context_sha256"] if k % 2 == 0 else None)
            assert len(item["time"]) == 8 and len(set(item["time"])) == 1
            assert abs(float(item["time"][0]) - (k // 2) / steps) <= 2.4e-7
            if k % 2:
                # CFG uses the same state/time and differs only in the context.
                previous = trace[k - 1]
                assert item["raw_sha256"] == previous["raw_sha256"]
                assert item["time"] == previous["time"]
        assert trace[0]["raw_sha256"] == row["initial_noise_sha256"]
    expected = {(seed, post, ctx, steps) for seed in (1011101, 1011102, 1011103)
                for post in ("mean", "sampled") for ctx in ("matched", "cyclic_shift_1")
                for steps in (1, 7, 25)}
    assert cursor == 792 and seen == expected
    assert report["actual_cost"]["neural_dense_mac"] == total + encoder["linear_mac"] + flow["linear_mac"]
    assert report["actual_cost"]["total_counted_dense_mac"] == 1083095433216
    return {"complete": True, "clip_events": len(clip["events"]), "flow_trace_calls": cursor,
            "complete_grid": len(seen), "neural_dense_mac": 1083093417984,
            "gallery_dense_mac": 2015232}
