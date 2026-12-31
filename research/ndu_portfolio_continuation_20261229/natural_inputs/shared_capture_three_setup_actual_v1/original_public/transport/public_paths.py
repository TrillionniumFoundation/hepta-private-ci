"""Closed public path policy copied from the frozen three-member qualification metadata."""
from fnmatch import fnmatchcase
from pathlib import PurePosixPath

def normalized(name):
    p = PurePosixPath(name)
    if not name or p.is_absolute() or ".." in p.parts or str(p) != name:
        raise ValueError("canonical relative path required")
    return p.parts

def make_paths(science_files, transport_names, policy):
    if (policy["schema"] != "hepta.copy-three-public-output-policy.v1"
            or policy["default"] != "PRIVATE"
            or policy["cannot_include_tensor_or_raw_payload"] is not True
            or policy["files_collected_only_if_actually_exist"] is not True):
        raise ValueError("exact declared qualification public policy required")
    exact = {"science_repo/" + row["relative_path"] for row in science_files}
    exact.update("transport/" + name for name in transport_names)
    exact.update(("RUN_FREEZE.json", "PREPARATION_RECEIPT.json", "SUPERVISOR_COMMAND.json",
                  "SUPERVISION_RECEIPT.json", "science.stdout.log", "science.stderr.log",
                  "supervisor.stdout.log", "supervisor.stderr.log"))
    exact.update("results/" + name for name in policy["public_exact"])
    for directory, names in policy["public_by_fixed_directory"].items():
        exact.update("results/" + directory + "/" + name for name in names)
    numeric = policy["public_numeric_native_files"]
    for directory in numeric["directories"]:
        exact.update("results/" + directory + "/" + name for name in numeric["names"])
    patterns = ["results/" + item for item in policy["public_fixed_metadata_patterns"]]
    fault = policy["fault_metadata_patterns"]
    patterns.extend("results/" + directory + "/" + pattern
                    for directory in fault["directories"] for pattern in fault["patterns"])
    for name in [*exact, *patterns]:
        normalized(name)
    return {"schema": "hepta.copy-three-closed-public-paths.v1", "exact": sorted(exact),
            "component_patterns": sorted(patterns), "default": "PRIVATE",
            "pattern_slashes_are_literal": True}

def permitted(name, allowed):
    parts = normalized(name)
    if (parts[0] == "private_inputs" or any(x in ("fresh_inputs", "model_assets") for x in parts)
            or parts[-1] == "BAD_BANK.json" or parts[-1].endswith((".pt", ".f32"))
            or ".sqlite3" in parts[-1]):
        return False
    if name in allowed["exact"]:
        return True
    # Equal component counts prohibit a wildcard from crossing a directory boundary.
    for pattern in allowed["component_patterns"]:
        other = normalized(pattern)
        if len(parts) == len(other) and all(fnmatchcase(a, b) for a, b in zip(parts, other)):
            return True
    return False
