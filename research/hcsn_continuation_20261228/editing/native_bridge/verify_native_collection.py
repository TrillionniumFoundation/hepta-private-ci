"""Current entry for the unchanged archived native collection verifier."""
import argparse
import json
from pathlib import Path
import sys
import traceback

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))
from tools.hcsn.editing_evidence_archive import verify as verify_archived


def verify(report):
    """Preserve verify(report); original checks execute on the exact historic tree."""
    verify_archived(ROOT, "native", report)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    result = {"schema": "hepta.hcsn.native-event-collection-verification.v1", "passed": False, "checks": []}
    try:
        verify(result)
    except BaseException:
        result["passed"] = False
        result["error"] = traceback.format_exc()
    with Path(args.output).open("x") as out:
        json.dump(result, out, indent=2, sort_keys=True)
        out.write("\n")
    print(json.dumps({"passed": result["passed"], "checks": len(result["checks"]), "error": result.get("error")}))
    raise SystemExit(0 if result["passed"] else 1)
