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
    content = (options.run / "RESULT.private.json").read_bytes()
    result = json.loads(content)
    assert result["completed"] is True
    public = {"schema": "hepta.wsp.regret.public.e16e.v1", "execution_identity": identity(content), "execution": result,
              "intent": json.loads((options.run / "INTENT.json").read_bytes()),
              "constraint_audit": json.loads((options.run / "CONSTRAINT_AUDIT.json").read_bytes()),
              "includes_private_rows_or_parameters": False, "production_adoption": False}
    encoded = (json.dumps(public, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    assert b"/workspace/" not in encoded and b"/home/" not in encoded
    with options.output.open("xb") as stream:
        stream.write(encoded)
    print(json.dumps(identity(encoded)))


if __name__ == "__main__":
    main()
