"""Project complete durable runner status and stdout JSON from standard input only."""
import json
from pathlib import Path
import re
import runpy
import sys

verifier = runpy.run_path(str(Path(__file__).with_name("verify87.py")))
require = verifier["require"]
PLAN = verifier["PLAN"]
FIELDS = (
    "state", "exit_code", "timed_out", "cancelled", "automatic_retry",
    "log_bytes", "log_errors", "log_synced", "log_truncated",
    "output_complete", "output_durable", "terminal_publication_confirmed",
)
STAMP = re.compile(r" \d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")
PREFIXES = ("verified native", "prefix ready", "exit ", "progress ", "after [", "relay ValueError ")


def project(entries):
    require(set(entries) == set(PLAN), "exact run list")
    output = {}
    for name in PLAN:
        row = entries[name]
        status = {key: row["status"][key] for key in FIELDS}
        text = row["stdout"]
        require(isinstance(text, str) and len(text.encode()) == status["log_bytes"]["stdout"]["stored"],
                "all stdout pages, exactly once")
        records = [STAMP.sub("", line) for line in text.splitlines() if line.startswith(PREFIXES)]
        projected = {"status": status, "records": records}
        verifier["validate_launch"](name, projected)
        output[name] = projected
    verifier["check_launch_set"](output)
    return output


if __name__ == "__main__":
    print(json.dumps(project(verifier["js"](sys.stdin.buffer.read())), indent=2))
