#!/usr/bin/env python3
"""Verify historical diagnostics and the current full-repository Codespell scan."""

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
import sys
import tempfile

LEDGER_DIGEST = "90ec56ca06f9d4c92a42b8771e6cd5b9b30f304626f1ab5985f4bb99014f1b57"
ADDENDUM_PATH = "scripts/codespell_frozen_evidence_addendum.json"
ADDENDUM_DIGEST = "eeeb7de9859265c46cc81bf08104d49da22f90ab6cd0d801ab43f8f63009d183"
FROZEN_COMMIT = "82655405824dbd8bd56d55fd86ae0d11ae35d849"
FROZEN_PREFIX = (
    "research/ndu_portfolio_continuation_20261229/continuous_ndu_portfolio_v2"
)
FROZEN_NAMES = {
    "CONDITIONAL_NDU_OPERATOR_V1_ZH.md",
    "source_history/v1/CONDITIONAL_NDU_OPERATOR_V1_ZH.md",
    "independent_review/INDEPENDENT_REVIEW_V1.json",
}
SCANNER_VERSION = "2.4.3"
CONFIG_BLOB = "a5ead6554ef995d6561ec33f8c064f4473b72462"
IGNORE_BLOB = "0da447f000de188776a33e770c2d2d77b37f97ee"
REVIEWED_CONFIG_PATH = "scripts/codespell_reviewed/.codespellrc"
REVIEWED_IGNORE_PATH = "scripts/codespell_reviewed/.codespellignore"
CURRENT_REVIEW_PATH = "scripts/codespell_current_scan_review.json"
CURRENT_REVIEW_DIGEST = (
    "e208498f3e66618ca5094f89a6a97d8865dd5138d1c97ed839bc3224d265e883"
)
C35_REVIEW_PATH = "scripts/codespell_c35_scan_review.json"
C35_REVIEW_COMMIT = "c35d156a427628d229815809c625285c86841741"
C35_REVIEW_DIGEST = "c8499d40baaf13011d72c96a9127d119c164edc6f6358c3a7a2014433898a343"
SKIP = (
    "./.git,"
    "./qualification/memory-cell-v6/evidence/v6-evidence.tar.xz.part035,"
    "./qualification/memory-cell-v6/native/evidence/fixture/cells/objects/"
    "0fd8928d6215dccda4a789cd4324625b05939e51923d3f8d84c37e705317bf32,"
    "./qualification/memory-cell-v6/native/evidence/fixture/cells/objects/"
    "b62a4134a9028ef33b6a06959a4d4aed149806bafcc1f42ffeca699e06398704"
)
HEX40 = re.compile(r"[0-9a-f]{40}\Z")
HEX64 = re.compile(r"[0-9a-f]{64}\Z")
DIAGNOSTIC = re.compile(
    r"(?P<path>.+):(?P<line>[1-9][0-9]*): "
    r"(?P<token>[^\s]+) ==> (?P<suggestion>.+)\Z"
)


def canonical_path(value):
    if not isinstance(value, str) or not value or "\\" in value:
        raise ValueError("invalid repository-relative path")
    path = PurePosixPath(value)
    if (
        path.is_absolute()
        or ".." in path.parts
        or path.as_posix() != value
        or any(ord(ch) < 32 for ch in value)
    ):
        raise ValueError("noncanonical repository-relative path")
    return value


def diagnostic_digest(token, suggestion):
    payload = json.dumps(
        [token, suggestion], ensure_ascii=True, separators=(",", ":")
    ).encode("ascii")
    return hashlib.sha256(payload).hexdigest()


