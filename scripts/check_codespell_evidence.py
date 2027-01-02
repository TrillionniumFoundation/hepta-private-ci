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

LEDGER_DIGEST = "ce71a58e2ef5941752815a01118c8128ac9d271b752c6e506ffddb912ef72ca2"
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
HISTORICAL_REPLAY_PREFIX = "scripts/codespell_reviewed/historical_sources"
HISTORICAL_REPLAY = {
    "research/ndu_portfolio_continuation_20261229/CONTROL_ARCHITECTURE_V2_ZH.md": {
        "source": (
            HISTORICAL_REPLAY_PREFIX + "/19fca2fe7e490e1f214404d8c849fb681f1ee210/"
            "CONTROL_ARCHITECTURE_V2_ZH.md.bin"
        ),
        "current_blob": "5172f8a3cec386f4934b0e9f1544101cb5cf1699",
    },
    "experiments/multimodal_output_portfolio/dirichlet_joint_20261228/THEORY_ZH.md": {
        "source": (
            HISTORICAL_REPLAY_PREFIX + "/3651a7dd9047bd3950625a9b4429f240cb6c96c2/"
            "THEORY_ZH.md.bin"
        ),
        "current_blob": "6afff13f2ccdc25597108cc6ab17eaea5821e279",
    },
    "research/cell_system_review_20261229/ARCHITECTURE_AND_RSI.md": {
        "source": (
            HISTORICAL_REPLAY_PREFIX + "/ea1cae0616e6ad1c08a1731010a3a08d675452fd/"
            "ARCHITECTURE_AND_RSI.md.bin"
        ),
        "current_blob": "7696726d8d099a0e2a71c8096c5fe495b1713471",
    },
    "research/hcsn_rollover_theta_20261229/OBSERVABLE_READOUT_REVIEW_ZH.md": {
        "source": (
            HISTORICAL_REPLAY_PREFIX + "/d829770213974e5cebf63740e1fc3f6767dc1277/"
            "OBSERVABLE_READOUT_REVIEW_ZH.md.bin"
        ),
        "current_blob": "1aad5f6ec9b6a34df7d8d356306567c2a640079f",
    },
    "research/ndu_portfolio_audit_20261228/METHOD_ZH.md": {
        "source": (
            HISTORICAL_REPLAY_PREFIX + "/a9d18aeeb61877e1281c1902acd949c8524b3630/"
            "METHOD_ZH.md.bin"
        ),
        "current_blob": "084d447c1fe44829c6b40dc5228290587996b75b",
    },
    "tools/hcsn/feasible_target_control_20261227/RESULT.md": {
        "source": (
            HISTORICAL_REPLAY_PREFIX + "/e2dcb0bcefbb162ecfcbc78fb682ea9adf1a7a3e/"
            "RESULT.md.bin"
        ),
        "current_blob": "baded297d01098ee1a20430c31430a1f6f55bd8f",
    },
}
# This sealed main-ledger review moved one historical diagnostic to the
# reviewed current source. Its prior source remains independently immutable.
REVIEWED_CURRENT_HISTORICAL_SOURCES = {
    "research/ndu_portfolio_continuation_20261229/CONTROL_ARCHITECTURE_V2_ZH.md": {
        "ledger_digest": (
            "ce71a58e2ef5941752815a01118c8128ac9d271b752c6e506ffddb912ef72ca2"
        ),
        "prior_blob": "19fca2fe7e490e1f214404d8c849fb681f1ee210",
        "current_blob": "5172f8a3cec386f4934b0e9f1544101cb5cf1699",
    }
}
CURRENT_REVIEW_PATH = "scripts/codespell_current_scan_review.json"
CURRENT_REVIEW_DIGEST = (
    "cabaeee8f0a47f866e6f59caf95fa4f45d7927e0b3e40a942a7d29e387c7ab5a"
)
CURRENT_SUPPLEMENT_PATH = "scripts/codespell_current_scan_supplement.json"
CURRENT_SUPPLEMENT_DIGEST = (
    "067b5b0b51708ce193bd9e6e2c57b220f47f150304c00a2e285ba888e2183565"
)
CURRENT_SUPPLEMENT_COMMIT = "a82701758da423ee3dd2e9e0ffbdcbce46de0c01"
CURRENT_INTEGRATION_PATH = "scripts/codespell_integration_scan_review.json"
CURRENT_INTEGRATION_DIGEST = (
    "034157019b735d145d67eca187ac4f3151b1651d9a6a823f53f830e2cb34e6ed"
)
CURRENT_INTEGRATION_COMMIT = "1dc198708b91b158b3ce7546e1534159f01bb82b"
CURRENT_MAIN_SYNC_PATH = "scripts/codespell_main_sync_scan_review.json"
CURRENT_MAIN_SYNC_DIGEST = (
    "28da4e885c569315b25d38281354cb5ad48c5fd56b6fa5be570a4395d0942c81"
)
CURRENT_MAIN_SYNC_COMMIT = "b63d56340a6d74e00c911b47ea61b2954d67c285"
MAIN_SYNC_SHARED_SOURCES = {
    "tools/hcsn/stateful_linear_operator_20261231_r19/entropy_control_20270101/cloud_v1_blocked/entropy_control_colab_capsule_v1.py": "a7f0a4aa1a6d263614736fa2cbea3f331c152460",
}
CURRENT_MAIN_CONTINUATION_PATH = "scripts/codespell_main_continuation_review.json"
CURRENT_MAIN_CONTINUATION_DIGEST = (
    "3a21fe7404b12bba54ef82ef115d61d27c48484d1cf70bbf68e5288dcd5e1626"
)
CURRENT_MAIN_CONTINUATION_COMMIT = "c89c01b0ddc8184174589f893393fe78ecd78176"
CURRENT_MAIN_CONTINUATION_TREE = "342d759ce4799ffd8a9b5a2ebd9a6f0a0277db97"
CURRENT_SOURCE_CAPSULE_PATH = "scripts/codespell_fixed_source_capsule_review.json"
CURRENT_SOURCE_CAPSULE_DIGEST = (
    "2c04fba9cfa5c6926d5ac87c1815751a5a9c6829788ab507b8772cac17cbfe02"
)
CURRENT_SOURCE_CAPSULE_COMMIT = "ff52f085d221f648186fbedeae70999da33e1626"
CURRENT_RESEARCH_MATERIAL_PATH = "scripts/codespell_research_material_review.json"
CURRENT_RESEARCH_MATERIAL_DIGEST = (
    "e059eeb282030711c1c613169c68687124cf0f212e3dbd9939ccb1a834c66d58"
)
CURRENT_RESEARCH_MATERIAL_COMMIT = "e34e5450409b619517357aac60f146b11001a20c"
CURRENT_RESEARCH_MATERIAL_TREE = "363d90582fe6cdd17d8a5d3fd8406ad75ecb30be"
CURRENT_RESEARCH_SOURCE_FOLLOWUP_PATH = (
    "scripts/codespell_research_source_followup_review.json"
)
CURRENT_RESEARCH_SOURCE_FOLLOWUP_DIGEST = (
    "ec18fd629e3ea86dc3b5760b53533a856b74b4114088e777385193ad58bf88e9"
)
CURRENT_MAIN_MACHINE_PATH = "scripts/codespell_main_machine_material_review.json"
CURRENT_MAIN_MACHINE_DIGEST = (
    "37050488718483eaa155685f21292b7b40c590d60d252b6cc9c55d52c5d05108"
)
CURRENT_RESEARCH_FROZEN_COMMENT_PATH = "research/ndu_portfolio_continuation_20261229/content_conditional_control_20270101/implementation_r5/rog_first_execution_wrapper_20270101/collect_evidence.py"
CURRENT_RESEARCH_FROZEN_COMMENT_DIAGNOSTICS = [
    {
        "line": 111,
        "diagnostic_sha256": "1e64d2b429a5f42b7ba291efeaed7afb1ef91ab359255d1880963578b18bcf19",
        "count": 1,
    }
]
CURRENT_CONFIG_PATHS = {".codespellrc", ".codespellignore", ".codespell-exclude-lines"}
CURRENT_REVIEW_BASES = {
    "preserved binary evidence",
    "encoded source payload",
    "mathematical identifier or published author address",
}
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


