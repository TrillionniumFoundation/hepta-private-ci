import argparse
import hashlib
import json
from pathlib import Path


def identity(content):
    return {"bytes": len(content), "sha256": hashlib.sha256(content).hexdigest()}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    options = parser.parse_args()
    result_raw = (options.run / "RESULT.private.json").read_bytes()
    result = json.loads(result_raw)
    assert result["completed"] and result["new_worlds"] == result["new_gradient_steps"] == 0
    intent_raw = (options.run / "INTENT.json").read_bytes()
    plans_raw = (options.run / "PLANS_BEFORE_SHIFT.json").read_bytes()
    assert identity(plans_raw) == result["plans"]
    public = {"schema": "hepta.wsp.actual-schur-public.v1", "result_identity": identity(result_raw),
              "result": result, "intent_identity": identity(intent_raw), "intent": json.loads(intent_raw),
              "includes_raw_parameters_worlds_or_features": False, "production_adoption": False}
    content = (json.dumps(public, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    assert all(value not in content for value in (b"/workspace/", b"/home/", b"/tmp/"))
    with options.output.open("xb") as stream:
        stream.write(content)
    print(json.dumps(identity(content)))


if __name__ == "__main__":
    main()