def load_ledger(data, expected_digest):
    if hashlib.sha256(data).hexdigest() != expected_digest:
        raise ValueError("reviewed diagnostic ledger changed")
    ledger = json.loads(data)
    if (
        ledger.get("schema") != 1
        or ledger.get("review_state") != "task-authorized-review"
        or ledger.get("scanner_version") != SCANNER_VERSION
        or ledger.get("config_blob") != CONFIG_BLOB
        or ledger.get("ignore_blob") != IGNORE_BLOB
    ):
        raise ValueError("unreviewed ledger or scanner identity")
    files = {}
    expected = Counter()
    for entry in ledger["entries"]:
        path = canonical_path(entry["path"])
        blob = entry["blob"]
        if path in files or not HEX40.fullmatch(blob):
            raise ValueError("duplicate or invalid ledger file")
        files[path] = blob
        if not entry["diagnostics"]:
            raise ValueError("empty ledger entry")
        for item in entry["diagnostics"]:
            line, digest, count = (
                item["line"],
                item["diagnostic_sha256"],
                item["count"],
            )
            key = (path, line, digest)
            if (
                type(line) is not int
                or line < 1
                or not HEX64.fullmatch(digest)
                or type(count) is not int
                or count < 1
                or key in expected
            ):
                raise ValueError("invalid or duplicate diagnostic record")
            expected[key] = count
    if len(files) != 77 or sum(expected.values()) != 220:
        raise ValueError("reviewed ledger scope must remain 77 files and 220 findings")
    warnings = Counter()
    for entry in ledger["existing_encoding_warnings"]:
        path = canonical_path(entry["path"])
        blob = entry["blob"]
        if (
            path in warnings
            or (path in files and files[path] != blob)
            or not HEX40.fullmatch(blob)
            or entry["from_encoding"] != "utf-8"
            or entry["to_encoding"] != "iso-8859-1"
            or type(entry["count"]) is not int
            or entry["count"] != 1
        ):
            raise ValueError("invalid existing scanner warning")
        files[path] = blob
        warnings[path] = entry["count"]
    if len(warnings) != 16:
        raise ValueError("existing encoding fallback scope changed")
    return files, expected, warnings


def actual_blob(root, path):
    """Bind an exception to both the tracked index and the actual checked-out bytes."""
    canonical_path(path)
    source = root / path
    if source.resolve() != source or not stat.S_ISREG(source.lstat().st_mode):
        raise ValueError(f"not a real regular file: {path}")
    index = subprocess.check_output(
        ["git", "ls-files", "--stage", "-z", "--", path], cwd=root
    )
    records = index.split(b"\0")
    if len(records) != 2 or records[-1]:
        raise ValueError(f"not one tracked stage-zero file: {path}")
    metadata, name = records[0].split(b"\t", 1)
    mode, indexed, stage = metadata.decode("ascii").split()
    if name.decode("utf-8") != path or mode not in {"100644", "100755"} or stage != "0":
        raise ValueError(f"unexpected tracked file identity: {path}")
    worktree = subprocess.check_output(
        ["git", "hash-object", "--no-filters", "--", path], cwd=root, text=True
    ).strip()
    if indexed != worktree or not HEX40.fullmatch(worktree):
        raise ValueError(f"index and worktree bytes differ: {path}")
    return worktree


def load_current_review(data, expected_digest):
    """Bind the current scan to exact source, configuration and diagnostic bytes."""
    if hashlib.sha256(data).hexdigest() != expected_digest:
        raise ValueError("current scan review changed")
    review = json.loads(data)
    if (
        review.get("schema") != 1
        or review.get("review_state") != "task-authorized-current-scan-review"
        or review.get("scanner_version") != SCANNER_VERSION
    ):
        raise ValueError("unreviewed current scan or scanner identity")
    configuration = review["configuration"]
    if set(configuration) != {
        ".codespellrc",
        ".codespellignore",
        ".codespell-exclude-lines",
    } or any(
        not isinstance(blob, str) or not HEX40.fullmatch(blob)
        for blob in configuration.values()
    ):
        raise ValueError("incomplete current scanner configuration")
    files = dict(configuration)
    expected = Counter()
    paths = set()
    for entry in review["entries"]:
        path = canonical_path(entry["path"])
        blob = entry["blob"]
        if (
            path in files
            or not isinstance(blob, str)
            or not HEX40.fullmatch(blob)
            or entry.get("review_basis")
            not in {
                "preserved binary evidence",
                "encoded source payload",
                "mathematical identifier or published author address",
            }
            or not entry["diagnostics"]
        ):
            raise ValueError("duplicate or invalid current review file")
        files[path] = blob
        paths.add(path)
        for item in entry["diagnostics"]:
            line, digest, count = (
                item["line"],
                item["diagnostic_sha256"],
                item["count"],
            )
            key = (path, line, digest)
            if (
                type(line) is not int
                or line < 1
                or not isinstance(digest, str)
                or not HEX64.fullmatch(digest)
                or type(count) is not int
                or count < 1
                or key in expected
            ):
                raise ValueError("invalid or duplicate current diagnostic")
            expected[key] = count
    if len(paths) != 29 or sum(expected.values()) != 130:
        raise ValueError("current review scope must remain 29 files and 130 findings")
    warnings = Counter()
    for entry in review["existing_encoding_warnings"]:
        path = canonical_path(entry["path"])
        blob = entry["blob"]
        if (
            path in warnings
            or (path in files and files[path] != blob)
            or not isinstance(blob, str)
            or not HEX40.fullmatch(blob)
            or entry["from_encoding"] != "utf-8"
            or entry["to_encoding"] != "iso-8859-1"
            or type(entry["count"]) is not int
            or entry["count"] != 1
        ):
            raise ValueError("invalid current scanner warning")
        files[path] = blob
        warnings[path] = 1
    if len(warnings) != 3:
        raise ValueError("current encoding fallback scope changed")
    return files, expected, warnings


