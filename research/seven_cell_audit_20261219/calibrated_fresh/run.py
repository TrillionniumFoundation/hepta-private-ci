"""Three separately invoked, externally pinned stages of the fresh comparison."""

import argparse
from pathlib import Path

from calibration_stage import calibrate
from confirmation_stage import confirm
from fit_stage import fit


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("fit", "calibrate", "confirm"))
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--protocol", type=Path)
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--candidate-seal-sha256")
    parser.add_argument("--calibration-seal-sha256")
    args = parser.parse_args()
    if args.stage == "fit":
        if args.protocol is None:
            parser.error("fit requires --protocol")
        fit(args.protocol, args.output, args.workers)
    elif args.stage == "calibrate":
        if not args.candidate_seal_sha256:
            parser.error("calibrate requires the external --candidate-seal-sha256 pin")
        calibrate(args.output, args.candidate_seal_sha256)
    else:
        if not args.candidate_seal_sha256 or not args.calibration_seal_sha256:
            parser.error("confirm requires both external stage pins")
        confirm(args.output, args.candidate_seal_sha256, args.calibration_seal_sha256)


if __name__ == "__main__":
    main()
