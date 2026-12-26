import argparse
import hashlib
import json
from pathlib import Path


def identity(content):
    return {"bytes": len(content), "sha256": hashlib.sha256(content).hexdigest()}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--search", type=Path, required=True)
    parser.add_argument("--validation", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    options = parser.parse_args()
    result_raw = (options.validation / "RESULT.private.json").read_bytes()
    result = json.loads(result_raw)
    assert result["completed"] and all(value == 0 for value in result["real_affine_action_mismatches"].values())
    failure_raw = (options.search / "RESULT.private.json").read_bytes()
    failure = json.loads(failure_raw)
    assert failure["completed"] is False
    searches = {path.name: json.loads(path.read_bytes()) for path in sorted(options.search.glob("*__search.json"))}
    public = {"schema": "hepta.wsp.budget-bias.public.e16e.v1", "validation": result,
              "validation_identity": identity(result_raw), "search_failure": {key: value for key, value in failure.items() if key != "traceback"},
              "search_failure_identity": identity(failure_raw), "search_intent": json.loads((options.search / "INTENT.json").read_bytes()),
              "validation_intent": json.loads((options.validation / "INTENT.json").read_bytes()), "searches": searches,
              "measured_search_CPU_sum": sum(value["CPU_seconds"] for value in searches.values()),
              "failed_search_process_total_CPU_not_recorded": True, "includes_private_rows_or_parameters": False,
              "production_adoption": False}
    encoded = (json.dumps(public, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    assert b"/workspace/" not in encoded and b"/home/" not in encoded
    with options.output.open("xb") as stream:
        stream.write(encoded)
    print(json.dumps(identity(encoded)))


if __name__ == "__main__":
    main()
