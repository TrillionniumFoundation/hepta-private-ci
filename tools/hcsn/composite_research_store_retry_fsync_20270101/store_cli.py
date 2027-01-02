"""Explicit local research operations. No network or production mutation."""
import argparse
import sys

from bundle_io import canonical, document, regular_bytes, write_new
from cold_consumer import cold_replay
from research_store import ResearchStore


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=("create", "snapshot", "apply", "replay"))
    parser.add_argument("--store", required=True)
    parser.add_argument("--store-id", default="isolated-research")
    parser.add_argument("--mode", choices=("test_only", "qualified_research"), default="qualified_research")
    parser.add_argument("--request")
    parser.add_argument("--evidence")
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    try:
        store = (ResearchStore.create(args.store, args.store_id, mode=args.mode)
                 if args.command == "create" else ResearchStore(args.store))
        if args.command in ("create", "snapshot"):
            result = store.snapshot()
        elif args.command == "apply":
            result = store.apply(document(regular_bytes(args.request)), evidence_path=args.evidence)
        else:
            result = cold_replay(store)
        value = dict(ok=True, result=result)
        returncode = 0
    except Exception as exc:
        value = dict(ok=False, error=dict(type=type(exc).__name__, message=str(exc)),
                     failed_forward_counts=getattr(exc, "model_call_counts", {}),
                     active_bundle_kind=getattr(exc, "active_bundle_kind", None))
        returncode = 2
    write_new(args.output, value)
    sys.stdout.buffer.write(canonical(dict(ok=value["ok"], output=args.output)) + b"\n")
    return returncode


if __name__ == "__main__":
    raise SystemExit(main())
