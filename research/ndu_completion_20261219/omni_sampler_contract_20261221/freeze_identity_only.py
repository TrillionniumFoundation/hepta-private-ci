"""Explicit future byte-only freeze; importing scientific modules is forbidden."""
import json
import sys

from common import HERE, identity, require, write_json
from identity import collect


def main():
    require(not any(name == "torch" or name.startswith("torch.") or name == "numpy"
                    or name.startswith("numpy.") for name in sys.modules), "No scientific module import")
    value = collect()
    write_json(HERE / "SOURCE_FREEZE.json", value)
    print(json.dumps(dict(files=len(value["files"]), freeze=identity(HERE / "SOURCE_FREEZE.json"),
        candidate_executed=False, cases_generated=False, torch_imported=False)), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
