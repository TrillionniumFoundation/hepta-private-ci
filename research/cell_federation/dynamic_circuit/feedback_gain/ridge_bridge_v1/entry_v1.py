"""Bootstrap only the source-bound bridge and exact existing risk modules."""
import argparse
from pathlib import Path
import sys


def main():
    if sys.flags.optimize != 0:
        raise ValueError("nonoptimized_bridge_entry_required")
    parser = argparse.ArgumentParser()
    for name in ("sources", "sources-sha256", "owner-build-path", "owner-pin",
                 "producer-build-path", "producer-pin", "risk-source", "out"):
        parser.add_argument("--"+name, required=True)
    args = parser.parse_args()
    repository = Path(__file__).absolute().parents[5]
    risk = Path(args.risk_source)
    if not risk.is_absolute() or not repository.is_absolute():
        raise ValueError("absolute_bridge_import_roots")
    sys.path.insert(0, str(repository))
    sys.path.insert(0, str(risk))
    from research.cell_federation.dynamic_circuit.feedback_gain.ridge_bridge_v1.binding_v1 import (
        frozen, install_fence, manifest, require_fence)
    sources = manifest(args.sources, args.sources_sha256)
    if Path(sources["repository"]) != repository or Path(sources["risk_source_directory"]) != risk:
        raise ValueError("frozen_bridge_import_roots_differ")
    before = frozen(sources)
    if not before["unchanged"]:
        raise ValueError("bridge_sources_changed_before_import")
    install_fence()
    from research.cell_federation.dynamic_circuit.feedback_gain.ridge_bridge_v1.qualify_v1 import run
    try:
        return run(args, sources, before)
    finally:
        require_fence()


if __name__ == "__main__":
    raise SystemExit(main())
