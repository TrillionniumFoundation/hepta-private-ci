"""Observe inherited loader state; refuse unsupported preload/audit settings."""
import os

class LoaderEnvironmentRejected(RuntimeError):
    def __init__(self, record):
        self.record = record
        super().__init__("nonempty inherited loader configuration refused: " + ", ".join(record["refused_variables"]))

def prepare_loader_environment(inherited, policy_directory, sqlite_directory):
    original = dict(inherited)
    observed = {name: {"present": name in original, "value": original.get(name)}
                for name in ("LD_PRELOAD", "LD_AUDIT", "LD_LIBRARY_PATH")}
    record = {"schema": "hepta.sqlite-bridge-loader-environment.v2",
              "inherited_loader_configuration": observed,
              "refused_variables": [name for name in ("LD_PRELOAD", "LD_AUDIT")
                                     if original.get(name) not in (None, "")],
              "preload_or_audit_removed": False, "children_started_by_this_check": 0}
    if record["refused_variables"]:
        record["status"] = "REFUSED_BEFORE_CHILD_START"
        raise LoaderEnvironmentRejected(record)
    components = [str(policy_directory), str(sqlite_directory)]
    if any(not item or os.pathsep in item or "\x00" in item for item in components):
        raise ValueError("explicit library directories must be representable without extra path entries")
    prefix = os.pathsep.join(components)
    prior = original.get("LD_LIBRARY_PATH")
    # Preserve a nonempty original value as an exact suffix. Empty/absent are
    # separately recorded above; appending a separator would invent a CWD entry.
    configured = prefix + (os.pathsep + prior if prior not in (None, "") else "")
    environment = dict(original)
    environment["LD_LIBRARY_PATH"] = configured
    record.update(status="ADMITTED_WITH_EXPLICIT_PREFIX", explicit_prefix_components=components,
        configured_ld_library_path=configured,
        inherited_nonempty_ld_library_path_preserved_as_exact_suffix=prior in (None, "") or configured.endswith(os.pathsep + prior),
        empty_or_absent_original_rule="record exact original; contribute no new empty directory entry",
        every_other_environment_entry_unchanged=all(environment.get(k) == v for k, v in original.items() if k != "LD_LIBRARY_PATH"),
        changed_environment_keys=["LD_LIBRARY_PATH"])
    return environment, record
