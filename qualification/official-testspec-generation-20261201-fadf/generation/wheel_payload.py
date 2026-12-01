"""Verify wheel payload bytes after the fixed pip 24.3.1 installation mapping."""
from pathlib import Path, PurePosixPath


def verify_payload(member, wheel_bytes, root_scheme, paths, executable, filesystem_encoding, line_separator):
    parts = PurePosixPath(member).parts
    if not parts or member.startswith("/") or any(part in {".", ".."} for part in parts):
        raise ValueError("wheel member path")
    scheme = root_scheme
    relative = parts
    if parts[0].endswith(".data"):
        if len(parts) < 3 or parts[1] not in {"purelib", "platlib", "data", "scripts"}:
            raise ValueError("unsupported wheel installation transform: " + member)
        scheme = parts[1]
        relative = parts[2:]
    target = Path(paths[scheme]).joinpath(*relative)
    expected = wheel_bytes
    rewritten = scheme == "scripts" and wheel_bytes.startswith(b"#!python")
    if rewritten:
        # The pinned pip fix_script reads one binary line, replaces it, and
        # copies the remaining bytes unchanged; this includes CRLF/no-LF inputs.
        rest = wheel_bytes.partition(b"\n")[2]
        expected = b"#!" + executable.encode(filesystem_encoding) + line_separator.encode("ascii") + rest
    if not target.is_file():
        raise ValueError("installed wheel payload missing: " + member)
    actual = target.read_bytes()
    if actual != expected:
        raise ValueError("installed wheel payload differs: " + member)
    return target, actual, {"scheme": scheme, "shebang_rewritten": rewritten}
