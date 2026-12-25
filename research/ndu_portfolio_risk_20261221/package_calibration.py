import argparse
from pathlib import Path

from package_followup import MEMBERS, RUNNER, build


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    members = MEMBERS + ("CALIBRATION_PROTOCOL.md", "calibration_pilot.py", "test_calibration_objective.py")
    runner = RUNNER.replace("import followup_pilot\n", "import calibration_pilot\n").replace(
        "result = followup_pilot.run(", "result = calibration_pilot.run(").replace(
        "followup_artifacts.tar.gz", "calibration_artifacts.tar.gz")
    build(parser.parse_args().output, members=members, runner=runner)
