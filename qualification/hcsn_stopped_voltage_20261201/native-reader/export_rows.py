"""Recompute held rows from the pinned #7149 BatchedFlow and a sealed fixture.

Run with integration/shadow.py and the #7149 qualification package on PYTHONPATH.
"""
import argparse
import json
import struct
import tempfile
from pathlib import Path

import torch
from qualification.hcsn_adaptive.flow_semantics import FlowSemantics
from shadow import CostLedger, Budget, StreamingRidge, admit, batches, digest, parse_json

CONTRACT = "3938e14184cc480039927eaaf8f33254b66b54a172be9230da23dfee7119a0da"
CANDIDATE = "ab080b25cb96962c175cb94c99458024fdaa42b594510c63f046d38d83b153f4"


def main():
    ap = argparse.ArgumentParser()
    for name in ["shadow", "source", "output"]:
        ap.add_argument(name, type=Path)
    args = ap.parse_args()
    raw = (args.shadow/"contract.json").read_bytes()
    assert digest(raw) == CONTRACT
    spec = parse_json(raw)
    artifact = (args.shadow/"native-candidate.json").read_bytes()
    flow, base, head = admit(spec, artifact, CANDIDATE, args.source, args.shadow)
    held = (args.shadow/"held.bin").read_bytes()
    assert digest(held) == spec["holdout"] and spec["holdout"] != spec["support"]
    previous = json.loads((args.shadow/"results.json").read_bytes())["cold_native_weight_predictions"]
    rows = bytearray()
    index = 0
    max_channel_delta = torch.zeros(7, dtype=torch.float64)
    changed_risk = 0
    max_output_delta = 0.0
    with tempfile.TemporaryDirectory() as ledgers, torch.no_grad():
        for i, episode in enumerate(batches(held)):
            ledger = CostLedger(Path(ledgers)/str(i), Budget(wall_seconds=300), spec["binding"]["request_digest"])
            model = StreamingRidge(flow, head, batch=2, ridge=.01, binding=spec["binding"], ledger=ledger)
            for x, walls, target, dt in episode:
                physical, _, _ = flow.step_physical(x, model.state, semantics=FlowSemantics("event_mask"),
                                                     write_mask=torch.ones(len(x), dtype=torch.bool),
                                                     dt=dt, boundary_override=walls)
                candidate, features = model.observe(x, dt=dt, boundary=walls)
                delta = (physical-features).abs()
                max_channel_delta = torch.maximum(max_channel_delta,delta.amax(0))
                changed_risk += (delta[:,3] > 1e-15).sum().item()
                max_output_delta = max(max_output_delta,(head(physical)-candidate).abs().max().item())
                original = base(features)
                for pos, row in enumerate(features.tolist()):
                    triple = [target[pos,0].item(), original[pos,0].item(), candidate[pos,0].item()]
                    assert triple == previous[index]
                    rows.extend(struct.pack("<10d", *row, *triple))
                    index += 1
            assert model.examples == 0 and model.solves == 0
    assert index == 48
    if args.output.suffix == ".json":
        bits = list(struct.iter_unpack("<10Q",rows))
        args.output.write_text("[\n"+",\n".join("  "+json.dumps(v,separators=(",",":")) for v in bits)+"\n]\n")
    else:
        args.output.write_bytes(rows)
    print(json.dumps({"rows":index,"wire_format":"<10d: 7 actual legacy step features, target, old head, cold candidate","sha256":digest(rows),"contract":CONTRACT,"candidate":CANDIDATE,
                      "physical_step_same_start_all_writes": {"max_abs_delta_per_channel":max_channel_delta.tolist(),
                      "risk_rows_changed_by_more_than_1e-15": changed_risk,
                      "max_abs_head_delta": max_output_delta}},indent=2))


if __name__ == "__main__":
    main()
