"""Pin only existing fair-study data and the already-qualified ring library."""

import argparse
import json
from pathlib import Path
import platform

from inputs import inspect, sha


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fair-run", type=Path, required=True)
    parser.add_argument("--recovery-products", type=Path, required=True)
    parser.add_argument("--native-run", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    identity, _ = inspect(args.fair_run, args.recovery_products, args.native_run)
    report = dict(schema="hepta.ring-delay.fair-input-pins.v1", status="PINNED_NO_NATIVE",
                  native_calls=0, new_fits=0, new_random_data=False, identity=identity,
                  locations=dict(fair_run=str(args.fair_run.resolve()), recovery_products=str(args.recovery_products.resolve()),
                                 native_run=str(args.native_run.resolve())),
                  preparation=dict(python=platform.python_version(), platform=platform.platform()))
    raw = (json.dumps(report, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
    with args.output.open("xb") as stream:
        stream.write(raw)
    print(json.dumps(dict(status=report["status"], native_calls=0, input_pins_sha256=sha(raw),
                          input_pins_bytes=len(raw), original_scientific_files=200,
                          unique_native_sequences=8, planned_native_calls=2048, saved_capture_targets=160), sort_keys=True))


if __name__ == "__main__":
    main()
