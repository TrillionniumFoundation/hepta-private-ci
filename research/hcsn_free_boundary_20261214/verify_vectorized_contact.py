"""Reuse the frozen CPU qualification matrix for a separately identified candidate."""
import hashlib
import json
from pathlib import Path
import sys

import verify_polynomial_contact as qualification
import vectorized_contact as candidate


def main():
    qualification.candidate = candidate
    qualification.main()
    output = Path(sys.argv[sys.argv.index("--output")+1])
    result = json.loads(output.read_text())
    for path in [Path(__file__), Path(candidate.__file__), Path(candidate.closed_model.__code__.co_filename)]:
        result["sources"][str(path.relative_to(qualification.ROOT))] = hashlib.sha256(path.read_bytes()).hexdigest()
    result["candidate_kind"] = "finite-sum coefficients and vectorized powers; same fixed budgets"
    output.write_text(json.dumps(result, indent=2, allow_nan=False)+"\n")


if __name__ == "__main__":
    main()
