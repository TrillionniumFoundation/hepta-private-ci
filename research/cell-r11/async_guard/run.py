"""Default run verifies all outputs. --generate updates the frozen projection."""
import argparse
import json
import tempfile
from pathlib import Path

from core import CAP, TTL, HERE, build, sha
from replay import run
from contention import check


def main():
    if not __debug__:
        raise SystemExit("Run without -O")
    parser = argparse.ArgumentParser()
    parser.add_argument("--generate", action="store_true")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(dir=HERE, prefix=".run-") as tmp:
        root = Path(tmp)
        f, checks = build(root, root)
        host_tests = check(f, root)
        result = run(f)
        result.update(host_tests=host_tests, cap=CAP, deadline=TTL, exhaustive=checks,
                      native_sha256=sha(root / "native.json"))
        print(json.dumps(result["totals"], indent=2))
        (root / "results.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
        for name in ("reserve.hepta", "receipt.hepta", "native.json", "results.json"):
            expected = HERE / name
            actual = (root / name).read_bytes()
            if args.generate:
                expected.write_bytes(actual)
            assert actual == expected.read_bytes(), name


if __name__ == "__main__":
    main()
