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

LEDGER_DIGEST = "498f40fd21f20086980ef9a321a3d52c7e171a3e751b7cc2cfaf5b93b55b7d2e"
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
            "498f40fd21f20086980ef9a321a3d52c7e171a3e751b7cc2cfaf5b93b55b7d2e"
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
CURRENT_RETAINED_EVIDENCE_PATH = (
    "scripts/codespell_retained_evidence_review_20270102.json"
)
CURRENT_RETAINED_EVIDENCE_DIGEST = (
    "76e5d845e41ed1f941d954eed8061d1e462e0088082d6286e17f338ee980ad5a"
)
CURRENT_RETAINED_EVIDENCE_COMMIT = "142afe5d3e953cdae01d5d0717ed2838a6ac5a1e"
CURRENT_FROZEN_WRAPPER_PATH = "scripts/codespell_frozen_wrapper_review_20270102.json"
CURRENT_FROZEN_WRAPPER_DIGEST = (
    "02e5f9b67c7512dc0caa68cd4fef0324a6b975cff177d1732fdd09d36567c44a"
)
FROZEN_WRAPPER_PREFIX = (
    "research/ndu_portfolio_continuation_20261229/"
    "content_conditional_control_20270101/implementation_r5/"
    "rog_first_execution_wrapper_20270101"
)
FROZEN_WRAPPER_COMMENT_DIGEST = (
    "1e64d2b429a5f42b7ba291efeaed7afb1ef91ab359255d1880963578b18bcf19"
)
RETAINED_EVIDENCE_PRIOR_REVIEWS = {
    "scripts/codespell_evidence_ledger.json": LEDGER_DIGEST,
    ADDENDUM_PATH: ADDENDUM_DIGEST,
    CURRENT_REVIEW_PATH: CURRENT_REVIEW_DIGEST,
    CURRENT_SUPPLEMENT_PATH: CURRENT_SUPPLEMENT_DIGEST,
    CURRENT_INTEGRATION_PATH: CURRENT_INTEGRATION_DIGEST,
    CURRENT_MAIN_SYNC_PATH: CURRENT_MAIN_SYNC_DIGEST,
    CURRENT_MAIN_CONTINUATION_PATH: CURRENT_MAIN_CONTINUATION_DIGEST,
    CURRENT_SOURCE_CAPSULE_PATH: CURRENT_SOURCE_CAPSULE_DIGEST,
}
CURRENT_MERGE_PAYLOAD_PATH = "scripts/codespell_merge_payload_review_20270102.json"
CURRENT_MERGE_PAYLOAD_DIGEST = (
    "6d3c40f5b5801220906e49bfffc1ef38dea6b15e520f9394db5ebbd44aed6eaf"
)
CURRENT_MERGE_PAYLOAD_COMMIT = "47fdfaeba6d0ded3531f61427654b7a1766bfb77"
MERGE_PAYLOAD_ENTRY_SOURCES = {
    (
        "research/cell_system_review_20261231/"
        "gaussian_prior_native78_github_r0/prototype/FIXTURE_SOURCE_R0.json"
    ): "33b3d2757b91f142b76acc3d07b2e3d780238778",
    (
        "research/cell_system_review_20261231/"
        "gaussian_prior_native78_github_r0_review/PUBLIC_FULL_SOURCE_R3.json"
    ): "33b3d2757b91f142b76acc3d07b2e3d780238778",
    (
        "tools/hcsn/stateful_linear_operator_20261231_r19/"
        "bounded_risk_admission_20270102/runs/optimizer_pocket4_v1/RUN_FROZEN_V1.py"
    ): "33b3d2757b91f142b76acc3d07b2e3d780238778",
    (
        "research/cell_system_review_20261231/"
        "gaussian_prior_native78_github_r1/prototype/FIXTURE_SOURCE_R0.json"
    ): "47fdfaeba6d0ded3531f61427654b7a1766bfb77",
    (
        "research/cell_system_review_20261231/"
        "gaussian_prior_native78_r4_review/SOURCE_CAPSULE_R4.json"
    ): "47fdfaeba6d0ded3531f61427654b7a1766bfb77",
}
MERGE_PAYLOAD_PRIOR_REVIEWS = {
    **RETAINED_EVIDENCE_PRIOR_REVIEWS,
    CURRENT_RETAINED_EVIDENCE_PATH: CURRENT_RETAINED_EVIDENCE_DIGEST,
    CURRENT_FROZEN_WRAPPER_PATH: CURRENT_FROZEN_WRAPPER_DIGEST,
}
CURRENT_CONTINUITY_REVIEW_PATH = (
    "scripts/codespell_continuity_source_review_20270102.json"
)
CURRENT_CONTINUITY_REVIEW_DIGEST = (
    "385088d6b42f4022fb2b2ae3f33ce6fecd6b56b3b56f880452b5221ec5be5ddc"
)
CURRENT_CONTINUITY_SOURCE_COMMIT = "47fdfaeba6d0ded3531f61427654b7a1766bfb77"
CONTINUITY_SOURCE_PATH = (
    "research/ndu_portfolio_continuation_20261229/RESEARCH_CONTINUITY_ZH.md"
)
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