def _load_current_scan_review(data, expected_digest, state, scope, review_bases):
    """Bind the current scan to exact source, configuration and diagnostic bytes."""
    if hashlib.sha256(data).hexdigest() != expected_digest:
        raise ValueError("current scan review changed")
    review = json.loads(data)
    if (
        review.get("schema") != 1
        or review.get("review_state") != state
        or review.get("scanner_version") != SCANNER_VERSION
    ):
        raise ValueError("unreviewed current scan or scanner identity")
    configuration = review["configuration"]
    if set(configuration) != CURRENT_CONFIG_PATHS or any(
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
            or entry.get("review_basis") not in review_bases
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
    file_count, finding_count, warning_count = scope
    if len(paths) != file_count or sum(expected.values()) != finding_count:
        raise ValueError(
            f"current review scope must remain {file_count} files and "
            f"{finding_count} findings"
        )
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
    if len(warnings) != warning_count:
        raise ValueError("current encoding fallback scope changed")
    return files, expected, warnings


def load_current_review(data, expected_digest):
    """Keep the original current review at exactly 31 files and 132 findings."""
    return _load_current_scan_review(
        data,
        expected_digest,
        "task-authorized-current-scan-review",
        (31, 132, 3),
        CURRENT_REVIEW_BASES,
    )


def load_current_supplement(data, expected_digest):
    """Load separately reviewed later findings without broadening the base review."""
    if hashlib.sha256(data).hexdigest() != expected_digest:
        raise ValueError("current scan supplement changed")
    review = json.loads(data)
    if (
        review.get("source_commit") != CURRENT_SUPPLEMENT_COMMIT
        or review.get("base_review_sha256") != CURRENT_REVIEW_DIGEST
        or any(
            not isinstance(entry.get("review_note"), str)
            or not entry["review_note"].strip()
            for entry in review["entries"]
        )
    ):
        raise ValueError("current scan supplement source or review basis changed")
    return _load_current_scan_review(
        data,
        expected_digest,
        "task-authorized-current-scan-supplement",
        (126, 538, 13),
        CURRENT_REVIEW_BASES
        | {"program identifier", "intentional benchmark terminology"},
    )


def load_integration_review(data, expected_digest):
    """Keep integration findings separate from both earlier current reviews."""
    if hashlib.sha256(data).hexdigest() != expected_digest:
        raise ValueError("integration scan review changed")
    review = json.loads(data)
    if (
        review.get("source_commit") != CURRENT_INTEGRATION_COMMIT
        or review.get("base_review_sha256") != CURRENT_REVIEW_DIGEST
        or review.get("base_supplement_sha256") != CURRENT_SUPPLEMENT_DIGEST
        or any(
            not isinstance(entry.get("review_note"), str)
            or not entry["review_note"].strip()
            for entry in review["entries"]
        )
    ):
        raise ValueError("integration scan source or prior review changed")
    return _load_current_scan_review(
        data,
        expected_digest,
        "task-authorized-integration-scan-review",
        (18, 65, 0),
        {"published dataset identifier", "encoded source payload"},
    )


def combine_current_reviews(base, supplement):
    """Require disjoint evidence with the identical complete scanner configuration."""
    base_files, base_expected, base_warnings = base
    extra_files, extra_expected, extra_warnings = supplement
    if (
        base_files.keys() & extra_files.keys() != CURRENT_CONFIG_PATHS
        or any(base_files[path] != extra_files[path] for path in CURRENT_CONFIG_PATHS)
        or base_expected.keys() & extra_expected.keys()
        or base_warnings.keys() & extra_warnings.keys()
    ):
        raise ValueError("current reviews overlap or use different configuration")
    return (
        {**base_files, **extra_files},
        base_expected + extra_expected,
        base_warnings + extra_warnings,
    )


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


def load_main_sync_review(data, expected_digest):
    """Bind the fresh main scan without rewriting any earlier review."""
    if hashlib.sha256(data).hexdigest() != expected_digest:
        raise ValueError("main scan review changed")
    review = json.loads(data)
    if (
        review.get("source_commit") != CURRENT_MAIN_SYNC_COMMIT
        or review.get("base_review_sha256") != CURRENT_REVIEW_DIGEST
        or review.get("base_supplement_sha256") != CURRENT_SUPPLEMENT_DIGEST
        or review.get("shared_integration_review_sha256")
        != "034157019b735d145d67eca187ac4f3151b1651d9a6a823f53f830e2cb34e6ed"
        or any(
            not isinstance(entry.get("review_note"), str)
            or not entry["review_note"].strip()
            for entry in review["entries"]
        )
    ):
        raise ValueError("main scan source or prior review changed")
    return _load_current_scan_review(
        data,
        expected_digest,
        "task-authorized-main-scan-review",
        (8, 22, 0),
        CURRENT_REVIEW_BASES | {"program identifier"},
    )


def load_main_continuation_review(data, expected_digest):
    """Keep later main diagnostics separate from every previous reviewed scope."""
    if hashlib.sha256(data).hexdigest() != expected_digest:
        raise ValueError("main continuation review changed")
    review = json.loads(data)
    if (
        review.get("source_commit") != CURRENT_MAIN_CONTINUATION_COMMIT
        or review.get("source_tree") != CURRENT_MAIN_CONTINUATION_TREE
        or review.get("base_review_sha256") != CURRENT_REVIEW_DIGEST
        or review.get("base_supplement_sha256") != CURRENT_SUPPLEMENT_DIGEST
        or review.get("prior_main_review_sha256") != CURRENT_MAIN_SYNC_DIGEST
        or review.get("integration_review_sha256")
        != "034157019b735d145d67eca187ac4f3151b1651d9a6a823f53f830e2cb34e6ed"
        or any(
            not isinstance(entry.get("review_note"), str)
            or not entry["review_note"].strip()
            for entry in review["entries"]
        )
    ):
        raise ValueError("main continuation source or prior review changed")
    return _load_current_scan_review(
        data,
        expected_digest,
        "task-authorized-main-continuation-scan-review",
        (36, 120, 0),
        {
            "encoded source payload",
            "mathematical identifier or published author address",
        },
    )


def load_source_capsule_review(data, expected_digest):
    """Bind one later fixture payload without changing any earlier review."""
    if hashlib.sha256(data).hexdigest() != expected_digest:
        raise ValueError("fixed source capsule review changed")
    review = json.loads(data)
    if (
        review.get("source_commit") != CURRENT_SOURCE_CAPSULE_COMMIT
        or review.get("prior_main_continuation_sha256")
        != CURRENT_MAIN_CONTINUATION_DIGEST
        or any(
            not isinstance(entry.get("review_note"), str)
            or not entry["review_note"].strip()
            for entry in review["entries"]
        )
    ):
        raise ValueError("fixed source capsule source or prior review changed")
    return _load_current_scan_review(
        data,
        expected_digest,
        "task-authorized-fixed-source-capsule-review",
        (1, 1, 0),
        {"encoded source payload"},
    )


def combine_main_sync_review(current, main_review):
    """Count an identically bound shared source once; reject other overlap."""
    current_files, current_expected, current_warnings = current
    main_files, main_expected, main_warnings = main_review
    shared = (current_files.keys() & main_files.keys()) - CURRENT_CONFIG_PATHS
    if shared - MAIN_SYNC_SHARED_SOURCES.keys():
        raise ValueError("main scan overlaps an unreviewed shared source")
    for path in shared:
        original = Counter(
            {key: count for key, count in current_expected.items() if key[0] == path}
        )
        repeated = Counter(
            {key: count for key, count in main_expected.items() if key[0] == path}
        )
        if (
            current_files[path] != MAIN_SYNC_SHARED_SOURCES[path]
            or main_files[path] != MAIN_SYNC_SHARED_SOURCES[path]
            or not original
            or original != repeated
            or current_warnings.get(path, 0) != main_warnings.get(path, 0)
        ):
            raise ValueError("shared main source bytes or complete diagnostics differ")
    remaining = (
        {path: blob for path, blob in main_files.items() if path not in shared},
        Counter(
            {key: count for key, count in main_expected.items() if key[0] not in shared}
        ),
        Counter(
            {path: count for path, count in main_warnings.items() if path not in shared}
        ),
    )
    return combine_current_reviews(current, remaining)


def historical_replay_plan(files, overrides=None):
    """Keep historical bytes and separately reviewed current bytes bound."""
    if overrides is None:
        overrides = HISTORICAL_REPLAY
    if set(overrides) - set(files):
        raise ValueError("historical replay mapping is outside the reviewed ledger")
    sources = {}
    reserved_sources = set()
    bindings = dict(files)
    for path, blob in files.items():
        canonical_path(path)
        if not isinstance(blob, str) or not HEX40.fullmatch(blob):
            raise ValueError("invalid historical replay object identity")
        source = path
        replay_current = False
        if path in overrides:
            entry = overrides[path]
            if not isinstance(entry, dict) or set(entry) != {"source", "current_blob"}:
                raise ValueError("invalid historical replay mapping")
            source = canonical_path(entry["source"])
            archive_blob = blob
            review = REVIEWED_CURRENT_HISTORICAL_SOURCES.get(path)
            if review is not None and blob == review["current_blob"]:
                if LEDGER_DIGEST != review["ledger_digest"]:
                    raise ValueError(
                        "current historical source lacks its sealed review"
                    )
                archive_blob = review["prior_blob"]
                replay_current = True
            required = f"{HISTORICAL_REPLAY_PREFIX}/{archive_blob}/{PurePosixPath(path).name}.bin"
            current = entry["current_blob"]
            if (
                source != required
                or source in files
                or not isinstance(current, str)
                or not HEX40.fullmatch(current)
                or current == archive_blob
                or (replay_current and current != blob)
            ):
                raise ValueError("invalid historical replay source or current identity")
            bindings[source] = archive_blob
            bindings[path] = current
        if source in reserved_sources:
            raise ValueError("historical replay sources must not alias")
        reserved_sources.add(source)
        if replay_current:
            source = path
            if source in reserved_sources:
                raise ValueError("historical replay sources must not alias")
            reserved_sources.add(source)
        sources[path] = source
    return sources, bindings


def materialize_historical_replay(root, destination, files, sources):
    """Copy exact retained inputs into an isolated tree at their original paths."""
    if set(files) != set(sources) or len(set(sources.values())) != len(sources):
        raise ValueError("historical replay must cover every reviewed input once")
    if destination.resolve() != destination or destination.exists():
        raise ValueError("historical replay destination must be new and independent")
    destination.mkdir()
    for path, expected in files.items():
        canonical_path(path)
        source = root / canonical_path(sources[path])
        if source.resolve() != source or not stat.S_ISREG(source.lstat().st_mode):
            raise ValueError("historical replay source must be a real regular file")
        data = source.read_bytes()
        actual = hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()
        if actual != expected:
            raise ValueError("historical replay source bytes changed: " + path)
        target = destination / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)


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


