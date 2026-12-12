"""Pure fixed table-format controls; do not invoke systemctl or create any unit."""
import json
from pathlib import Path
import sys

from cgroup_owner import require_unit_files_absent
from host_commands import require, save_json


def main():
    require(len(sys.argv) == 2, "one fresh result path")
    targets = ("heptaempty123a1.slice", "heptaempty123a1.service")
    cases = [
        ("valid_inventory", b"a.service enabled enabled\nb.slice static -\n", True),
        ("exact_name_not_prefix", b"heptaempty123a10.service disabled disabled\n", True),
        ("escaped_unit", b"dev-disk-by\\x2did.device static -\n", True),
        ("existing_service", b"heptaempty123a1.service disabled disabled\n", False),
        ("existing_slice", b"heptaempty123a1.slice static -\n", False),
        ("duplicate_unit", b"a.service disabled enabled\na.service enabled enabled\n", False),
        ("non_ascii", b"a\xff.service disabled enabled\n", False),
        ("missing_final_lf", b"a.service disabled enabled", False),
        ("missing_preset", b"a.service disabled\n", False),
        ("control_bytes", b"\x1b[0ma.service disabled enabled\n", False),
        ("blank_row", b"a.service disabled enabled\n\n", False),
        ("unknown_state", b"a.service unknown enabled\n", False),
        ("empty_inventory", b"", False),
        ("unchanged_output_bound", b"a" * (4 * 1024**2 + 1), False),
    ]
    outcomes = []
    for name, raw, accepted in cases:
        try:
            value = require_unit_files_absent(raw, targets)
        except (RuntimeError, UnicodeDecodeError) as error:
            require(not accepted, "unexpected pure inventory refusal: " + name)
            outcomes.append({"name": name, "status": "EXPECTED_REFUSAL", "error_type": type(error).__name__})
        else:
            require(accepted and value["exact_absent_targets"] == list(targets), "unexpected pure inventory admission: " + name)
            outcomes.append({"name": name, "status": "SCHEMA_ACCEPTED", "unit_files": value["unit_files"]})
    result = {"status": "PURE_UNIT_FILE_INVENTORY_CONTROLS_PASS", "controls_passed": len(outcomes),
              "outcomes": outcomes, "systemd_calls": 0, "task_calls": 0, "docker_calls": 0,
              "scope": "Synthetic table parsing only; no real unit absence or ownership established"}
    save_json(Path(sys.argv[1]), result)
    print(json.dumps(result))


if __name__ == "__main__":
    main()