def load_retained_evidence_review(data, expected_digest):
    """Bind the later retained originals without altering any earlier review."""
    if hashlib.sha256(data).hexdigest() != expected_digest:
        raise ValueError("retained evidence review changed")
    review = json.loads(data)
    if (
        review.get("source_commit") != CURRENT_RETAINED_EVIDENCE_COMMIT
        or review.get("prior_reviews") != RETAINED_EVIDENCE_PRIOR_REVIEWS
        or any(
            not isinstance(entry.get("review_note"), str)
            or not entry["review_note"].strip()
            for entry in review["entries"]
        )
    ):
        raise ValueError("retained evidence source or prior review changed")
    return _load_current_scan_review(
        data,
        expected_digest,
        "task-authorized-retained-evidence-review",
        (27, 472, 1),
        CURRENT_REVIEW_BASES | {"program identifier"},
    )


def load_merge_payload_review(data, expected_digest):
    """Bind five later encoded carriers without changing published reviews."""
    if hashlib.sha256(data).hexdigest() != expected_digest:
        raise ValueError("merge payload review changed")
    review = json.loads(data)
    if (
        review.get("source_commit") != CURRENT_MERGE_PAYLOAD_COMMIT
        or review.get("prior_reviews") != MERGE_PAYLOAD_PRIOR_REVIEWS
        or review.get("entry_source_commits") != MERGE_PAYLOAD_ENTRY_SOURCES
        or {entry["path"] for entry in review["entries"]}
        != set(MERGE_PAYLOAD_ENTRY_SOURCES)
        or any(
            not isinstance(entry.get("review_note"), str)
            or not entry["review_note"].strip()
            for entry in review["entries"]
        )
    ):
        raise ValueError("merge payload source or prior review changed")
    return _load_current_scan_review(
        data,
        expected_digest,
        "task-authorized-merge-payload-review",
        (5, 5, 0),
        {"encoded source payload"},
    )


def apply_continuity_source_review(data, expected_digest, current):
    """Replace one reviewed source identity and its unchanged citation coordinate."""
    if hashlib.sha256(data).hexdigest() != expected_digest:
        raise ValueError("current source change review changed")
    review = json.loads(data)
    if review.get("source_commit") != CURRENT_CONTINUITY_SOURCE_COMMIT or review.get(
        "prior_reviews"
    ) != {
        **MERGE_PAYLOAD_PRIOR_REVIEWS,
        CURRENT_MERGE_PAYLOAD_PATH: CURRENT_MERGE_PAYLOAD_DIGEST,
    }:
        raise ValueError("current source change or prior reviews changed")
    reviewed_files, reviewed_expected, reviewed_warnings = _load_current_scan_review(
        data,
        expected_digest,
        "task-authorized-current-source-change-review",
        (1, 1, 0),
        {"mathematical identifier or published author address"},
    )
    path = CONTINUITY_SOURCE_PATH
    diagnostic = "c103e8acc9f58c867a139b990a7f2cc3a6377841783d09f8e0f28dbbdad2f1e2"
    previous = Counter({(path, 41, diagnostic): 1})
    replacement = Counter({(path, 46, diagnostic): 1})
    binding = review.get("current_main_changed_source_review")
    if not isinstance(binding, dict) or not isinstance(
        binding.get("previous_reviewed_entry"), dict
    ):
        raise ValueError("current source change binding is required")
    entry = binding["previous_reviewed_entry"]
    current_files, current_expected, current_warnings = current
    selected = Counter(
        {key: count for key, count in current_expected.items() if key[0] == path}
    )
    if (
        binding.get("previous_source_commit") != CURRENT_RETAINED_EVIDENCE_COMMIT
        or binding.get("previous_review_path") != CURRENT_RETAINED_EVIDENCE_PATH
        or binding.get("previous_review_sha256") != CURRENT_RETAINED_EVIDENCE_DIGEST
        or binding.get("new_source_commit") != CURRENT_CONTINUITY_SOURCE_COMMIT
        or binding.get("new_source_blob") != "8254b1a47cec3af0ea7ab1f33a7ea9588ca18eca"
        or entry.get("path") != path
        or entry.get("blob") != "155ab3cefab3106cb9c53409e729bbb65d4144f6"
        or entry.get("diagnostics")
        != [{"line": 41, "diagnostic_sha256": diagnostic, "count": 1}]
        or any(
            type(entry["diagnostics"][0][name]) is not int for name in ("line", "count")
        )
        or set(reviewed_files) != CURRENT_CONFIG_PATHS | {path}
        or reviewed_files.get(path) != "8254b1a47cec3af0ea7ab1f33a7ea9588ca18eca"
        or current_files.get(path) != entry["blob"]
        or any(
            current_files.get(name) != reviewed_files[name]
            for name in CURRENT_CONFIG_PATHS
        )
        or selected != previous
        or reviewed_expected != replacement
        or path in current_warnings
        or reviewed_warnings
        or not isinstance(review["entries"][0].get("review_note"), str)
        or not review["entries"][0]["review_note"].strip()
    ):
        raise ValueError(
            "current source change must retain its exact single citation scope"
        )
    files = dict(current_files)
    files[path] = reviewed_files[path]
    return files, current_expected - previous + replacement, current_warnings.copy()


