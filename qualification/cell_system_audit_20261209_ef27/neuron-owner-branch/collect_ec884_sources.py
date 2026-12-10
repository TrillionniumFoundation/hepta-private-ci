#!/usr/bin/env python3
"""Copy exact immutable Git blobs for read-only analysis, including original evidence."""
import hashlib
import json
import pathlib
import subprocess

ROOT = pathlib.Path(__file__).resolve().parent
REPO = ROOT.parent / "hepta-private-ci"
REF = "ec8844c4a4e7ad89dd8b26ecf22407c174db07db"
QUALIFICATIONS = (
    "qualification/neuron_owner_ready_20261208/",
    "qualification/direct_neuron_delivery_20261209/",
    "qualification/preapproved_neuron_delivery_20261209/",
)
SOURCES = [
    "AGENTS.md",
    "codex-rs/hepta-agentd/src/neuron_canonical_bridge.rs",
    "codex-rs/hepta-agentd/src/neuron_canonical_ready.rs",
    "codex-rs/hepta-agentd/src/neuron_canonical_maintenance.rs",
    "codex-rs/hepta-agentd/src/intelligence_neuron_commit.rs",
    "codex-rs/hepta-agentd/src/intelligence_neuron_maintenance.rs",
    "codex-rs/hepta-agentd/src/intelligence_neuron_bridge_test_support.rs",
    "codex-rs/hepta-agentd/src/intelligence_neuron_bridge_tests.rs",
    "codex-rs/hepta-agentd/src/intelligence_staged.rs",
    "codex-rs/hepta-agentd/src/intelligence_staged_ports.rs",
    "codex-rs/hepta-agentd/src/intelligence_product.rs",
    "codex-rs/hepta-agentd/src/intelligence_product_runner.rs",
    "codex-rs/hepta-agentd/src/state.rs",
    "codex-rs/hepta-agentd/src/registered_software_runtime.rs",
    "codex-rs/hepta-agentd/src/registered_software_outcome.rs",
    "codex-rs/hepta-agentd/src/registered_software_process.rs",
    "codex-rs/hepta-agentd/src/plasticity_owner_evidence.rs",
    "codex-rs/hepta-agentd/src/plasticity_process_bootstrap.rs",
    "codex-rs/hepta-agentd/src/plasticity_runtime.rs",
    "codex-rs/hepta-agentd/src/plasticity_host.rs",
    "codex-rs/hepta-neuron/src/runtime.rs",
    "codex-rs/hepta-neuron/src/runtime_prepared.rs",
    "codex-rs/hepta-neuron/src/runtime_prepared_tests.rs",
    "codex-rs/hepta-neuron/src/runtime_output.rs",
    "codex-rs/hepta-neuron/src/journal.rs",
    "codex-rs/hepta-infer-worker-host/src/neuron_local_delivery.rs",
    "codex-rs/hepta-infer-worker-host/src/neuron_local_task.rs",
    "codex-rs/hepta-infer-worker-host/src/neuron_direct_process_tests.rs",
    "codex-rs/hepta-infer-worker-host/src/neuron_envelope_delivery.rs",
    "codex-rs/hepta-infer-worker-host/src/neuron_readout.rs",
    "codex-rs/hepta-infer-worker-host/src/neuron_authorizer.rs",
    "codex-rs/hepta-infer-worker-host/src/bin/hepta-neuron-envelope-service.rs",
    "codex-rs/hepta-infer-worker-host/src/bin/hepta-infer-worker.rs",
]

def git(*args):
    return subprocess.check_output(["git", *args], cwd=REPO)

tree = {}
for entry in git("ls-tree", "-rz", REF).split(b"\0"):
    if not entry:
        continue
    head, name = entry.split(b"\t", 1)
    mode, kind, oid = head.decode().split()
    tree[name.decode()] = (mode, kind, oid)

paths = sorted(set(SOURCES) | {p for p in tree if p.startswith(QUALIFICATIONS)})
rows = []
for path in paths:
    mode, kind, oid = tree[path]
    assert kind == "blob", (path, kind)
    data = git("show", REF + ":" + path)
    assert hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest() == oid
    destination = ROOT / "EC884_ORIGINALS" / path
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists():
        assert destination.read_bytes() == data, "Existing original differs: " + path
    else:
        destination.write_bytes(data)
    rows.append({"path": path, "mode": mode, "git_blob": oid, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()})
manifest = {"ref": REF, "method": "git show immutable object; exact Git blob SHA-1 recomputed before copy; original bytes retained without edits", "files": rows}
(ROOT / "EC884_SOURCE_COPY_MANIFEST.json").write_text(json.dumps(manifest, indent=2) + "\n")
print(json.dumps({"files": len(rows), "bytes": sum(r["bytes"] for r in rows), "manifest_sha256": hashlib.sha256((ROOT / "EC884_SOURCE_COPY_MANIFEST.json").read_bytes()).hexdigest()}, indent=2))
