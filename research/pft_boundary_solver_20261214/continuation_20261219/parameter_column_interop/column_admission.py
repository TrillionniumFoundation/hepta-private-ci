"""Read-only predecessor, source, and resource-identity admission."""
from pathlib import Path
import time

import column_wire as wire


def sources(root, expected):
    raw = wire.read(root / "EXECUTION_SOURCE_FREEZE.json", 32768)
    wire.need(wire.sha(raw) == expected, "execution_freeze_changed")
    manifest = wire.parse(raw)
    for name, digest in manifest["files"].items():
        wire.need(wire.sha(wire.read(root / name, 262144)) == digest, "source_changed_" + name)
    return manifest


def predecessor(protocol):
    started, cpu = time.monotonic(), time.process_time()
    values, identities = {}, {}
    for name, spec in protocol["predecessor_files"].items():
        raw = wire.pinned(Path(spec["path"]), spec)
        values[name] = wire.parse(raw)
        identities[name] = spec
    chain, science, registration = (values[name] for name in ("chain", "science", "registration"))
    binding = protocol["registered_binding"]
    wire.need(chain["status"] == science["status"] == "completed"
              and science["solution"]["complete"] is True
              and science["solution"]["numerical_converged"] is True
              and science["unknown_replayed"] is False, "predecessor_not_completed")
    wire.need(chain["scientific_result"]["sha256"] == identities["science"]["sha256"]
              and chain["registration"] == registration, "predecessor_terminal_relation")
    wire.need(registration["current_cpu_admission"]["binding"] == binding
              and all(chain["original_identity"][key] == value for key, value in binding.items())
              and registration["provision_key"] == protocol["provision_key"], "predecessor_binding_identity")
    bind = wire.parse(values["bind"]["stdout"].encode())
    bound_identity = {key: bind.get(key) for key in ("profile_hash", "endpoint", "kernel_id")}
    bound_identity["session_id"] = bind.get("client_session_id")
    wire.need(bind["phase"] == "bound" and bind["owned_runtime"] is True and bind["owned_kernel"] is True
              and bind["key"] == protocol["provision_key"]
              and bound_identity == binding
              and bind["bound_resource_contract_sha256"] == protocol["resource_contract_sha256"],
              "registered_bind_receipt")
    wire.need(registration["bind_receipt"] == identities["bind"], "registration_bind_source")
    collection = values["collection"]
    wire.need(collection["status"] == collection["scientific_terminal_status"] == "completed"
              and collection["admission"]["chain_terminal"]["sha256"] == identities["chain"]["sha256"]
              and collection["admission"]["science_terminal"]["sha256"] == identities["science"]["sha256"]
              and collection["admission"]["registration_sha256"] == identities["registration"]["sha256"],
              "quiescent_collection_identity")
    for folder in (Path(identities["chain"]["path"]).parent, Path(identities["science"]["path"]).parent):
        wire.need(not (folder / "STOPPED.json").exists(), "conflicting_predecessor_terminal")
    pid = protocol["predecessor_outer_pid"]
    proc = Path("/proc") / str(pid) / "stat"
    try:
        with proc.open("rb") as stream:
            raw = stream.read(8193)
    except FileNotFoundError:
        raw = None
    if raw is not None:
        wire.need(len(raw) <= 8192, "proc_stat_extent")
        wire.need(raw.rsplit(b")", 1)[1].split()[0] == b"Z", "old_or_reused_pid_not_quiescent")
        observation = {"pid": pid, "state": "zombie_nonwriter", "stat_sha256": wire.sha(raw)}
    else:
        observation = {"pid": pid, "state": "proc_entry_absent"}
    for name in ("protected_result", "protected_core"):
        wire.need(values[name]["protocol_completed"] is True and values[name]["joint_boundary_solved"] is True
                  and values[name]["parent_restored"] is True, "protected_reference_not_qualified")
    return {"files": identities, "registered_binding": binding, "original_outer": observation,
        "v7_successful_cloud_jobs": science["cost"]["known_successful_cloud_jobs"],
        "current_binding_still_requires_fresh_inspect_key": True,
        "wall_seconds": time.monotonic() - started, "cpu_seconds": time.process_time() - cpu,
        "provider_calls": 0, "historical_arrays_materialized": 0}


def tree_bytes(root):
    total, count = 0, 0
    for path in root.rglob("*"):
        wire.need(not path.is_symlink(), "output_symlink")
        if path.is_file():
            count += 1
            total += path.stat().st_size
    wire.need(count <= 2048, "output_file_count")
    return total


class BudgetedRunner:
    """Reuse the qualified runner; reserve space for its bounded evidence copies."""
    def __init__(self, runner, root, limit):
        self.runner, self.root, self.limit = runner, root, limit

    @property
    def receipts(self):
        return self.runner.receipts

    @property
    def last_receipt(self):
        return self.runner.last_receipt

    def run(self, stage, argv, context, wall, memory, cpu):
        wire.need(len(wire.canonical({"argv": argv, "context": context})) < 65536, "command_metadata_extent")
        wire.need(tree_bytes(self.root) + 8388608 <= self.limit, "output_budget_before_command")
        try:
            return self.runner.run(stage, argv, context, wall, memory, cpu)
        finally:
            wire.need(tree_bytes(self.root) <= self.limit, "output_budget_after_command")
