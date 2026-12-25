"""Run the unchanged cycle computation under a separately qualified negative domain."""
import hashlib
import json
from pathlib import Path
import sys

import adaptive_cycle_reference as reference


def main():
    here = Path(__file__).resolve().parent
    reference.P_PATH = here / "adaptive_cycle_protocol_v3.json"
    reference.P = json.loads(reference.P_PATH.read_text())
    admission = reference.P["amendment"]
    qualification_path = here/admission["qualification_file"]
    assert hashlib.sha256(qualification_path.read_bytes()).hexdigest() == admission["qualification_sha256"]
    qualification = json.loads(qualification_path.read_text())
    assert qualification["status"] == "pass" and all(qualification["checks"].values())
    for name, digest in qualification["sources"].items():
        assert hashlib.sha256((here/name).read_bytes()).hexdigest() == digest
    output = Path(sys.argv[sys.argv.index("--output")+1])
    status = 0
    try:
        reference.main()
    except SystemExit as error:
        status = error.code
    if output.exists():
        result = json.loads(output.read_text())
        result["driver_identity"] = {"path": Path(__file__).name,
            "sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "negative_qualification_sha256": admission["qualification_sha256"],
            "mechanism": "Unchanged numerical program; separate research protocol admits [-.2,.3]. Prior failures and old production guard remain intact."}
        output.write_text(json.dumps(result, indent=2, allow_nan=False)+"\n")
    if status:
        raise SystemExit(status)


if __name__ == "__main__":
    main()
