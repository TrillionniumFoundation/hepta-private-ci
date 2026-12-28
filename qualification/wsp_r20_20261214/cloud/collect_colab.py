"""Read-only export of an already collected HeptaRuntime Colab C receipt.

Pass the official inspect JSON on stdin and the exact benchmark source,
result.json.gz and params.npz as the three positional arguments. This script
does not request a runtime, inspect provider accounts or run an optimizer.
"""
import gzip
import hashlib
import json
from pathlib import Path
import sys
from inspect_arms import SOURCES


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def redact(data, source, result, params):
    receipt = data["result"]
    assert receipt["state"] == "COLLECTED" and receipt["outcome"]["compute_succeeded"] is True
    source_sha = digest(source)
    assert source_sha == receipt["intent"]["source_sha256"]
    raw = json.loads(gzip.decompress(result))
    i = raw["shard"]["index"]
    assert source_sha == SOURCES[str(i)] and i >= 5
    assert raw["complete"] and raw["device"]["device"] == "cuda"
    assert raw["shard"]["phase"] == "C-only" and not raw["shard"]["F_predictions_evaluated"]
    assert not raw["full_study_complete"] and raw["original_unchanged"]
    assert raw["parameter_artifact"]["public_benchmark_only"] is True
    assert digest(params) == raw["parameter_artifact"]["sha256"]
    fields = ("stage","schema","device","source_commit","complete","original_unchanged",
              "full_study_complete","local_C_selected","fixed_primary","shard",
              "baseline_prediction_sha256","program_output","microbatch_gradient",
              "baseline_validation","parameter_artifact","wall_seconds")
    study = {k:raw[k] for k in fields}
    study["inputs"] = {k:v for k,v in raw["inputs"].items() if "sha256" in k}
    protocol = ("data_seed","step_checkpoints","learning_rates","primary_fixed","grammar_examples",
                "grammar_heldout_overlap","experience_heldout_overlap","commands_sha256","experience_sha256")
    study["protocol"] = {k:raw["protocol"][k] for k in protocol}
    cells = ("key","lr","steps","scope","dataset","changed","params_sha256",
             "validation_prediction_sha256","validation","training_seconds","validation_seconds",
             "training_rows_seen","training_label_tokens_seen")
    study["candidates"] = [{k:c[k] for k in cells} for c in raw["candidates"]]
    assert len(study["candidates"]) == 8
    # For Colab exports only. The caller must use the provider's actual
    # receipt together with its local artifact files.
    return dict(compute_succeeded=True, output_sha256=digest(result), params_sha256=digest(params),
                provider="colab", source_sha256=source_sha, state="COLLECTED", study=study,
                updated_at=receipt["updated_at"])


if __name__ == "__main__":
    record = redact(json.load(sys.stdin), *(Path(p).read_bytes() for p in sys.argv[1:]))
    print(json.dumps([record], sort_keys=True, indent=2, allow_nan=False))
