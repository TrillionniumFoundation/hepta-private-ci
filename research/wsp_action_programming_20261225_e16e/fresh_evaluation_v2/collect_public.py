import argparse
import hashlib
import json
from pathlib import Path


def identity(content):
    return {"bytes": len(content), "sha256": hashlib.sha256(content).hexdigest()}


def checked(root, entry):
    relative = Path(entry["file"])
    assert not relative.is_absolute() and ".." not in relative.parts
    content = (root / relative).read_bytes()
    assert identity(content) == {name: entry[name] for name in ("bytes", "sha256")}
    return json.loads(content)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    options = parser.parse_args()
    raw = (options.run / "RESULT.json").read_bytes()
    result = json.loads(raw)
    assert result["completed"] and result["new_worlds"] == 512
    intent = json.loads((options.run / "INTENT.json").read_bytes())
    assert intent["protocol"]["schema"] == "hepta.wsp.fresh512-budget-bias.e16e.v2"
    family = checked(options.run, result["family"])
    statistics = checked(options.run, result["statistics"])
    qualification = checked(options.run, result["original_Actor_qualification"])
    assert statistics["completed"] and len(statistics["labels"]) == 15
    assert len(family["parameters"]) == 12 and not family["candidate_reselection_permitted"]
    for filename, expected in result["saved_manifests"].items():
        assert identity((options.run / filename).read_bytes()) == expected
    assert len(result["saved_manifests"]) == 4
    public = {"schema": "hepta.wsp.fresh512.public.e16e.v2", "execution_identity": identity(raw),
              "execution": {name: value for name, value in result.items() if name not in ("python_version", "traceback")},
              "intent": intent, "frozen_family": family, "qualification": qualification,
              "statistics": statistics, "all_four_saved_manifest_identities_checked": True,
              "includes_private_worlds_parameters_or_PMFs": False, "production_adoption": False}
    encoded = (json.dumps(public, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    assert all(value not in encoded for value in (b"/workspace/", b"/home/", b"/tmp/"))
    with options.output.open("xb") as stream:
        stream.write(encoded)
    print(json.dumps(identity(encoded)))


if __name__ == "__main__":
    main()
