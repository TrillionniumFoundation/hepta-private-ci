"""Current entry for the unchanged archived editing-evidence consumer.

The historical implementation and source locks live at the fixed published Git
commit. The retired process-receipt path is never recreated in the active tree.
"""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from tools.hcsn.editing_evidence_archive import verify as verify_archived


def verify():
    """Preserve the producer's verify() API and bind its retained live inputs."""
    return verify_archived(ROOT, "collection")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path,
        default=ROOT / "research/hcsn_continuation_20261228/editing/results/COLLECTION_VERIFICATION.json")
    args = parser.parse_args()
    result = verify()
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2, sort_keys=True)
        stream.write("\n")
    print(json.dumps({"passed": result["passed"], "archive_members": result["archive_members_verified"],
                      "runs": [item["checks"] for item in result["runs"]]}))