def load_research_material_review(data, expected_digest):
    """Bind later research materials without changing any earlier review."""
    if hashlib.sha256(data).hexdigest() != expected_digest:
        raise ValueError("research material review changed")
    review = json.loads(data)
    prior = {
        "historical_ledger": LEDGER_DIGEST,
        "current": CURRENT_REVIEW_DIGEST,
        "supplement": CURRENT_SUPPLEMENT_DIGEST,
        "integration": CURRENT_INTEGRATION_DIGEST,
        "main_sync": CURRENT_MAIN_SYNC_DIGEST,
        "main_continuation": CURRENT_MAIN_CONTINUATION_DIGEST,
        "source_capsule": CURRENT_SOURCE_CAPSULE_DIGEST,
    }
    if (
        review.get("source_commit") != CURRENT_RESEARCH_MATERIAL_COMMIT
        or review.get("source_tree") != CURRENT_RESEARCH_MATERIAL_TREE
        or review.get("prior_reviews") != prior
        or review.get("observed_scan")
        != {
            "stdout_sha256": "5b4855218bfc434a441c102db9e01b60603e9097c603af11802df3c6fc236088",
            "stderr_sha256": "c5ac644e1740fa0027295814d9765e65df6e5ab79e39804c5522b6a359192c72",
            "previous_diagnostics": 875,
            "observed_diagnostics": 1348,
            "previous_warnings": 16,
            "observed_warnings": 17,
        }
        or any(
            not isinstance(entry.get("review_note"), str)
            or not entry["review_note"].strip()
            for entry in review["entries"]
        )
    ):
        raise ValueError("research material source, prior reviews or context changed")
    frozen_comment = [
        entry
        for entry in review["entries"]
        if entry.get("review_basis") == "preserved frozen execution comment"
    ]
    if (
        len(frozen_comment) != 1
        or frozen_comment[0]["path"] != CURRENT_RESEARCH_FROZEN_COMMENT_PATH
        or frozen_comment[0]["blob"] != "c27930e6ac1c891e11750f9321e2b5d238429947"
        or frozen_comment[0]["diagnostics"]
        != CURRENT_RESEARCH_FROZEN_COMMENT_DIAGNOSTICS
    ):
        raise ValueError("frozen wrapper comment review scope changed")
    return _load_current_scan_review(
        data,
        expected_digest,
        "task-authorized-research-material-scan-review",
        (28, 473, 1),
        CURRENT_REVIEW_BASES
        | {"source code identifier", "preserved frozen execution comment"},
    )


