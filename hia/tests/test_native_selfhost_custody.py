"""Exercise selfhost custody against real artifacts and isolated byte changes."""
import argparse
import json
from pathlib import Path
import shutil
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import native_selfhost_custody as custody
from native_source_preparation import sha


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--artifacts", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    checks = []
    report = {"schema": "codex.hia.native-selfhost-custody-tests.v1",
              "passed": False, "skipped": 0, "checks": checks}
    try:
        original, admitted, inputs = custody.admit(args.artifacts)
        checks.append({"name": "complete-original-selfhost-bundle", "accepted": True})
        with tempfile.TemporaryDirectory(prefix="hia-selfhost-custody-") as temporary:
            artifacts = Path(temporary) / "artifacts"
            shutil.copytree(args.artifacts, artifacts)

            def damage(name, path, transform):
                before = path.read_bytes()
                try:
                    path.write_bytes(transform(before))
                    try:
                        custody.admit(artifacts)
                    except (RuntimeError, ValueError) as error:
                        checks.append({"name": name, "accepted": False, "reason": str(error)})
                    else:
                        raise AssertionError(name + " admitted changed or incompatible inputs")
                finally:
                    path.write_bytes(before)

            def change(field, value):
                def transform(raw):
                    data = json.loads(raw)
                    data[field] = value
                    return (json.dumps(data, indent=2) + "\n").encode()
                return transform

            report_path = artifacts / "build.json"
            damage("seed-only-is-not-selfhost", report_path, change("build_mode", "seed-only"))
            incomplete = dict(original["modules"])
            incomplete.pop("gaussian_pairwise_forecast")
            damage("omitted-locked-forecast", report_path, change("modules", incomplete))
            damage("unselected-source-CLI-claim", report_path,
                   change("native_producer_receipt_sha256", "0" * 64))
            damage("changed-B2-image", artifacts / "bootstrap/B2.image.bin",
                   lambda raw: bytes([raw[0] ^ 1]) + raw[1:])
            for name in ("gaussian_pairwise_frame", "gaussian_pairwise_forecast"):
                damage("changed-owned-receipt-" + name, artifacts / (name + ".owned.link"),
                       lambda raw: raw + b"\n")
            for name in ("fd_transfer", "fd_sync"):
                damage("changed-FD-receipt-" + name, artifacts / (name + ".link"),
                       lambda raw: raw + b"\n")
            damage("changed-FD-archive", artifacts / "libcodex_hia_fd_sync.a",
                   lambda raw: raw[:-1] + bytes([raw[-1] ^ 1]))
        if any(sha(path.read_bytes()) != digest for path, digest in inputs.items()):
            raise RuntimeError("original source or native artifacts changed during regression tests")
        report.update(passed=True, native_build=admitted,
                      build_report_sha256=inputs[args.artifacts.resolve() / "build.json"],
                      original_inputs_unchanged=True)
    finally:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({"passed": report["passed"], "checks": len(checks),
                      "report": str(args.report)}))


if __name__ == "__main__":
    main()
