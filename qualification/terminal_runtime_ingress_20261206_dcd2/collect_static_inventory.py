#!/usr/bin/env python3
"""Collect exact-commit call-site evidence; this is not a Rust/runtime test."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess


QUERIES = {
    "shared_terminal_constructor": "SharedTerminalRuntimeBootstrapV1::new(",
    "shared_terminal_config_call": ".with_shared_terminal_runtime(",
    "intuition_product_constructor": "AgentdIntuitionPolicyHostV1::new_product(",
    "invocation_provider_references": "AgentdIntelligenceInvocationProviderV1",
    "invocation_provider_config_call": ".with_intelligence_invocation_provider(",
    "durable_capture_constructor": "NativeDurableTerminalLearningV1::new(",
    "durable_capture_driver_call": ".run_intelligence_with_durable_learning(",
    "turn_observation_attachment": ".with_observation_owner(",
    "turn_observation_constructor": "NativeTurnObservationOwnerV1::new(",
    "parameter_plasticity_submission": ".submit_parameter_plasticity_v1(",
    "topology_plasticity_submission": ".submit_topology_plasticity_v1(",
}

FILES = [
    "codex-rs/hepta-agentd/src/config.rs",
    "codex-rs/hepta-agentd/src/main.rs",
    "codex-rs/hepta-agentd/src/runtime.rs",
    "codex-rs/hepta-agentd/src/state.rs",
    "codex-rs/hepta-agentd/src/intelligence_ingress.rs",
    "codex-rs/hepta-agentd/src/intelligence_product.rs",
    "codex-rs/hepta-agentd/src/intuition_policy.rs",
    "codex-rs/hepta-agentd/src/intuition_policy_service.rs",
    "codex-rs/hepta-agentd/src/shared_terminal_runtime.rs",
    "codex-rs/hepta-agentd/src/shared_terminal_runtime_protocol.rs",
    "codex-rs/hepta-agentd/src/shared_terminal_cell.rs",
    "codex-rs/hepta-agentd/src/native_terminal_capture.rs",
    "codex-rs/hepta-agentd/src/plasticity_process_bootstrap.rs",
    "codex-rs/hepta-agent-protocol/src/lib.rs",
    "codex-rs/hepta-infer-worker-host/src/bin/hepta-infer-worker.rs",
    "codex-rs/hepta-infer-worker-host/src/native_cli.rs",
    "codex-rs/hepta-infer-worker-host/src/native_app_server.rs",
    "codex-rs/hepta-infer-worker-host/src/native_turn_capture.rs",
    "codex-rs/hepta-infer-worker-host/src/native_terminal_learning.rs",
    "codex-rs/hepta-infer-worker-host/src/native_terminal_durable_learning.rs",
    "codex-rs/hepta-infer-worker-host/src/native_terminal_observer_transport.rs",
    "codex-rs/hepta-infer-worker-host/src/final_use_authorizer.rs",
]


def git(*arguments):
    return subprocess.check_output(["git", *arguments])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--commit", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    commit = git("rev-parse", f"{args.commit}^{{commit}}").decode().strip()
    tree = git("rev-parse", f"{commit}^{{tree}}").decode().strip()
    all_paths = git("ls-tree", "-r", "--name-only", commit, "--", "codex-rs").decode().splitlines()
    rust_paths = [path for path in all_paths if path.endswith(".rs")]
    result = {
        "schema": "hepta.qualification.terminal-ingress-static-inventory.v1",
        "repository": "TrillionniumFoundation/hepta-private-ci",
        "source_commit": commit,
        "source_tree": tree,
        "scope": "All tracked codex-rs/**/*.rs at the exact source commit, including tests",
        "tracked_rust_paths": len(rust_paths),
        "method": "Exact fixed-string git grep; human review distinguishes definitions, calls and fixtures",
        "claims": {
            "static_inventory_only": True,
            "rust_executed_by_this_collector": False,
            "external_teacher_observed_by_this_collector": False,
            "absence_proved_outside_this_source_tree": False,
        },
        "queries": {},
        "sources": {},
    }
    for name, needle in QUERIES.items():
        command = ["git", "grep", "-n", "--no-color", "-F", "-e", needle, commit, "--", "codex-rs/**/*.rs"]
        completed = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)
        if completed.returncode not in (0, 1):
            raise RuntimeError(completed.stderr.decode())
        matches = []
        for row in completed.stdout.decode().splitlines():
            observed_commit, path, line, text = row.split(":", 3)
            if observed_commit != commit:
                raise RuntimeError("grep returned a different source identity")
            matches.append({"path": path, "line": int(line), "text": text})
        result["queries"][name] = {"needle": needle, "count": len(matches), "matches": matches}
    for path in FILES:
        data = git("show", f"{commit}:{path}")
        result["sources"][path] = {
            "git_blob_sha1": git("rev-parse", f"{commit}:{path}").decode().strip(),
            "sha256": hashlib.sha256(data).hexdigest(),
            "bytes": len(data),
            "lines": len(data.splitlines()),
        }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x") as stream:
        json.dump(result, stream, indent=2, ensure_ascii=False)
        stream.write("\n")
    print(json.dumps({"commit": commit, "tree": tree, "rust_paths": len(rust_paths),
                      "counts": {name: query["count"] for name, query in result["queries"].items()},
                      "output": str(args.output)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
