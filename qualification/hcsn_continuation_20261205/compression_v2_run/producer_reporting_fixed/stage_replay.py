"""Stage the corrected producer and exact dependencies; never start an experiment."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil


HERE = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True,
                        help="New replay root; must not already exist. No numerical run occurs.")
    args = parser.parse_args()
    destination = args.output.resolve()
    seal = json.loads((HERE / "SOURCE_SEAL.json").read_text())
    for relative, expected in seal["sha256"].items():
        if hashlib.sha256((HERE / relative).read_bytes()).hexdigest() != expected:
            raise ArithmeticError("Repaired source identity mismatch: " + relative)
    source_array = HERE.parent / "normalized_flux/arrays.npz"
    expected_input = "36192439c6d11a3162274350f906371d472e80d579c66b59bca46a01422b7fb0"
    if hashlib.sha256(source_array.read_bytes()).hexdigest() != expected_input:
        raise ArithmeticError("Reference array identity mismatch")
    destination.mkdir(parents=True, exist_ok=False)
    producer = destination / "producer"
    producer.mkdir()
    for name in ("compress.py", "PROTOCOL.md", "CONSTRUCTION.md", "SOURCE_SEAL.json"):
        shutil.copy2(HERE / name, producer / name)
    flux = destination / "normalized_flux"
    flux.mkdir()
    for name in ("arrays.npz", "flux_operator.py"):
        shutil.copy2(HERE.parent / "normalized_flux" / name, flux / name)
    result = {"staged_root": str(destination), "producer": str(producer / "compress.py"),
              "scientific_execution_started": False,
              "outputs_if_separately_executed": [str(producer / "arrays.npz"),
                                                  str(producer / "results.json")]}
    (destination / "STAGING.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
