"""Use the unchanged numerical program with a separately frozen initial profile."""
import hashlib
import json
from pathlib import Path
import sys

import adaptive_cycle_reference as reference


def main():
    here = Path(__file__).resolve().parent
    reference.P_PATH = here / "adaptive_cycle_protocol_v2.json"
    reference.P = json.loads(reference.P_PATH.read_text())
    output_index = sys.argv.index("--output")+1
    output = Path(sys.argv[output_index])
    status = 0
    try:
        reference.main()
    except SystemExit as error:
        status = error.code
    if output.exists():
        result = json.loads(output.read_text())
        result["driver_identity"] = {"path": Path(__file__).name,
            "sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "mechanism": "Replace only the protocol object/path before calling unchanged reference.main; all original failed results retained.",
            "prior_protocol_sha256": hashlib.sha256((here/"adaptive_cycle_protocol_v1.json").read_bytes()).hexdigest(),
            "prior_result_sha256": hashlib.sha256((here/"adaptive_cycle_reference_v1.json").read_bytes()).hexdigest()}
        output.write_text(json.dumps(result, indent=2, allow_nan=False)+"\n")
    if status:
        raise SystemExit(status)


if __name__ == "__main__":
    main()
