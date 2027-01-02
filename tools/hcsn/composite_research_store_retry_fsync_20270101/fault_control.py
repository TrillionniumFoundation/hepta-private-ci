"""Explicit test-only pre-replace failure; no model forward or task sampling."""
import argparse
from pathlib import Path
from unittest.mock import patch

from bundle_io import document, regular_bytes, write_new
from research_store import ResearchStore


def main():
    parser = argparse.ArgumentParser()
    for name in ("store", "request", "evidence", "output"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    store = ResearchStore(args.store)
    if store.snapshot()["mode"] != "test_only":
        raise ValueError("fault injection is restricted to test-only stores")
    before = regular_bytes(Path(args.store) / "state.json")
    caught = None
    try:
        with patch("research_store.os.replace", side_effect=OSError("test-only failure before atomic replace")):
            store.apply(document(regular_bytes(args.request)), evidence_path=args.evidence)
    except OSError as exc:
        caught = str(exc)
    result = dict(test_only=True, injected_error=caught,
                  state_unchanged=regular_bytes(Path(args.store) / "state.json") == before,
                  pending_files_retained=sorted(path.name for path in Path(args.store).glob("state.pending.*")),
                  actual_model_calls=0, new_independent_samples=0)
    write_new(args.output, result)
    return 0 if caught and result["state_unchanged"] and result["pending_files_retained"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
