"""Apply the complete additive QVI implementation and permanent regression files.

Every destination is checked against its pinned-main or already-patched SHA256
before any write. Existing unrelated changes, symbolic links and unknown files
are refused. This never commits, publishes, activates or changes a runtime gate.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent
MAIN = "494689d10dde0883f9140b9ed6c42f1c97833fac"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkout", type=Path, required=True)
    parser.add_argument("--check", action="store_true", help="Only validate and report pending writes")
    args = parser.parse_args()
    root = args.checkout.resolve()
    observed = subprocess.check_output(
        ["git", "-C", str(root), "rev-parse", MAIN + "^{commit}"], text=True
    ).strip()
    if observed != MAIN:
        raise ValueError("Pinned main Git object is required")
    patch = HERE.parent / "native_integration_patch"
    identities = json.loads((patch / "SOURCE_IDENTITY.json").read_text())
    pending = []
    unchanged = []
    for relative, record in identities["files"].items():
        parts = Path(relative).parts
        if Path(relative).is_absolute() or ".." in parts or parts[0] != "codex-rs":
            raise ValueError("Invalid patch path: " + relative)
        raw = (patch / relative).read_bytes()
        if sha(raw) != record["patched_sha256"]:
            raise ValueError("Research patch source hash mismatch: " + relative)
        destination = root / relative
        if any(parent.is_symlink() for parent in [destination, *destination.parents] if parent != root.parent):
            raise ValueError("Symbolic destination is not allowed: " + relative)
        if destination.exists():
            current = sha(destination.read_bytes())
            if current == record["patched_sha256"]:
                unchanged.append(relative)
                continue
            if current != record["base_sha256"]:
                raise ValueError("Refusing unrelated existing change: " + relative)
        elif record["base_sha256"] is not None:
            raise ValueError("Missing pinned main source: " + relative)
        pending.append((relative, raw))
    if not args.check:
        for relative, raw in pending:
            destination = root / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(raw)
    print(json.dumps({
        "main": MAIN,
        "check_only": args.check,
        "pending_or_applied": [relative for relative, _ in pending],
        "already_identical": unchanged,
        "production_activation": False,
    }, indent=2))


if __name__ == "__main__":
    main()