def load_c35_review(data, expected_digest):
    """Load the separately reviewed, fixed C35 source and diagnostic additions."""
    if hashlib.sha256(data).hexdigest() != expected_digest:
        raise ValueError("C35 scan review changed")
    review = json.loads(data)
    if (
        review.get("schema") != 1
        or review.get("review_state") != "task-authorized-c35-current-scan-review"
        or review.get("source_commit") != C35_REVIEW_COMMIT
        or review.get("scanner_version") != SCANNER_VERSION
    ):
        raise ValueError("unreviewed C35 source or scanner identity")
    configuration = review["configuration"]
    if set(configuration) != {
        ".codespellrc",
        ".codespellignore",
        ".codespell-exclude-lines",
    } or any(
        not isinstance(blob, str) or not HEX40.fullmatch(blob)
        for blob in configuration.values()
    ):
        raise ValueError("incomplete C35 scanner configuration")
    files = dict(configuration)
    expected = Counter()
    paths = set()
    for entry in review["entries"]:
        path = canonical_path(entry["path"])
        blob = entry["blob"]
        if (
            path in files
            or not isinstance(blob, str)
            or not HEX40.fullmatch(blob)
            or entry.get("review_basis")
            not in {
                "preserved binary evidence",
                "encoded source payload",
                "mathematical identifier or published author address",
                "technical terminology in a frozen protocol",
            }
            or not entry["diagnostics"]
        ):
            raise ValueError("duplicate or invalid C35 review file")
        files[path] = blob
        paths.add(path)
        for item in entry["diagnostics"]:
            line, digest, count = (
                item["line"],
                item["diagnostic_sha256"],
                item["count"],
            )
            key = (path, line, digest)
            if (
                type(line) is not int
                or line < 1
                or not isinstance(digest, str)
                or not HEX64.fullmatch(digest)
                or type(count) is not int
                or count < 1
                or key in expected
            ):
                raise ValueError("invalid or duplicate C35 diagnostic")
            expected[key] = count
    if len(paths) != 115 or sum(expected.values()) != 428:
        raise ValueError("C35 review scope must remain 115 files and 428 findings")
    warnings = Counter()
    for entry in review["existing_encoding_warnings"]:
        path = canonical_path(entry["path"])
        blob = entry["blob"]
        if (
            path in warnings
            or (path in files and files[path] != blob)
            or not isinstance(blob, str)
            or not HEX40.fullmatch(blob)
            or entry["from_encoding"] != "utf-8"
            or entry["to_encoding"] != "iso-8859-1"
            or type(entry["count"]) is not int
            or entry["count"] != 1
        ):
            raise ValueError("invalid C35 scanner warning")
        files[path] = blob
        warnings[path] = 1
    if len(warnings) != 13:
        raise ValueError("C35 encoding fallback scope must remain 13 files")
    return files, expected, warnings