def apply_research_source_followup(material, data, expected_digest):
    """Move one reviewed finding to the exact separately reviewed current source."""
    if hashlib.sha256(data).hexdigest() != expected_digest:
        raise ValueError("research source followup changed")
    review = json.loads(data)
    files, findings, warnings = material
    path = "research/ndu_portfolio_continuation_20261229/RESEARCH_CONTINUITY_ZH.md"
    diagnostic = "c103e8acc9f58c867a139b990a7f2cc3a6377841783d09f8e0f28dbbdad2f1e2"
    transition = {
        "path": path,
        "old_blob": "155ab3cefab3106cb9c53409e729bbb65d4144f6",
        "new_blob": "3b3a9daf5657ac6feec13655e239fcb7c28bd8e6",
        "old_line": 41,
        "new_line": 46,
        "diagnostic_sha256": diagnostic,
        "count": 1,
    }
    if (
        set(review)
        != {
            "schema",
            "review_state",
            "prior_review_sha256",
            "source_commit",
            "source_tree",
            "scanner_version",
            "scan_arguments",
            "configuration",
            "configuration_sha256",
            "observed_scans",
            "transition",
            "review_note",
            "qualification_granted",
        }
        or type(review.get("schema")) is not int
        or review.get("schema") != 1
        or review.get("review_state") != "task-authorized-research-source-followup"
        or review.get("prior_review_sha256") != CURRENT_RESEARCH_MATERIAL_DIGEST
        or review.get("source_commit") != "2606acfd6b0a7e99e33a888316bd999efaf89c85"
        or review.get("source_tree") != "7cf4bb1f9652cab5feb16f4a47c236df9d8600a5"
        or review.get("scanner_version") != SCANNER_VERSION
        or review.get("scan_arguments")
        != [
            "-I",
            "-B",
            "-m",
            "codespell_lib",
            "--count",
            "--ignore-words",
            ".codespellignore",
            "--skip",
            SKIP,
            path,
        ]
        or review.get("configuration")
        != {key: files.get(key) for key in CURRENT_CONFIG_PATHS}
        or review.get("configuration_sha256")
        != {
            ".codespellrc": "cf106408c226153db5c848949e8be1989e7f9a62dc1a3f9a7cfb752f8c0f418e",
            ".codespellignore": "f9f6383f6f15cfb48c2b230afbcec3126f3dae48baf4b04977b981282431187b",
            ".codespell-exclude-lines": "05fb8cafd7cba1b9d8b19111b81dd4a0f1a4eeeaa2eef01cceea59a53b4520b5",
        }
        or review.get("transition") != transition
        or any(
            type(review["transition"][key]) is not int
            for key in ("old_line", "new_line", "count")
        )
        or not isinstance(review.get("review_note"), str)
        or not review["review_note"].strip()
        or review.get("qualification_granted") is not False
    ):
        raise ValueError("research source followup identity or scope changed")
    if review.get("observed_scans") != {
        "reviewed": {
            "source_commit": CURRENT_RESEARCH_MATERIAL_COMMIT,
            "source_sha256": "ed063f2ae4520647f077cf158582648860ff92fc6deb2ed82e3c23e34a8be0d5",
            "stdout_sha256": "18cd1addf3c87021187bb32091a8b58c98ca95f0df5e98a97ecc8d7a0cb94127",
            "stderr_sha256": "4355a46b19d348dc2f57c046f8ef63d4538ebb936000f3c9ee954a27460dd865",
            "exit_code": 65,
            "diagnostics": 1,
            "warnings": 0,
        },
        "integration": {
            "source_commit": "5975c961b735f0afa367419cdc89da46b8eb79b9",
            "source_sha256": "ad8256715569a0b2e28f7012d2c662ddb365860586a644ac4c31ead36e382f63",
            "stdout_sha256": "b44a56c56e7a8c7c3d59154fd3eb8e0e8bf56edd48b674eec225cece07642776",
            "stderr_sha256": "4355a46b19d348dc2f57c046f8ef63d4538ebb936000f3c9ee954a27460dd865",
            "exit_code": 65,
            "diagnostics": 1,
            "warnings": 0,
        },
    } or any(
        type(row[key]) is not int
        for row in review["observed_scans"].values()
        for key in ("exit_code", "diagnostics", "warnings")
    ):
        raise ValueError("research source followup observed scan changed")
    old_key = (path, transition["old_line"], diagnostic)
    new_key = (path, transition["new_line"], diagnostic)
    if (
        files.get(path) != transition["old_blob"]
        or Counter({key: count for key, count in findings.items() if key[0] == path})
        != Counter({old_key: 1})
        or path in warnings
    ):
        raise ValueError("research source followup does not match its prior review")
    current_files = dict(files)
    current_findings = Counter(findings)
    current_files[path] = transition["new_blob"]
    del current_findings[old_key]
    current_findings[new_key] = 1
    return current_files, current_findings, Counter(warnings)