def load_frozen_wrapper_review(data, expected_digest):
    """Keep one original comment bound to its source freeze and qualification."""
    if hashlib.sha256(data).hexdigest() != expected_digest:
        raise ValueError("frozen wrapper review changed")
    review = json.loads(data)
    if (
        review.get("source_commit") != CURRENT_RETAINED_EVIDENCE_COMMIT
        or review.get("prior_reviews") != RETAINED_EVIDENCE_PRIOR_REVIEWS
        or review.get("retained_evidence_review_sha256")
        != CURRENT_RETAINED_EVIDENCE_DIGEST
    ):
        raise ValueError("frozen wrapper source or prior review changed")
    files, expected, warnings = _load_current_scan_review(
        data,
        expected_digest,
        "task-authorized-frozen-wrapper-source-review",
        (1, 1, 0),
        {"frozen source comment"},
    )
    entry = review["entries"][0]
    if (
        entry["path"] != FROZEN_WRAPPER_PREFIX + "/collect_evidence.py"
        or type(entry.get("bytes")) is not int
        or not 0 < entry["bytes"] <= 65536
        or not isinstance(entry.get("sha256"), str)
        or not HEX64.fullmatch(entry["sha256"])
        or not isinstance(entry.get("review_note"), str)
        or not entry["review_note"].strip()
        or entry["diagnostics"]
        != [
            {
                "line": 111,
                "diagnostic_sha256": FROZEN_WRAPPER_COMMENT_DIGEST,
                "count": 1,
            }
        ]
    ):
        raise ValueError("frozen wrapper comment scope changed")
    binding_names = {
        "source_freeze": "WRAPPER_FREEZE.json",
        "projection_qualification": "PROJECTION_QUALIFICATION_V3.json",
    }
    if set(review["bindings"]) != set(binding_names):
        raise ValueError("both frozen wrapper provenance bindings are required")
    for key, name in binding_names.items():
        row = review["bindings"][key]
        if (
            row["path"] != FROZEN_WRAPPER_PREFIX + "/" + name
            or not isinstance(row.get("blob"), str)
            or not HEX40.fullmatch(row["blob"])
            or type(row.get("bytes")) is not int
            or not 0 < row["bytes"] <= 65536
            or not isinstance(row.get("sha256"), str)
            or not HEX64.fullmatch(row["sha256"])
        ):
            raise ValueError("invalid frozen wrapper provenance binding")
        files[row["path"]] = row["blob"]
    return review, (files, expected, warnings)