def combine_current_reviews(original, additions):
    """Require matching configuration and disjoint exact diagnostic scopes."""
    files, expected, warnings = original
    added_files, added_expected, added_warnings = additions
    shared = files.keys() & added_files.keys()
    if shared != {".codespellrc", ".codespellignore", ".codespell-exclude-lines"}:
        raise ValueError("current review source scopes overlap")
    if any(files[path] != added_files[path] for path in shared):
        raise ValueError("current review configurations differ")
    if (
        expected.keys() & added_expected.keys()
        or warnings.keys() & added_warnings.keys()
    ):
        raise ValueError("current review diagnostic or warning scopes overlap")
    return files | added_files, expected + added_expected, warnings + added_warnings


def load_frozen_addendum(data, expected_digest):
    """Keep later frozen evidence separate from the original 220 findings."""
    if hashlib.sha256(data).hexdigest() != expected_digest:
        raise ValueError("frozen evidence addendum changed")
    addendum = json.loads(data)
    if (
        addendum.get("schema") != 1
        or addendum.get("review_state") != "task-authorized-frozen-evidence-review"
        or addendum.get("source_commit") != FROZEN_COMMIT
    ):
        raise ValueError("unreviewed frozen evidence addendum")
    binding_names = {
        "source_freeze": "SOURCE_FREEZE_V2.json",
        "publication_manifest": "PUBLICATION_MANIFEST_V2.json",
    }
    if set(addendum["bindings"]) != set(binding_names):
        raise ValueError("both frozen source and publication bindings are required")
    files = {}
    for key, name in binding_names.items():
        row = addendum["bindings"][key]
        if row["path"] != FROZEN_PREFIX + "/" + name or not HEX40.fullmatch(
            row["blob"]
        ):
            raise ValueError("invalid frozen publication binding")
        files[row["path"]] = row["blob"]
    paths = set()
    expected = Counter()
    for entry in addendum["entries"]:
        path = canonical_path(entry["path"])
        if (
            path in paths
            or path not in {FROZEN_PREFIX + "/" + name for name in FROZEN_NAMES}
            or not HEX40.fullmatch(entry["blob"])
            or not HEX64.fullmatch(entry["sha256"])
            or type(entry["bytes"]) is not int
            or not 0 < entry["bytes"] <= 65536
        ):
            raise ValueError("invalid frozen evidence file")
        paths.add(path)
        files[path] = entry["blob"]
        if not entry["diagnostics"]:
            raise ValueError("empty frozen diagnostic entry")
        for item in entry["diagnostics"]:
            line, digest, count = item["line"], item["diagnostic_sha256"], item["count"]
            key = (path, line, digest)
            if (
                type(line) is not int
                or line < 1
                or not HEX64.fullmatch(digest)
                or type(count) is not int
                or count != 1
                or key in expected
            ):
                raise ValueError("invalid or duplicate frozen diagnostic")
            expected[key] = count
    if len(paths) != 3 or len(expected) != 4:
        raise ValueError("frozen addendum scope must remain 3 files and 4 findings")
    return addendum, files, expected


