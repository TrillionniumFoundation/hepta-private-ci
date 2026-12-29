#!/usr/bin/env python3
"""Small format/immutability verification; no model, target or training calls."""
import argparse
import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile

import build_delivery_report as builder


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--commit", required=True, type=builder.commit_argument)
    args = ap.parse_args()
    source = builder.REPORT_DIR / builder.CHAPTERS[0]
    base = builder.REPOSITORY
    prefix = source.parent.relative_to(builder.REPO_ROOT).as_posix()
    file_url = base + "/blob/" + args.commit + "/" + prefix + "/02_MODEL_ZH.md#example"
    directory_url = base + "/tree/" + args.commit + "/experiments/multimodal_output_portfolio/"
    sample = (
        '# Chapter\n\n## Section\n'
        '[file](02_MODEL_ZH.md#example "label")\n'
        '[directory](../)\n'
        '[fixed](https://example.org/already-fixed?q=1#part)\n'
        '`[inline](unmodified.md)`\n'
        '[ref]: 02_MODEL_ZH.md#example "reference title"\n'
        '```python\n# code comment\n## still code\n[code](unmodified.md)\n```\n'
        '~~~text\n# other fence\n~~~\n'
        'Setext title\n===\n'
    )
    result = builder.render_chapter(sample, source, args.commit)
    assert result.startswith("## Chapter\n\n### Section\n")
    assert '[file](' + file_url + ' "label")' in result
    assert '[directory](' + directory_url.rstrip("/") + ')' in result
    assert '[fixed](https://example.org/already-fixed?q=1#part)' in result
    assert '`[inline](unmodified.md)`' in result
    assert '[ref]: ' + file_url + ' "reference title"' in result
    assert '```python\n# code comment\n## still code\n[code](unmodified.md)\n```' in result
    assert '~~~text\n# other fence\n~~~' in result
    assert '## Setext title\n' in result
    originals = {name: (builder.REPORT_DIR / name).read_bytes() for name in builder.CHAPTERS}
    document = builder.build_document(args.commit)
    for name, raw in originals.items():
        assert (builder.REPORT_DIR / name).read_bytes() == raw
        assert builder.render_chapter(raw.decode(), builder.REPORT_DIR / name, args.commit) in document
        assert hashlib.sha256(raw).hexdigest() in document
    assert document.startswith("# " + builder.TITLE + "\n")
    with tempfile.TemporaryDirectory(prefix="hepta_delivery_format_check_") as directory:
        draft = Path(directory) / "DRAFT_NOT_FINAL.md"
        command = [sys.executable, "-B", str(builder.REPORT_DIR / "build_delivery_report.py"),
                   "--commit", args.commit, "--output", str(draft)]
        completed = subprocess.run(command, check=True, capture_output=True, text=True)
        assert completed.stdout.strip() == str(draft)
        assert draft.read_text() == document
        duplicate = subprocess.run(command, capture_output=True, text=True)
        assert duplicate.returncode != 0 and draft.read_text() == document
        relative = subprocess.run(command[:-1] + ["relative.md"], cwd=directory,
                                  capture_output=True, text=True)
        assert relative.returncode != 0 and not (Path(directory) / "relative.md").exists()
    for invalid in ("main", args.commit[:7], "g" * 40):
        try:
            builder.commit_argument(invalid)
        except argparse.ArgumentTypeError:
            pass
        else:
            raise AssertionError("Nonexact commit accepted")
    print("PASS: relative file/directory/reference links; fixed external/inline/fenced code; "
          "heading demotion; all five immutable chapters; exact-commit and absolute create-only CLI.")
    print("This is a format validation. Its temporary draft is not the final report and was removed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
