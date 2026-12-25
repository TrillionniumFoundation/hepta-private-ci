import argparse
import hashlib
import json
from pathlib import Path


def identity(content):
    return {"bytes": len(content), "sha256": hashlib.sha256(content).hexdigest()}


def compact(value):
    if isinstance(value, dict):
        return {key: compact(item) for key, item in value.items() if key not in ("traceback", "exact_norm_squared")}
    if isinstance(value, list):
        return [compact(item) for item in value]
    if isinstance(value, str) and len(value) > 180 and all(character in "0123456789/-" for character in value):
        return {"exact_fraction_identity": identity(value.encode())}
    return value


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--direct-search", type=Path, required=True)
    parser.add_argument("--direct-evaluation", type=Path, required=True)
    parser.add_argument("--adam-search", type=Path, required=True)
    parser.add_argument("--adam-evaluation", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    options = parser.parse_args()
    records = {}
    for label in ("direct_search", "direct_evaluation", "adam_search", "adam_evaluation"):
        directory = getattr(options, label)
        filename = "RESULT.private.json" if label.endswith("search") else "RESULT.json"
        content = (directory / filename).read_bytes()
        result = json.loads(content)
        assert result["completed"] is True
        records[label] = {"source": identity(content), "result": compact(result)}
    public = {"schema": "hepta.wsp.ndu-rays.public.e16e.v1", "records": records,
              "includes_private_rows_or_parameters": False, "production_adoption": False,
              "scope": "Previously exposed development177; all outcomes retained; large exact scalars represented by identity"}
    payload = (json.dumps(public, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    assert b"/workspace/" not in payload and b"/home/" not in payload
    options.output.write_bytes(payload)
    print(json.dumps(identity(payload)))


if __name__ == "__main__":
    main()
