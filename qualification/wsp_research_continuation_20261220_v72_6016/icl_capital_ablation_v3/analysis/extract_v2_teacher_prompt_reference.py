"""Extract 16 saved prompt-token records from the already-published V2 run."""
import argparse
import hashlib
import json
from pathlib import Path

p = argparse.ArgumentParser(description=__doc__)
p.add_argument("--v2-artifacts", type=Path, required=True)
p.add_argument("--output", type=Path, required=True)
args = p.parse_args()
rows, inputs = [], []
for path in sorted(args.v2_artifacts.glob("GENERATIONS_*.jsonl")):
    raw = path.read_bytes()
    inputs.append({"name": path.name, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()})
    for line in raw.splitlines():
        r = json.loads(line)
        if (r["condition"], r["template"], r["split"]) == ("edited0", "train", "train"):
            assert len(r["input_ids"]) == len(r["attention_mask"])
            rows.append({"row": r["row"], "input": r["input"], "prompt": r["prompt"],
                         "input_ids_without_left_padding": [t for t, m in zip(r["input_ids"], r["attention_mask"]) if m]})
rows.sort(key=lambda r: r["row"])
assert [r["row"] for r in rows] == list(range(16))
result = {"schema": "saved-v2-train16-prompt-token-reference-v1", "source_scientific_key": "wsp601614-icl-capital-replay-20261220-v2",
          "source_publication_commit": "09b8b6a27c3d4c816a0cbe8bff95602bdf9a5bb1", "inputs": inputs, "rows": rows,
          "scope": "Input prompt tokens are independent of the V2 edited output. No new tokenization or model execution.",
          "new_model_calls": 0, "new_tokenizer_calls": 0, "network_calls": 0,
          "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
body = (json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()
with args.output.open("xb") as stream:
    stream.write(body)
print(json.dumps({"rows": len(rows), "bytes": len(body), "sha256": hashlib.sha256(body).hexdigest()}))
