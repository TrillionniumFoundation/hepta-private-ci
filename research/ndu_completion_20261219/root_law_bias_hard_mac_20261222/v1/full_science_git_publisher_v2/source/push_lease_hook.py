"""Git pre-push: check the server-advertised old object in the same handshake."""
import json
import os
from pathlib import Path
import re
import sys


def main():
    if not __debug__ or len(sys.argv) != 3 or sys.argv[1] != "origin":
        raise RuntimeError("hook_invocation")
    old = os.environ["HEPTA_S3_EXPECTED_OLD"]
    new = os.environ["HEPTA_S3_EXPECTED_NEW"]
    ref = os.environ["HEPTA_S3_EXPECTED_REF"]
    target = Path(os.environ["HEPTA_S3_HOOK_RECEIPT"])
    if (not re.fullmatch("[0-9a-f]{40}", old)
            or not re.fullmatch("[0-9a-f]{40}", new) or old == new
            or ref != "refs/heads/research/ndu-completion-control-20261219-ec2b"):
        raise RuntimeError("hook_expected_identity")
    raw = sys.stdin.buffer.read(4097)
    if len(raw) > 4096 or not raw.endswith(b"\n"):
        raise RuntimeError("hook_bounded_input")
    rows = raw.decode("ascii").splitlines()
    if len(rows) != 1:
        raise RuntimeError("hook_single_ref")
    fields = rows[0].split(" ")
    if (len(fields) != 4 or fields[0] != new or fields[1] != new
            or fields[2] != ref or fields[3] != old):
        raise RuntimeError("hook_exact_negotiated_old")
    if (not target.is_absolute() or target.parent.resolve(strict=True) != target.parent
            or target.name != "PUSH_NEGOTIATED_OLD.json"):
        raise RuntimeError("hook_owned_receipt")
    body = {"schema": "hepta.S3.pre-push.negotiated-old.v1",
            "old": old, "new": new, "ref": ref, "exact_server_advertised_old": True}
    data = (json.dumps(body, sort_keys=True, separators=(",", ":")) + "\n").encode("ascii")
    fd = os.open(target, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    directory = os.open(target.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        sys.stderr.write("pre_push_exact_old_rejected\n")
        raise SystemExit(1)
