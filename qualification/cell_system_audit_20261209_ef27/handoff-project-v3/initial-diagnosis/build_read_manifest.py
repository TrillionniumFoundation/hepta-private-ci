#!/usr/bin/env python3
"""Hash source and already-existing logs; never import product modules."""

import hashlib
import json
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path


ROOT = Path(__file__).resolve().parent
REPO = ROOT.parent / "hepta-cell-observation-handoff-v2"
BASE = "3ade4c445f1994baae54ef4988320e32a5e3a98a"
ORIGINALS = ROOT.parent / "handoff_full_project_v3_originals_ef27/collected/originals"
READS = {
    "AGENTS.md": "Complete instructions read earlier in this workstream; reconsulted in this audit.",
    "codex-rs/hepta-agentd/tests/cell_head_artifact_publication.rs": "1-563",
    "codex-rs/hepta-agentd/tests/support/cell_head_artifact_memory.rs": "1-417",
    "codex-rs/hepta-agentd/tests/cognitive_product_e2e.rs": "1-125, 1480-1770",
    "codex-rs/hepta-agentd/tests/support/fleet.rs": "1-458",
    "codex-rs/hepta-agentd/tests/supervisord_product_e2e.rs": "1-370, 450-555, 699-773",
    "codex-rs/hepta-agentd/src/client.rs": "40-95, 640-787",
    "codex-rs/hepta-agentd/src/control.rs": "1-298",
    "codex-rs/hepta-agentd/src/state_control.rs": "1-140, 520-575, 670-745, 990-1048",
    "codex-rs/hepta-agentd/src/state.rs": "370-480 and complete working diff from BASE",
    "codex-rs/hepta-agentd/src/cognitive_current_cut_authority.rs": "75-225",
    "codex-rs/hepta-agentd/src/cognitive_current_cut_host.rs": "60-282, 315-370, 505-580",
    "codex-rs/hepta-agentd/src/cell_head_artifact_publication.rs": "65-105, 240-326",
    "codex-rs/hepta-agentd/src/cell_head_artifact_shadow.rs": "65-145",
    "codex-rs/hepta-contracts/src/authority_clock_host.rs": "1-208",
    "codex-rs/hepta-contracts/src/authority_frontier_file.rs": "20-90, 175-275, 320-413",
    "codex-rs/hepta-contracts/src/authority_lease.rs": "260-460, 560-635, 640-875, 1010-1065; schema field search",
    "codex-rs/hepta-supervisor/src/daemon_client.rs": "1-90, 235-320",
    "codex-rs/hepta-supervisor/src/daemon.rs": "100-555",
    "codex-rs/hepta-supervisor/src/daemon_protocol.rs": "MAX_SUPERVISORD_CONTROL_FRAME_BYTES definition search",
    "codex-rs/hepta-supervisor/src/supervisor.rs": "1200-1255",
    "codex-rs/hepta-supervisor/src/tick.rs": "30-215",
    "codex-rs/hepta-supervisor/src/unix.rs": "health/control IO timeout and probe searches only",
    "codex-rs/hepta-supervisor/src/unix_process.rs": "1-116",
    "codex-rs/hepta-agent-protocol/src/lib.rs": "MAX_CONTROL_FRAME_BYTES definition search",
    "codex-rs/hepta-automation/src/store.rs": "create/list/cancel/SqliteConfig symbol searches only",
    "codex-rs/.config/nextest.toml": "1-125",
    "justfile": "74-94",
}


def git(*args):
    return subprocess.check_output(["git", "-C", str(REPO), *args])


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    assert git("rev-parse", "HEAD").decode().strip() == BASE
    sources = []
    for name, read in READS.items():
        data = (REPO / name).read_bytes()
        original = git("show", f"{BASE}:{name}")
        sources.append({
            "path": name,
            "local_path": str(REPO / name),
            "bytes": len(data),
            "sha256": sha(data),
            "base_commit": BASE,
            "base_git_blob": git("rev-parse", f"{BASE}:{name}").decode().strip(),
            "base_sha256": sha(original),
            "same_bytes_as_base": data == original,
            "semantic_read_scope": read,
        })
    source_manifest_path = REPO / "qualification/cell-observation-handoff-v2-20261209/build-revision-v3/SOURCE_MANIFEST.json"
    v3 = json.loads(source_manifest_path.read_text())
    expected = []
    for row in v3["sources"]:
        path = REPO / row["path"]
        current = sha(path.read_bytes())
        expected.append({"path": row["path"], "role": row["role"], "v3_candidate_sha256": row["candidate_sha256"], "local_sha256": current, "local_matches_v3_manifest": current == row["candidate_sha256"]})
    raw = []
    for path in sorted(ORIGINALS.iterdir()):
        if path.is_file():
            data = path.read_bytes()
            raw.append({"path": str(path), "bytes": len(data), "sha256": sha(data)})
    xml = ET.parse(ORIGINALS / "native-agentd-project-v3.junit.xml").getroot()
    cases = list(xml.iter("testcase"))
    failures = []
    for case in cases:
        outcomes = [entry for entry in case if entry.tag in ("failure", "error")]
        if outcomes:
            failures.append({"attributes": case.attrib, "outcomes": [{"tag": entry.tag, "attributes": entry.attrib, "text": entry.text} for entry in outcomes]})
    stderr = (ORIGINALS / "native-agentd-project-v3-tests.stderr").read_text()
    summary = [line for line in stderr.splitlines() if "Summary [" in line]
    assert len(cases) == 406 and len(failures) == 3
    assert len(summary) == 1 and "403 passed" in summary[0] and "9 skipped" in summary[0]
    run = json.loads((ORIGINALS / "native-agentd-project-v3.result.json").read_text())
    result = {
        "schema": "hepta.agentd-three-failures.read-manifest.v1",
        "base_commit": BASE,
        "source_tree_is_clean": not bool(git("status", "--porcelain")),
        "source_semantic_inspection_is_scoped": True,
        "full_file_hashes_do_not_claim_every_line_semantically_audited": True,
        "sources": sources,
        "handoff_v3_manifest": {"path": str(source_manifest_path), "sha256": sha(source_manifest_path.read_bytes()), "local_file_comparison": expected},
        "fullproject_originals": raw,
        "junit_attributes": xml.attrib,
        "executed_cases": len(cases),
        "executed_passed": len(cases) - len(failures),
        "failures": failures,
        "nextest_summary": summary[0],
        "nextest_separately_skipped": 9,
        "junit_skipped": int(xml.attrib["skipped"]),
        "run_stages": run["stages"],
        "run_source_before": run["source_diff_sha256"],
        "run_source_after": run["source_after_sha256"],
        "pinned_cli": run["pinned_cli"],
        "new_behavior_tests": 0,
        "new_owner_model_execution": 0,
    }
    (ROOT / "READ_MANIFEST.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({"source_files": len(sources), "unchanged_source_files": sum(s["same_bytes_as_base"] for s in sources), "executed_cases": len(cases), "failed": len(failures), "read_manifest_sha256": sha((ROOT / "READ_MANIFEST.json").read_bytes())}))


if __name__ == "__main__":
    main()
