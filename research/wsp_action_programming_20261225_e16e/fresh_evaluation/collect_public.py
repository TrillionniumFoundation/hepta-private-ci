import argparse
import hashlib
import json
from pathlib import Path


def identity(content):
    return {"bytes": len(content), "sha256": hashlib.sha256(content).hexdigest()}


def checked(root, entry):
    content = (root / entry["file"]).read_bytes()
    assert identity(content) == {key: entry[key] for key in ("bytes", "sha256")}
    return json.loads(content)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    options = parser.parse_args()
    raw = (options.run / "RESULT.json").read_bytes()
    result = json.loads(raw)
    assert result["completed"] is True and result["new_worlds"] == 512
    intent = json.loads((options.run / "INTENT.json").read_bytes())
    family = checked(options.run, result["family"])
    statistics = checked(options.run, result["statistics"])
    qualification = checked(options.run, result["original_Actor_qualification"])
    assert statistics["completed"] and len(statistics["labels"]) == 15
    assert len(family["parameters"]) == 12 and family["candidate_reselection_permitted"] is False
    public = {"schema": "hepta.wsp.fresh512.public.e16e.v1", "execution_identity": identity(raw),
              "execution": {key: value for key, value in result.items() if key not in ("python_version", "traceback")},
              "intent": intent, "frozen_family": family, "qualification": qualification,
              "statistics": statistics, "includes_private_worlds_parameters_or_PMFs": False,
              "production_adoption": False}
    encoded = (json.dumps(public, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    assert b"/workspace/" not in encoded and b"/home/" not in encoded
    options.output.write_bytes(encoded)
    print(json.dumps(identity(encoded)))


if __name__ == "__main__":
    main()
