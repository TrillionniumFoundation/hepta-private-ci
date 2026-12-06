"""Prepare a fresh CPU fixture for the explicit signed-worker integration test.

The request reuses the original two-cell numerical fixture and its V2 clock DTO
test helper. This prepares test data; it does not qualify the native clock
planner, publish a model, register a production provider, or start a worker.
Run the ignored Rust test separately with HEPTA_HCSN_SIGNED_WORKER_ROOT.
"""

import argparse
import hashlib
import json
from pathlib import Path
import sys

import torch

from .handoff import runtime_tuple
from .supervisor_store import initialize, write_new
from .test_joint_graph import fixture
from .test_training_state import bind_initialization

REPO = Path(__file__).resolve().parents[2]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    root = args.output
    if sys.platform != "linux" or not root.is_absolute() or root.parent.resolve(strict=True) != root.parent:
        parser.error("--output requires a canonical absolute path with an existing parent on Linux")
    root.mkdir(mode=0o700)
    torch.set_num_threads(1)
    model, request, inputs, _, _ = fixture(root)
    bind_initialization(request, model.initial_state(inputs), "fresh")
    write_new(root / "request.json", request)
    store = root / "supervisor-store"
    initialize(store)
    python = Path(sys.executable)
    supervisor = REPO / "qualification/hcsn_training/supervisor.py"
    write_new(root / "supervisor-config.json", {
        "python_executable": str(python),
        "python_sha256": hashlib.sha256(python.read_bytes()).hexdigest(),
        "repository_root": str(REPO),
        "supervisor_sha256": hashlib.sha256(supervisor.read_bytes()).hexdigest(),
        "durable_root": str(store),
    })
    evidence = {
        "schema_version": 1,
        "source_fixture_commit": "4e0d61392bf9b1870d882588009cc76e454958e1",
        "fixture_inputs": "test_joint_graph.fixture and test_training_state.bind_initialization",
        "request_schema": request["schema_version"],
        "request_file_sha256": hashlib.sha256((root / "request.json").read_bytes()).hexdigest(),
        "base_checkpoint_sha256": hashlib.sha256((root / "base.pt").read_bytes()).hexdigest(),
        "runtime_tuple": runtime_tuple("torch.float64"),
        "cpu_threads": torch.get_num_threads(),
        "native_clock_planner_exercised": False,
        "worker_started": False,
        "production_registration": False,
        "production_adoption": False,
    }
    write_new(root / "fixture-preparation.json", evidence)
    print(json.dumps({"fixture_root": str(root), **evidence}, sort_keys=True))


if __name__ == "__main__":
    main()