def load_main_machine_review(data, expected_digest):
    """Keep three reviewed encoded inputs separate from all earlier reviews."""
    if hashlib.sha256(data).hexdigest() != expected_digest:
        raise ValueError("main machine material review changed")
    review = json.loads(data)
    if (
        review.get("source_commit") != "2606acfd6b0a7e99e33a888316bd999efaf89c85"
        or review.get("source_tree") != "7cf4bb1f9652cab5feb16f4a47c236df9d8600a5"
        or review.get("prior_reviews")
        != {
            "research_material": CURRENT_RESEARCH_MATERIAL_DIGEST,
            "research_source_followup": CURRENT_RESEARCH_SOURCE_FOLLOWUP_DIGEST,
        }
        or review.get("independent_review_sha256")
        != "c1859876e3b72705a84c2cebf0fe085a62a936c36a63a9a0ba8d579e4826bc8b"
        or review.get("observed_scan")
        != {
            "checker_source_commit": "574c76f3a279f270a40b55cc4411c2755a9f7761",
            "checker_source_tree": "5c8b40a75b4ebfec238935d41dcdf2a4262db09b",
            "stdout_sha256": "954b0aabb923d50abccd92835818846a05bd3b27de2c81f9eb4f83a2ae647d86",
            "stderr_sha256": "454b772a74d14575527a003016bfd18706443e801094092ce493015330defd6e",
            "previous_diagnostics": 1348,
            "observed_diagnostics": 1351,
            "previous_warnings": 17,
            "observed_warnings": 17,
        }
        or review.get("qualification_granted") is not False
    ):
        raise ValueError("main machine material source or review context changed")
    bindings = {
        "research/cell_system_review_20261231/gaussian_prior_native78_github_r0/prototype/FIXTURE_SOURCE_R0.json": (
            "33d17feadcbfdf93a11709294c05bc6ae0fa18c4",
            25,
            "ee1f403f42bd7d06b19891225f2721733b8fd687256648480760a7c2d99f1f9a",
        ),
        "research/cell_system_review_20261231/gaussian_prior_native78_github_r0_review/PUBLIC_FULL_SOURCE_R3.json": (
            "2b1cc30b0debb3a0104a590e91e6470ccce0b6f6",
            190,
            "ee1f403f42bd7d06b19891225f2721733b8fd687256648480760a7c2d99f1f9a",
        ),
        "tools/hcsn/stateful_linear_operator_20261231_r19/bounded_risk_admission_20270102/runs/optimizer_pocket4_v1/RUN_FROZEN_V1.py": (
            "b0952d62d27b5e60ac338d5381444363560b90fd",
            21,
            "c24778df93ea31d6402fc234c9227ccc80fded0ef0efd28aa14c5b0932588ef2",
        ),
    }
    entries = review.get("entries")
    if not isinstance(entries, list) or len(entries) != len(bindings):
        raise ValueError("main machine material file scope changed")
    for entry in entries:
        path = entry.get("path")
        if path not in bindings:
            raise ValueError("unreviewed main machine material path")
        blob, line, diagnostic = bindings[path]
        if (
            entry.get("blob") != blob
            or entry.get("diagnostics")
            != [{"line": line, "diagnostic_sha256": diagnostic, "count": 1}]
            or not isinstance(entry.get("review_note"), str)
            or not entry["review_note"].strip()
        ):
            raise ValueError("main machine material source or diagnostic scope changed")
    return _load_current_scan_review(
        data,
        expected_digest,
        "task-authorized-main-machine-material-review",
        (3, 3, 0),
        {"encoded source payload"},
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
        historical_files = dict(files)
        historical_sources, files = historical_replay_plan(historical_files)
        historical_inputs = sorted(historical_files)
        files.update(
            {REVIEWED_CONFIG_PATH: CONFIG_BLOB, REVIEWED_IGNORE_PATH: IGNORE_BLOB}
        )
        current_path = root / CURRENT_REVIEW_PATH
        base_current_review = load_current_review(
            current_path.read_bytes(), CURRENT_REVIEW_DIGEST
        )
        current_blob = actual_blob(root, CURRENT_REVIEW_PATH)
        supplement_path = root / CURRENT_SUPPLEMENT_PATH
        supplement = load_current_supplement(
            supplement_path.read_bytes(), CURRENT_SUPPLEMENT_DIGEST
        )
        supplement_blob = actual_blob(root, CURRENT_SUPPLEMENT_PATH)
        integration_path = root / CURRENT_INTEGRATION_PATH
        integration = load_integration_review(
            integration_path.read_bytes(), CURRENT_INTEGRATION_DIGEST
        )
        integration_blob = actual_blob(root, CURRENT_INTEGRATION_PATH)
        current_files, current_expected, current_warnings = combine_current_reviews(
            combine_current_reviews(base_current_review, supplement), integration
        )
        main_sync_path = root / CURRENT_MAIN_SYNC_PATH
        main_sync = load_main_sync_review(
            main_sync_path.read_bytes(), CURRENT_MAIN_SYNC_DIGEST
        )
        main_sync_blob = actual_blob(root, CURRENT_MAIN_SYNC_PATH)
        current_files, current_expected, current_warnings = combine_main_sync_review(
            (current_files, current_expected, current_warnings), main_sync
        )
        continuation_path = root / CURRENT_MAIN_CONTINUATION_PATH
        continuation = load_main_continuation_review(
            continuation_path.read_bytes(), CURRENT_MAIN_CONTINUATION_DIGEST
        )
        continuation_blob = actual_blob(root, CURRENT_MAIN_CONTINUATION_PATH)
        current_files, current_expected, current_warnings = combine_current_reviews(
            (current_files, current_expected, current_warnings), continuation
        )
        capsule_path = root / CURRENT_SOURCE_CAPSULE_PATH
        capsule = load_source_capsule_review(
            capsule_path.read_bytes(), CURRENT_SOURCE_CAPSULE_DIGEST
        )
        capsule_blob = actual_blob(root, CURRENT_SOURCE_CAPSULE_PATH)
        current_files, current_expected, current_warnings = combine_current_reviews(
            (current_files, current_expected, current_warnings), capsule
        )
        material_path = root / CURRENT_RESEARCH_MATERIAL_PATH
        material = load_research_material_review(
            material_path.read_bytes(), CURRENT_RESEARCH_MATERIAL_DIGEST
        )
        material_blob = actual_blob(root, CURRENT_RESEARCH_MATERIAL_PATH)
        followup_path = root / CURRENT_RESEARCH_SOURCE_FOLLOWUP_PATH
        material = apply_research_source_followup(
            material,
            followup_path.read_bytes(),
            CURRENT_RESEARCH_SOURCE_FOLLOWUP_DIGEST,
        )
        followup_blob = actual_blob(root, CURRENT_RESEARCH_SOURCE_FOLLOWUP_PATH)
        current_files, current_expected, current_warnings = combine_current_reviews(
            (current_files, current_expected, current_warnings), material
        )
        machine_path = root / CURRENT_MAIN_MACHINE_PATH
        machine = load_main_machine_review(
            machine_path.read_bytes(), CURRENT_MAIN_MACHINE_DIGEST
        )
        machine_blob = actual_blob(root, CURRENT_MAIN_MACHINE_PATH)
        current_files, current_expected, current_warnings = combine_current_reviews(
            (current_files, current_expected, current_warnings), machine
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
            replay_root = Path(tmp).resolve() / "historical-tree"
            materialize_historical_replay(
                root, replay_root, historical_files, historical_sources
            )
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
                cwd=replay_root,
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
        if actual_blob(root, CURRENT_SUPPLEMENT_PATH) != supplement_blob:
            raise ValueError("current scan supplement changed during scan")
        if actual_blob(root, CURRENT_INTEGRATION_PATH) != integration_blob:
            raise ValueError("integration scan review changed during scan")
        if actual_blob(root, CURRENT_MAIN_SYNC_PATH) != main_sync_blob:
            raise ValueError("main scan review changed during scan")
        if actual_blob(root, CURRENT_MAIN_CONTINUATION_PATH) != continuation_blob:
            raise ValueError("main continuation review changed during scan")
        if actual_blob(root, CURRENT_SOURCE_CAPSULE_PATH) != capsule_blob:
            raise ValueError("fixed source capsule review changed during scan")
        if actual_blob(root, CURRENT_RESEARCH_MATERIAL_PATH) != material_blob:
            raise ValueError("research material review changed during scan")
        if actual_blob(root, CURRENT_RESEARCH_SOURCE_FOLLOWUP_PATH) != followup_blob:
            raise ValueError("research source followup changed during scan")
        if actual_blob(root, CURRENT_MAIN_MACHINE_PATH) != machine_blob:
            raise ValueError("main machine material review changed during scan")
        verify_files(root, files)
        verify_files(root, current_files)
        load_ledger(ledger_path.read_bytes(), LEDGER_DIGEST)
        load_frozen_addendum(addendum_path.read_bytes(), ADDENDUM_DIGEST)
        load_current_review(current_path.read_bytes(), CURRENT_REVIEW_DIGEST)
        load_current_supplement(supplement_path.read_bytes(), CURRENT_SUPPLEMENT_DIGEST)
        load_integration_review(
            integration_path.read_bytes(), CURRENT_INTEGRATION_DIGEST
        )
        load_main_sync_review(main_sync_path.read_bytes(), CURRENT_MAIN_SYNC_DIGEST)
        load_main_continuation_review(
            continuation_path.read_bytes(), CURRENT_MAIN_CONTINUATION_DIGEST
        )
        load_source_capsule_review(
            capsule_path.read_bytes(), CURRENT_SOURCE_CAPSULE_DIGEST
        )
        apply_research_source_followup(
            load_research_material_review(
                material_path.read_bytes(), CURRENT_RESEARCH_MATERIAL_DIGEST
            ),
            followup_path.read_bytes(),
            CURRENT_RESEARCH_SOURCE_FOLLOWUP_DIGEST,
        )
        load_main_machine_review(machine_path.read_bytes(), CURRENT_MAIN_MACHINE_DIGEST)
        verify_frozen_bindings(root, addendum)
        verify_findings(findings, current_expected)
        print(
            "The original 220 diagnostics and 16 encoding warnings match their "
            "reviewed source, configuration and ignore-file bytes. "
            "The separate 4 frozen publication diagnostics match their "
            "source, freeze and manifest bindings. "
            "The current full-repository scan matches exactly the original "
            "132 diagnostics and 3 encoding warnings plus the separately reviewed "
            "538 diagnostics and 13 encoding warnings, plus the separate integration "
            "review of 65 diagnostics and no encoding warnings, plus the separate main "
            "review of 22 diagnostics and no encoding warnings, plus the separate main continuation review of 120 diagnostics and no encoding warnings. The 3 identical "
            "diagnostics in the explicitly bound shared source are counted once. "
            "The separate fixed source capsule review adds exactly 1 diagnostic "
            "and no encoding warnings. "
            "The separate research material review adds exactly 473 diagnostics "
            "and 1 encoding warning in 28 exact source files. "
            "A separate source followup moves one unchanged diagnostic to its "
            "exact reviewed current line without adding any findings. "
            "The separate current main machine material review adds exactly "
            "3 diagnostics and no encoding warnings in 3 exact source files. "
            "All configuration, exact-line "
            "exclusions and evidence remain bound to their reviewed bytes. "
            "No additional spelling diagnostic was accepted."
        )
        return 0
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        print(f"Codespell evidence check failed: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
