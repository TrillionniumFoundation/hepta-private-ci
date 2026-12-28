#!/usr/bin/env python3
"""Project reviewed spelling exceptions without changing or exempting other text.

The official Codespell action checks the ordinary checkout and these projected
files in one invocation. Only exact original paths are skipped in the checkout;
no global word or line exception is passed to the checker.
"""

import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import sys


REVIEWED_MANIFEST_SHA256 = (
    "754c26abc8d95c984161ff68c5a9254e97e751d409d1c0939bde1f7c522dff5f"
)


def git_blob_id(raw: bytes) -> str:
    """Match the recorded Git object identity of the exact checkout bytes."""
    header = b"blob " + str(len(raw)).encode("ascii") + b"\0"
    return hashlib.sha1(header + raw).hexdigest()


def project_reviewed(repo_root: Path, manifest_path: Path, output_dir: Path) -> dict:
    repo_root = repo_root.resolve(strict=True)
    destination = output_dir.resolve()
    if destination.is_relative_to(repo_root) or destination.exists():
        raise ValueError("projection requires a new directory outside the checkout")
    manifest_bytes = manifest_path.read_bytes()
    if hashlib.sha256(manifest_bytes).hexdigest() != REVIEWED_MANIFEST_SHA256:
        raise ValueError("review manifest identity changed; a new review is required")
    manifest = json.loads(manifest_bytes)
    if set(manifest) != {"version", "reviewed_head", "baseline", "entries"}:
        raise ValueError("review manifest fields")
    if manifest["version"] != 1 or not isinstance(manifest["entries"], list):
        raise ValueError("review manifest version or entries")

    seen, projected, skipped = set(), [], []
    binary_count, line_count = 0, 0
    for entry in manifest["entries"]:
        if set(entry) != {"path", "git_blob", "kind", "reason", "lines"}:
            raise ValueError("review entry fields")
        name = entry["path"]
        if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9_.+/-]+", name):
            raise ValueError("review paths must be literal paths without glob syntax")
        relative = PurePosixPath(name)
        if (
            relative.is_absolute()
            or ".." in relative.parts
            or ".git" in relative.parts
            or relative.as_posix() != name
            or name in seen
        ):
            raise ValueError("duplicate or invalid review path")
        seen.add(name)
        source = repo_root / name
        if source.resolve(strict=True) != source or not source.is_file():
            raise ValueError(
                "review source must be a regular file without symbolic links"
            )
        raw = source.read_bytes()
        if git_blob_id(raw) != entry["git_blob"]:
            raise ValueError(f"reviewed source identity changed: {name}")
        skipped.append("./" + name)
        if entry["kind"] == "binary":
            if entry["lines"] or not re.search(r"\.zip\.part-?\d+$", name):
                raise ValueError("binary exceptions are exact reviewed ZIP fragments")
            binary_count += 1
            continue
        if entry["kind"] != "text" or not entry["lines"]:
            raise ValueError("text review requires explicit original lines")
        lines = raw.decode("utf-8").splitlines(keepends=True)
        previous = 0
        for line in entry["lines"]:
            if set(line) != {"number", "sha256"}:
                raise ValueError("reviewed line fields")
            number = line["number"]
            if type(number) is not int or not previous < number <= len(lines):
                raise ValueError(
                    "reviewed lines must be ordered distinct valid positions"
                )
            previous = number
            original = lines[number - 1]
            body = original.rstrip("\r\n")
            if hashlib.sha256(body.encode("utf-8")).hexdigest() != line["sha256"]:
                raise ValueError(f"reviewed original line changed: {name}:{number}")
            lines[number - 1] = original[len(body) :]
            line_count += 1
        projected.append((relative, "".join(lines).encode("utf-8")))

    # Validate every identity before creating any projection file.
    destination.mkdir(parents=True, exist_ok=False)
    for relative, raw in projected:
        target = destination / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as stream:
            stream.write(raw)
    return {
        "projected_text_files": len(projected),
        "reviewed_binary_files": binary_count,
        "reviewed_lines": line_count,
        "skip": ",".join(skipped),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--repo-root", type=Path, default=Path(__file__).resolve().parent.parent
    )
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--github-output", type=Path)
    args = parser.parse_args()
    try:
        result = project_reviewed(args.repo_root, args.manifest, args.output_dir)
        if args.github_output is not None:
            with args.github_output.open("a", encoding="utf-8") as stream:
                stream.write("skip=" + result["skip"] + "\n")
    except (OSError, ValueError, TypeError, KeyError) as error:
        print(f"Reviewed spelling scope rejected: {error}", file=sys.stderr)
        return 1
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