def verify_frozen_bindings(root, addendum):
    """Check source bytes against both retained original provenance records."""
    bindings = addendum["bindings"]
    freeze_raw = (root / bindings["source_freeze"]["path"]).read_bytes()
    freeze = json.loads(freeze_raw)
    manifest = json.loads(
        (root / bindings["publication_manifest"]["path"]).read_bytes()
    )
    if (
        freeze.get("schema") != "hepta.continuous-ndu-portfolio-reviewed-freeze.v2"
        or manifest.get("schema") != "hepta.publication-manifest.v1"
        or manifest.get("canonical_prefix") != FROZEN_PREFIX
    ):
        raise ValueError("frozen provenance schema or prefix changed")
    pin = manifest["frozen_source"]
    if (
        pin.get("bytes") != len(freeze_raw)
        or pin.get("sha256") != hashlib.sha256(freeze_raw).hexdigest()
        or pin.get("git_blob_sha1") != bindings["source_freeze"]["blob"]
    ):
        raise ValueError("publication does not bind the exact source freeze")
    source_rows = {row["path"]: row for row in freeze["files"]}
    publication_rows = {row["relative_path"]: row for row in manifest["files"]}
    if len(source_rows) != len(freeze["files"]) or len(publication_rows) != len(
        manifest["files"]
    ):
        raise ValueError("duplicate frozen provenance entry")
    for entry in addendum["entries"]:
        path = entry["path"]
        source = source_rows.get(path.removeprefix(FROZEN_PREFIX + "/"), {})
        published = publication_rows.get(path, {})
        data = (root / path).read_bytes()
        identity = {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
        if (
            any(
                row.get(key) != value
                for row in (entry, source, published)
                for key, value in identity.items()
            )
            or published.get("git_blob_sha1") != entry["blob"]
        ):
            raise ValueError("frozen source or publication identity mismatch: " + path)


def verify_files(root, files):
    for path, expected in files.items():
        if actual_blob(root, path) != expected:
            raise ValueError(f"reviewed evidence or scanner config changed: {path}")


def parse_output(stdout, stderr, status, expected_warnings=None):
    """Require the complete original scanner output and its independent count."""
    findings = []
    for line in stdout.splitlines():
        match = DIAGNOSTIC.fullmatch(line)
        if not match:
            raise ValueError("unrecognized scanner output")
        fields = match.groupdict()
        path = canonical_path(fields["path"].removeprefix("./"))
        findings.append(
            (path, int(fields["line"]), fields["token"], fields["suggestion"])
        )
    errors = stderr.splitlines()
    if not errors or not re.fullmatch(r"[0-9]+", errors[-1]):
        raise ValueError("scanner count missing")
    if int(errors[-1]) != len(findings):
        raise ValueError("scanner count disagrees with parsed findings")
    warning_lines = errors[:-1]
    seen_warnings = Counter()
    prefix = 'WARNING: Cannot decode file using encoding "utf-8": '
    fallback = 'WARNING: Trying next encoding "iso-8859-1"'
    if len(warning_lines) % 2:
        raise ValueError("incomplete scanner encoding fallback")
    for first, second in zip(warning_lines[::2], warning_lines[1::2]):
        if not first.startswith(prefix) or second != fallback:
            raise ValueError("unexpected scanner error or warning")
        path = canonical_path(first[len(prefix) :].removeprefix("./"))
        seen_warnings[path] += 1
    if seen_warnings != (expected_warnings or Counter()):
        raise ValueError("new, missing or excessive scanner encoding warning")
    if status != (65 if findings else 0):
        raise ValueError("scanner exited abnormally")
    return findings


def verify_findings(findings, expected):
    actual = Counter(
        (path, line, diagnostic_digest(token, suggestion))
        for path, line, token, suggestion in findings
    )
    if actual != expected:
        raise ValueError(
            f"reviewed diagnostic mismatch: {sum((actual - expected).values())} "
            "unexpected or excess; "
            f"{sum((expected - actual).values())} missing or stale"
        )


def verify_reviewed_findings(findings, expected, frozen_expected):
    frozen_paths = {path for path, _, _ in frozen_expected}
    verify_findings([row for row in findings if row[0] not in frozen_paths], expected)
    verify_findings(
        [row for row in findings if row[0] in frozen_paths], frozen_expected
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    try:
        ledger_path = root / "scripts/codespell_evidence_ledger.json"
        files, expected, warnings = load_ledger(ledger_path.read_bytes(), LEDGER_DIGEST)
        ledger_blob = actual_blob(root, "scripts/codespell_evidence_ledger.json")
        addendum_path = root / ADDENDUM_PATH
        addendum, frozen_files, frozen_expected = load_frozen_addendum(
            addendum_path.read_bytes(), ADDENDUM_DIGEST
        )
        addendum_blob = actual_blob(root, ADDENDUM_PATH)
        if files.keys() & frozen_files.keys():
            raise ValueError("frozen addendum overlaps the original reviewed ledger")
        files.update(frozen_files)
        historical_inputs = sorted(files)
        files.update(
            {REVIEWED_CONFIG_PATH: CONFIG_BLOB, REVIEWED_IGNORE_PATH: IGNORE_BLOB}
        )
        current_path = root / CURRENT_REVIEW_PATH
        current_files, current_expected, current_warnings = load_current_review(
            current_path.read_bytes(), CURRENT_REVIEW_DIGEST
        )
        current_blob = actual_blob(root, CURRENT_REVIEW_PATH)
        c35_path = root / C35_REVIEW_PATH
        c35_review = load_c35_review(c35_path.read_bytes(), C35_REVIEW_DIGEST)
        c35_blob = actual_blob(root, C35_REVIEW_PATH)
        current_files, current_expected, current_warnings = combine_current_reviews(
            (current_files, current_expected, current_warnings), c35_review
        )
        if sys.version_info < (3, 11):
            raise ValueError("the scanner requires Python with built-in TOML support")
        scanner = [sys.executable, "-I", "-B", "-m", "codespell_lib"]
        verify_files(root, files)
        verify_files(root, current_files)
        verify_frozen_bindings(root, addendum)
        version = subprocess.check_output([*scanner, "--version"], text=True)
        if version.strip() != SCANNER_VERSION:
            raise ValueError("scanner version changed")
        # The original configuration predates the current exact-line exclusions.
        # Override that later option with an empty list while replaying the exact
        # original inputs. Both original configuration files remain byte-bound.
        with tempfile.TemporaryDirectory(prefix="hepta-codespell-reviewed-") as tmp:
            historical_config = Path(tmp) / "reviewed.ini"
            historical_config.write_bytes(
                (root / REVIEWED_CONFIG_PATH).read_bytes() + b"\nexclude-file = ,\n"
            )
            historical_run = subprocess.run(
                [
                    *scanner,
                    "--config",
                    str(historical_config),
                    "--count",
                    "--ignore-words",
                    str(root / REVIEWED_IGNORE_PATH),
                    "--skip",
                    SKIP,
                    *historical_inputs,
                ],
                cwd=root,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="strict",
                check=False,
            )
        sys.stdout.write(historical_run.stdout)
        sys.stderr.write(historical_run.stderr)
        historical_findings = parse_output(
            historical_run.stdout,
            historical_run.stderr,
            historical_run.returncode,
            warnings,
        )
        verify_reviewed_findings(historical_findings, expected, frozen_expected)
        run = subprocess.run(
            [
                *scanner,
                "--count",
                "--ignore-words",
                ".codespellignore",
                "--skip",
                SKIP,
            ],
            cwd=root,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="strict",
            check=False,
        )
        # Preserve the scanner diagnostics and warnings in the normal job output.
        sys.stdout.write(run.stdout)
        sys.stderr.write(run.stderr)
        findings = parse_output(
            run.stdout, run.stderr, run.returncode, current_warnings
        )
        if actual_blob(root, "scripts/codespell_evidence_ledger.json") != ledger_blob:
            raise ValueError("reviewed ledger changed during scan")
        if actual_blob(root, ADDENDUM_PATH) != addendum_blob:
            raise ValueError("frozen evidence addendum changed during scan")
        if actual_blob(root, CURRENT_REVIEW_PATH) != current_blob:
            raise ValueError("current scan review changed during scan")
        if actual_blob(root, C35_REVIEW_PATH) != c35_blob:
            raise ValueError("C35 scan review changed during scan")
        verify_files(root, files)
        verify_files(root, current_files)
        load_c35_review(c35_path.read_bytes(), C35_REVIEW_DIGEST)
        load_ledger(ledger_path.read_bytes(), LEDGER_DIGEST)
        load_frozen_addendum(addendum_path.read_bytes(), ADDENDUM_DIGEST)
        load_current_review(current_path.read_bytes(), CURRENT_REVIEW_DIGEST)
        verify_frozen_bindings(root, addendum)
        verify_findings(findings, current_expected)
        print(
            "The reviewed 220 diagnostics and 16 encoding warnings match their "
            "reviewed source, configuration and ignore-file bytes. "
            "The separate 4 frozen publication diagnostics match their "
            "source, freeze and manifest bindings. "
            "The current full-repository scan matches the original 130 diagnostics "
            "and 3 encoding warnings plus the separate C35 review of exactly "
            "428 diagnostics and 13 encoding warnings. All configuration and "
            "exact-line exclusions remain bound to their reviewed bytes. "
            "No additional spelling diagnostic was accepted."
        )
        return 0
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        print(f"Codespell evidence check failed: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
