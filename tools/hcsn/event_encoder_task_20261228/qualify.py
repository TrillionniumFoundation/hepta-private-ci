"""Small numerical/serialization checks; no dataset fitting or test access."""
import argparse
import json
import tempfile
from pathlib import Path
import torch
from .models import Classifier
from .data import PROTOCOL, digest
from .shared import (source_identities, profile, state_arrays, body_changes,
                     save_checkpoint, load_checkpoint, write_json)


def run(destination, device):
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=False)
    generator = torch.Generator().manual_seed(20261228)
    x = torch.rand((6, 128, 9), generator=generator).to(device) * 2 - 1
    y = torch.arange(6, device=device)
    report = {"source": source_identities(), "qualifier_sha256": digest(__file__),
              "profile": profile(device), "scope": "synthetic one-step function/gradient/checkpoint qualification; zero dataset rows", "arms": []}
    for arm in json.loads(PROTOCOL.read_text())["arms"]:
        model = Classifier(arm, 0).to(device)
        initial = state_arrays(model)
        output = model(x)
        loss = torch.nn.functional.cross_entropy(output, y)
        loss.backward()
        parameters = [p for p in model.parameters() if p.requires_grad]
        valid = all(p.grad is not None and bool(torch.isfinite(p.grad).all()) for p in parameters)
        optimizer = torch.optim.AdamW(parameters, lr=.001, weight_decay=.0001)
        optimizer.step()
        changes = body_changes(initial, model)
        changed = sum(r["changed_elements"] for r in changes.values())
        # Ridge arms use a gradient step only in this explicitly synthetic
        # functional check. Their real fit route is independently CPU ridge.
        model.eval()
        with torch.no_grad():
            expected = model(x)
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "checkpoint.npz"
            receipt = save_checkpoint(model, path)
            restored = Classifier(arm, 0).to(device)
            load_checkpoint(restored, path, receipt["sha256"])
            restored.eval()
            with torch.no_grad():
                actual = restored(x)
        frozen = arm in ("hcsn_frozen_head", "hcsn_ridge", "raw_ridge")
        row = {"arm": arm, "parameters": model.parameter_counts(),
               "all_trainable_gradients_present_and_finite": valid,
               "changed_body_elements": changed,
               "body_update_contract": changed == 0 if frozen else changed > 0,
               "cold_checkpoint_output_equal": bool(torch.equal(actual, expected)),
               "finite_outputs": bool(torch.isfinite(actual).all()),
               "initial_cross_entropy": float(loss.detach())}
        report["arms"].append(row)
        write_json(destination / "QUALIFICATION.json", report)
    report["source_unchanged"] = source_identities() == report["source"]
    gates = ("all_trainable_gradients_present_and_finite", "body_update_contract",
             "cold_checkpoint_output_equal", "finite_outputs")
    report["passed"] = report["source_unchanged"] and all(r[k] for r in report["arms"] for k in gates)
    write_json(destination / "QUALIFICATION.json", report)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    parser.add_argument("--device", default="cpu")
    args = parser.parse_args()
    torch.set_num_threads(2)
    torch.backends.cuda.matmul.allow_tf32 = False
    torch.backends.cudnn.benchmark = False
    report = run(args.output, args.device)
    print(json.dumps({"passed": report["passed"], "arms": report["arms"]}))
    raise SystemExit(0 if report["passed"] else 1)
