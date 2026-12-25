import argparse
from pathlib import Path

from package_followup import MEMBERS, RUNNER, build


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    members = MEMBERS + ("STRATIFIED_PROTOCOL.md", "stratified_objective.py", "stratified_pilot.py",
                         "test_stratified_objective.py")
    runner = RUNNER.replace("import followup_pilot\n", "import stratified_pilot\n").replace(
        "result = followup_pilot.run(", "result = stratified_pilot.run(").replace(
        "followup_artifacts.tar.gz", "stratified_artifacts.tar.gz")
    build(parser.parse_args().output, members=members, runner=runner)