def verify_frozen_wrapper_bindings(root, review):
    """Require both retained provenance records to identify the same source bytes."""
    entry = review["entries"][0]
    data = (root / entry["path"]).read_bytes()
    identity = {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
    if any(entry[key] != value for key, value in identity.items()):
        raise ValueError("frozen wrapper source identity changed")
    records = {}
    for key, row in review["bindings"].items():
        raw = (root / row["path"]).read_bytes()
        if len(raw) != row["bytes"] or hashlib.sha256(raw).hexdigest() != row["sha256"]:
            raise ValueError("frozen wrapper provenance bytes changed")
        records[key] = json.loads(raw)
    freeze = records["source_freeze"]
    qualification = records["projection_qualification"]
    if (
        freeze.get("schema") != "hepta.content-dominance-wrapper-source.v1"
        or qualification.get("schema") != "hepta.r5.wrapper-projection-qualification.v1"
        or qualification.get("source_prepost_equal") is not True
        or freeze.get("files", {}).get("collect_evidence.py") != identity
        or qualification.get("sources", {}).get("collect_evidence.py") != identity
    ):
        raise ValueError("frozen wrapper source and provenance do not agree")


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
        retained_path = root / CURRENT_RETAINED_EVIDENCE_PATH
        retained = load_retained_evidence_review(
            retained_path.read_bytes(), CURRENT_RETAINED_EVIDENCE_DIGEST
        )
        retained_blob = actual_blob(root, CURRENT_RETAINED_EVIDENCE_PATH)
        current_files, current_expected, current_warnings = combine_current_reviews(
            (current_files, current_expected, current_warnings), retained
        )
        wrapper_path = root / CURRENT_FROZEN_WRAPPER_PATH
        wrapper_review, wrapper = load_frozen_wrapper_review(
            wrapper_path.read_bytes(), CURRENT_FROZEN_WRAPPER_DIGEST
        )
        wrapper_blob = actual_blob(root, CURRENT_FROZEN_WRAPPER_PATH)
        current_files, current_expected, current_warnings = combine_current_reviews(
            (current_files, current_expected, current_warnings), wrapper
        )
        payload_path = root / CURRENT_MERGE_PAYLOAD_PATH
        payload_review = load_merge_payload_review(
            payload_path.read_bytes(), CURRENT_MERGE_PAYLOAD_DIGEST
        )
        payload_blob = actual_blob(root, CURRENT_MERGE_PAYLOAD_PATH)
        current_files, current_expected, current_warnings = combine_current_reviews(
            (current_files, current_expected, current_warnings), payload_review
        )
        continuity_path = root / CURRENT_CONTINUITY_REVIEW_PATH
        continuity_blob = actual_blob(root, CURRENT_CONTINUITY_REVIEW_PATH)
        continuity_original = (current_files, current_expected, current_warnings)
        current_files, current_expected, current_warnings = (
            apply_continuity_source_review(
                continuity_path.read_bytes(),
                CURRENT_CONTINUITY_REVIEW_DIGEST,
                continuity_original,
            )
        )
        if sys.version_info < (3, 11):
            raise ValueError("the scanner requires Python with built-in TOML support")
        scanner = [sys.executable, "-I", "-B", "-m", "codespell_lib"]
        verify_files(root, files)
        verify_files(root, current_files)
        verify_frozen_bindings(root, addendum)
        verify_frozen_wrapper_bindings(root, wrapper_review)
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
        if actual_blob(root, CURRENT_RETAINED_EVIDENCE_PATH) != retained_blob:
            raise ValueError("retained evidence review changed during scan")
        if actual_blob(root, CURRENT_FROZEN_WRAPPER_PATH) != wrapper_blob:
            raise ValueError("frozen wrapper review changed during scan")
        if actual_blob(root, CURRENT_MERGE_PAYLOAD_PATH) != payload_blob:
            raise ValueError("merge payload review changed during scan")
        if actual_blob(root, CURRENT_CONTINUITY_REVIEW_PATH) != continuity_blob:
            raise ValueError("current source change review changed during scan")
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
        load_retained_evidence_review(
            retained_path.read_bytes(), CURRENT_RETAINED_EVIDENCE_DIGEST
        )
        load_frozen_wrapper_review(
            wrapper_path.read_bytes(), CURRENT_FROZEN_WRAPPER_DIGEST
        )
        load_merge_payload_review(
            payload_path.read_bytes(), CURRENT_MERGE_PAYLOAD_DIGEST
        )
        apply_continuity_source_review(
            continuity_path.read_bytes(),
            CURRENT_CONTINUITY_REVIEW_DIGEST,
            continuity_original,
        )
        verify_frozen_bindings(root, addendum)
        verify_frozen_wrapper_bindings(root, wrapper_review)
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
            "The separate retained evidence review adds exactly 472 diagnostics "
            "and 1 encoding warning. One original frozen wrapper comment is "
            "separately bound to its source freeze and projection qualification. "
            "The separate later merge payload review adds exactly 5 diagnostics "
            "and no encoding warnings. "
            "One separately reviewed current source retains its single citation "
            "diagnostic under its exact revised source identity and coordinate. "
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
