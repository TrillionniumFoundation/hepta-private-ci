"""Bootstrap the frozen project and exact existing ledger sources."""
import argparse
from pathlib import Path
import sys


def main():
    if sys.flags.optimize != 0:
        raise ValueError("nonoptimized_control_entry_required")
    parser = argparse.ArgumentParser()
    for name in ("sources", "sources-sha256", "compiled-build", "build-pin", "risk-source", "out"):
        parser.add_argument("--"+name, required=True)
    args = parser.parse_args()
    repository = Path(__file__).absolute().parents[5]
    risk = Path(args.risk_source)
    if not risk.is_absolute() or not repository.is_absolute():
        raise ValueError("absolute_control_import_roots")
    sys.path.insert(0, str(repository))
    sys.path.insert(0, str(risk))
    from research.cell_federation.dynamic_circuit.feedback_gain.online_head_owner.control_binding_v1 import (
        frozen, install_fence, manifest, require_fence)
    sources = manifest(args.sources, args.sources_sha256)
    if Path(sources["repository"]) != repository or Path(sources["risk_source_directory"]) != risk:
        raise ValueError("frozen_control_import_roots_differ")
    before = frozen(sources)
    if not before["unchanged"]:
        raise ValueError("sources_changed_before_control_import")
    install_fence()
    from research.cell_federation.dynamic_circuit.feedback_gain.online_head_owner.qualify_controls_v1 import run
    try:
        return run(args, sources, before)
    finally:
        require_fence()


if __name__ == "__main__":
    raise SystemExit(main())
