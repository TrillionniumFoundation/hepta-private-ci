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

LEDGER_DIGEST = "b155945f95e214b14c8ce4852e8cc8c1c71e2d3562b43447bd9b78647d4c6e59"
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
        "current_blob": "6452bea856c55a30274e5a892cb93016dac359a6",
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
            "b155945f95e214b14c8ce4852e8cc8c1c71e2d3562b43447bd9b78647d4c6e59"
        ),
        "prior_blob": "19fca2fe7e490e1f214404d8c849fb681f1ee210",
        "current_blob": "6452bea856c55a30274e5a892cb93016dac359a6",
    }
}
CURRENT_NDU_EVOLUTION_PATH = "scripts/codespell_ndu_evolution_review.json"
CURRENT_NDU_EVOLUTION_DIGEST = (
    "72731ec51e6c3e07398117f706174fa58ba0527402cb6c64f8254ca476a3a41a"
)
CURRENT_NDU_EVOLUTION_COMMIT = "565e0daa7b861b4f1d2f731a4bc57c58f8fe5570"
CURRENT_NDU_EVOLUTION_TREE = "c1a668ed75ed2e0ac1826487c60028d945541200"
NDU_EVOLUTION_SOURCE_PATH = (
    "research/ndu_portfolio_continuation_20261229/CONTROL_ARCHITECTURE_V2_ZH.md"
)
NDU_EVOLUTION_CURRENT_BLOB = "5172f8a3cec386f4934b0e9f1544101cb5cf1699"
CURRENT_RESEARCH_CONTINUATION_PATH = (
    "scripts/codespell_research_continuation_review.json"
)
CURRENT_RESEARCH_CONTINUATION_DIGEST = (
    "96ffa01c7e406229a52039b8cc30728cf0fd07f8adbd3fa5b09df0a4dcf92f2f"
)
CURRENT_RESEARCH_CONTINUATION_COMMIT = "0883431f220195b4a2a58be66566f5bf7fba0d42"
CURRENT_RESEARCH_CONTINUATION_TREE = "b9e2e80bf89956d11a98fa8f075a6c0d241c1700"
RESEARCH_CONTINUATION_SOURCES = {
    "research/cell_system_review_20261231/risk_boundary_r0/source/SOURCE_CONSTRUCTION_R0.json": {
        "blob": "47c0c44e341dcb54858ef8da4ee79981986d4189",
        "review_basis": "preserved source identifier",
        "diagnostics": [
            {
                "line": 4803,
                "diagnostic_sha256": "cdd236f18279bfc466bf1cbfad3c5a76e45436e9bec6e669ba8ae943cab7509d",
                "count": 1,
            }
        ],
    },
    "research/cell_system_review_20261231/risk_boundary_r0/source/generate_hia.py": {
        "blob": "695507d8a5c79d4cb3b4fb4156c1dec64a0e03c0",
        "review_basis": "preserved source identifier",
        "diagnostics": [
            {
                "line": 137,
                "diagnostic_sha256": "cdd236f18279bfc466bf1cbfad3c5a76e45436e9bec6e669ba8ae943cab7509d",
                "count": 1,
            },
            {
                "line": 139,
                "diagnostic_sha256": "cdd236f18279bfc466bf1cbfad3c5a76e45436e9bec6e669ba8ae943cab7509d",
                "count": 2,
            },
            {
                "line": 140,
                "diagnostic_sha256": "cdd236f18279bfc466bf1cbfad3c5a76e45436e9bec6e669ba8ae943cab7509d",
                "count": 1,
            },
        ],
    },
    "research/ndu_portfolio_continuation_20261229/marked_event_cost_closure_20270101/README_ZH.md": {
        "blob": "b5ce3a8126f51c172459f61c6e5e1992e7f15d1a",
        "review_basis": "citation URL hostname",
        "diagnostics": [
            {
                "line": 144,
                "diagnostic_sha256": "c103e8acc9f58c867a139b990a7f2cc3a6377841783d09f8e0f28dbbdad2f1e2",
                "count": 1,
            }
        ],
    },
}
RESEARCH_CONTINUATION_FROZEN_SOURCES = {
    "research/cell_system_review_20261231/risk_boundary_r0/PROTOCOL_R0.json": "98f42f3b6f51dd78f294e60f123e15413e8f6927",
    "research/cell_system_review_20261231/risk_boundary_r0/ORIGINAL_RESULT_R2.json": "a917dce39a160512506562350e859728c8e6516f",
}
CURRENT_MAIN_TRANSPORT_PATH = "scripts/codespell_main_transport_review.json"
CURRENT_MAIN_TRANSPORT_DIGEST = (
    "b416fa3dfdc0acfa1f124227735df4d0e9bcd93129c8364306607277b3b936e4"
)
CURRENT_MAIN_TRANSPORT_COMMIT = "0883431f220195b4a2a58be66566f5bf7fba0d42"
CURRENT_MAIN_TRANSPORT_TREE = "b9e2e80bf89956d11a98fa8f075a6c0d241c1700"
MAIN_TRANSPORT_INTEGRITY_REVIEW = (
    "de202f4073cbf6d5b35c04c3c2ac9861d1749a25ee3fcf003b54acbb6b38f866"
)
MAIN_TRANSPORT_SOURCES = {
    "research/cell_system_review_20261231/fee_risk_saved_independent_r0/PUBLIC_OUTPUTS_TRANSPORT_R0.json": {
        "blob": "92d8c72464a45538773c6236feace43750df4988",
        "review_basis": "encoded source payload",
        "diagnostics": [
            {
                "line": 9,
                "diagnostic_sha256": "8037804cdd8d5593000839906de3c2ea45bb8be8757fc70cd4f3b95de17492a0",
                "count": 1,
            },
            {
                "line": 9,
                "diagnostic_sha256": "cdd236f18279bfc466bf1cbfad3c5a76e45436e9bec6e669ba8ae943cab7509d",
                "count": 1,
            },
            {
                "line": 21,
                "diagnostic_sha256": "0ed9735367adfd12181295970e022d458c1d1c313489c47d712dae549bd5ad98",
                "count": 1,
            },
            {
                "line": 21,
                "diagnostic_sha256": "4e406927f9c38d4e2ea748b4f3e4f2c0ce0ea03431a7acaa654955314e10f62a",
                "count": 1,
            },
            {
                "line": 21,
                "diagnostic_sha256": "7baf59183730d2a37f02d223c62f3c608a1f9b1e73b961eb5f7984182021d6d6",
                "count": 1,
            },
            {
                "line": 21,
                "diagnostic_sha256": "bbf960a640008ddf1bceff81b7e150f55e6d05ea3f2f2ce479f499f42b2b787f",
                "count": 1,
            },
            {
                "line": 33,
                "diagnostic_sha256": "4e406927f9c38d4e2ea748b4f3e4f2c0ce0ea03431a7acaa654955314e10f62a",
                "count": 1,
            },
            {
                "line": 33,
                "diagnostic_sha256": "877d00aa36d5a3c9a54025341cb0f420ff7e03e217f2c1acc67653b35deea968",
                "count": 1,
            },
            {
                "line": 33,
                "diagnostic_sha256": "b7012fbbe8e8be9849241df3a0eaa95b954564e6a6e0f4dc459c85c621950c18",
                "count": 1,
            },
            {
                "line": 33,
                "diagnostic_sha256": "c103e8acc9f58c867a139b990a7f2cc3a6377841783d09f8e0f28dbbdad2f1e2",
                "count": 1,
            },
            {
                "line": 33,
                "diagnostic_sha256": "d0bf1c888c1d858225f4c8d82ef1818feec6c90b0e5b0ae8e29454208c96ae5f",
                "count": 1,
            },
            {
                "line": 33,
                "diagnostic_sha256": "f056c53f5eed0754fae4218a7581e3b27233cc0cdb6886ea257df70729e1c664",
                "count": 1,
            },
            {
                "line": 45,
                "diagnostic_sha256": "01c5e1bc57efb8f5b3c7f9c241d30e194e19c89d0141380a9b2649e9a4361f83",
                "count": 1,
            },
            {
                "line": 45,
                "diagnostic_sha256": "4cba72d94cdf811fb8f971361d8f97ce40d2a6b4374de776c954632055ab6a64",
                "count": 1,
            },
            {
                "line": 45,
                "diagnostic_sha256": "652cf8293b19dd569b1d0285483ba965c713a4aab03b237dbe3c7b92e9e2bd8a",
                "count": 1,
            },
            {
                "line": 45,
                "diagnostic_sha256": "993179bc8778ac362b8a8d136eda58dbad4460cfb90fc70da16860996d08f68d",
                "count": 2,
            },
            {
                "line": 45,
                "diagnostic_sha256": "b9692d0c0cadcf75bc0100dc21747578134f228289153e5ea02d4f36a5545a0e",
                "count": 1,
            },
            {
                "line": 45,
                "diagnostic_sha256": "de1af272c6754c48a966bb625a6e09796f3686f9b565b2eb5547335f901fb734",
                "count": 1,
            },
        ],
    },
    "research/cell_system_review_20261231/fee_risk_saved_independent_r0/SOURCE_PACKET_R0.json": {
        "blob": "12d423c318c83b69f613f5f00b24a50a2101d7a9",
        "review_basis": "preserved source identifier",
        "diagnostics": [
            {
                "line": 17,
                "diagnostic_sha256": "bbf960a640008ddf1bceff81b7e150f55e6d05ea3f2f2ce479f499f42b2b787f",
                "count": 3,
            }
        ],
    },
    "research/cell_system_review_20261231/fee_risk_saved_independent_r0/source/review_saved.py": {
        "blob": "64caa786358018000569619549cae37b0d7f0904",
        "review_basis": "preserved source identifier",
        "diagnostics": [
            {
                "line": 206,
                "diagnostic_sha256": "bbf960a640008ddf1bceff81b7e150f55e6d05ea3f2f2ce479f499f42b2b787f",
                "count": 1,
            },
            {
                "line": 208,
                "diagnostic_sha256": "bbf960a640008ddf1bceff81b7e150f55e6d05ea3f2f2ce479f499f42b2b787f",
                "count": 2,
            },
        ],
    },
    "research/cell_system_review_20261231/gaussian_causal_forecast_r2/SOURCE_PACKET_R1.original.json": {
        "blob": "6d7494331c4d76cee53d53162b1f91bc55ae20e6",
        "review_basis": "encoded source payload",
        "diagnostics": [
            {
                "line": 270,
                "diagnostic_sha256": "ee1f403f42bd7d06b19891225f2721733b8fd687256648480760a7c2d99f1f9a",
                "count": 1,
            }
        ],
    },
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
CURRENT_CONSOLIDATION_PATH = "scripts/codespell_rust_consolidation_review.json"
CURRENT_CONSOLIDATION_DIGEST = (
    "0e7a970ab3eb544764d0207a229ec8150e07e388c7680cfcb0cdd161dda7ebd3"
)
CURRENT_CONSOLIDATION_COMMIT = "bd067165a1f312ce2c621c6094720247081022b7"
CURRENT_CONSOLIDATION_TREE = "648d7306ccc6d01e1890a5522f82da79fc49c601"
CURRENT_CONSOLIDATION_ORIGINS = {
    "75219c41c463eeff0b647e2ee21a5f0d15bb0b7d",
    "387b242aa86ea8a43f9c0dc779db48c00d7fb461",
}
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


HISTORICAL_EVOLUTION_PATH = "scripts/codespell_historical_source_evolution.json"


HISTORICAL_EVOLUTION_DIGEST = (
    "d7c2692e4df955a3bfdfa8f11800da9e16575d882cdca6ed95b2dcf305c6958a"
)


HISTORICAL_EVOLUTION_COMMIT = "16b5b0e18cf217077402a5523f6c42deb2c5db6f"


# The complete nine-source overlap is fixed by both original sealed reviews.
MAIN_RESEARCH_SHARED_SOURCES = {
    "research/cell_system_review_20261231/fee_risk_saved_independent_r0/PUBLIC_OUTPUTS_TRANSPORT_R0.json": "92d8c72464a45538773c6236feace43750df4988",
    "research/cell_system_review_20261231/fee_risk_saved_independent_r0/SOURCE_PACKET_R0.json": "12d423c318c83b69f613f5f00b24a50a2101d7a9",
    "research/cell_system_review_20261231/fee_risk_saved_independent_r0/source/review_saved.py": "64caa786358018000569619549cae37b0d7f0904",
    "research/cell_system_review_20261231/gaussian_causal_forecast_r2/SOURCE_PACKET_R1.original.json": "6d7494331c4d76cee53d53162b1f91bc55ae20e6",
    "research/cell_system_review_20261231/risk_boundary_r0/source/SOURCE_CONSTRUCTION_R0.json": "47c0c44e341dcb54858ef8da4ee79981986d4189",
    "research/cell_system_review_20261231/risk_boundary_r0/source/generate_hia.py": "695507d8a5c79d4cb3b4fb4156c1dec64a0e03c0",
    "research/ndu_portfolio_continuation_20261229/gamma_history_control_v1/actual_rog_v1/ZIP_BYTE_CARRIER_V1.json": "5ace62332bf500aa07ee540f26d28f96c70f5cee",
    "research/ndu_portfolio_continuation_20261229/hia_owner_window_python23_actual_v1/ZIP_BYTE_CARRIER_V1.json": "b48bf51c7974da446b6da6ce04100a9308fdc6f1",
    "research/ndu_portfolio_continuation_20261229/marked_event_cost_closure_20270101/README_ZH.md": "b5ce3a8126f51c172459f61c6e5e1992e7f15d1a",
}
CURRENT_MAIN_RESEARCH_PATH = "scripts/codespell_main_research_scan_review.json"


CURRENT_MAIN_RESEARCH_DIGEST = (
    "8f3f966831e072f7610189a4aeabe733ad4503535cff0a43af884dca8284b78e"
)


CURRENT_MAIN_RESEARCH_COMMIT = "91402508f196aa982ba13515c2e6be7fbc0fe01b"


CURRENT_MAIN_RESEARCH_FOLLOWUP_PATH = (
    "scripts/codespell_main_research_followup_review.json"
)


CURRENT_MAIN_RESEARCH_FOLLOWUP_DIGEST = (
    "c685de26bbb3df2f9995b446594560e754493bde8e94c5a9d736fedaa7cf026f"
)


CURRENT_MAIN_RESEARCH_FOLLOWUP_COMMIT = "929c9570e6c869dbdf27d9303c22146bf5cc2680"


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


def load_consolidation_review(data, expected_digest):
    """Bind newly retained source without changing any earlier review."""
    if hashlib.sha256(data).hexdigest() != expected_digest:
        raise ValueError("Rust consolidation review changed")
    review = json.loads(data)
    prior = {
        "base": CURRENT_REVIEW_DIGEST,
        "supplement": CURRENT_SUPPLEMENT_DIGEST,
        "integration": CURRENT_INTEGRATION_DIGEST,
        "main_sync": CURRENT_MAIN_SYNC_DIGEST,
        "main_continuation": CURRENT_MAIN_CONTINUATION_DIGEST,
        "source_capsule": CURRENT_SOURCE_CAPSULE_DIGEST,
    }
    if (
        review.get("source_commit") != CURRENT_CONSOLIDATION_COMMIT
        or review.get("source_tree") != CURRENT_CONSOLIDATION_TREE
        or review.get("prior_review_sha256") != prior
        or not isinstance(review.get("entries"), list)
        or any(
            not isinstance(entry.get("review_note"), str)
            or not entry["review_note"].strip()
            or entry.get("origin_commit") not in CURRENT_CONSOLIDATION_ORIGINS
            or entry.get("origin_blob") != entry.get("blob")
            for entry in review["entries"]
        )
    ):
        raise ValueError("Rust consolidation source, origin or prior review changed")
    return _load_current_scan_review(
        data,
        expected_digest,
        "task-authorized-rust-consolidation-scan-review",
        (23, 76, 0),
        {"encoded source payload", "retained original source and provenance"},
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


def combine_main_research_review(current, research):
    """Count only the nine reviewed duplicate sources once, with exact evidence."""
    current_files, current_expected, current_warnings = current
    research_files, research_expected, research_warnings = research
    shared = (current_files.keys() & research_files.keys()) - CURRENT_CONFIG_PATHS
    if shared != MAIN_RESEARCH_SHARED_SOURCES.keys():
        raise ValueError("main research shared source scope changed")
    for path in shared:
        original = Counter(
            {key: count for key, count in current_expected.items() if key[0] == path}
        )
        repeated = Counter(
            {key: count for key, count in research_expected.items() if key[0] == path}
        )
        if (
            current_files[path] != MAIN_RESEARCH_SHARED_SOURCES[path]
            or research_files[path] != MAIN_RESEARCH_SHARED_SOURCES[path]
            or not original
            or original != repeated
            or current_warnings.get(path, 0) != 0
            or research_warnings.get(path, 0) != 0
        ):
            raise ValueError(
                "shared main research source bytes, complete diagnostics or warnings differ"
            )
    remaining = (
        {path: blob for path, blob in research_files.items() if path not in shared},
        Counter(
            {
                key: count
                for key, count in research_expected.items()
                if key[0] not in shared
            }
        ),
        Counter(
            {
                path: count
                for path, count in research_warnings.items()
                if path not in shared
            }
        ),
    )
    return combine_current_reviews(current, remaining)


def load_ndu_evolution(data, expected_digest):
    """Bind one reviewed live-source continuation without changing old evidence."""
    if hashlib.sha256(data).hexdigest() != expected_digest:
        raise ValueError("NDU source continuation review changed")
    review = json.loads(data)
    if not isinstance(review, dict):
        raise ValueError("invalid NDU source continuation review")
    path = NDU_EVOLUTION_SOURCE_PATH
    historical = REVIEWED_CURRENT_HISTORICAL_SOURCES[path]
    old = historical["current_blob"]
    digest = "c103e8acc9f58c867a139b990a7f2cc3a6377841783d09f8e0f28dbbdad2f1e2"
    required = {
        "schema": 1,
        "review_state": "task-authorized-exact-source-continuation",
        "scanner_version": SCANNER_VERSION,
        "source_commit": CURRENT_NDU_EVOLUTION_COMMIT,
        "source_tree": CURRENT_NDU_EVOLUTION_TREE,
        "ledger_digest": LEDGER_DIGEST,
        "current_review_digest": CURRENT_REVIEW_DIGEST,
        "path": path,
        "historical_blob": old,
        "historical_source": (
            f"{HISTORICAL_REPLAY_PREFIX}/{old}/{PurePosixPath(path).name}.bin"
        ),
        "current_blob": NDU_EVOLUTION_CURRENT_BLOB,
        "historical_config_blob": CONFIG_BLOB,
        "historical_ignore_blob": IGNORE_BLOB,
        "historical_diagnostics": [
            {"line": 472, "diagnostic_sha256": digest, "count": 1}
        ],
        "current_original_config_diagnostics": [
            {"line": 476, "diagnostic_sha256": digest, "count": 1}
        ],
        "current_diagnostics": [],
        "encoding_warnings": [],
        "source_identities": {
            "historical": {
                "bytes": 66420,
                "sha256": "34ef62919efaac5e4c4e1ebab819c5ca2305895215b54901ef43f236d8ced5f3",
            },
            "current": {
                "bytes": 66989,
                "sha256": "d49a9000e1a8d16d49eaeb45b21440099dbb3cd960a00a20c60d04fb922935b2",
            },
        },
        "citation_line_sha256": (
            "6f086e39a750541b3c8dd124af1434aa95d45297143187e278633234db48903d"
        ),
        "scanner_wheel_sha256": (
            "af2505b335e8573dbd2d384d1c4ef498f4006f4ba2d6fceca01e55b91f52628a"
        ),
    }
    if (
        set(review) != set(required) | {"review_reason", "scan_receipt_sha256"}
        or any(review.get(key) != value for key, value in required.items())
        or not isinstance(review.get("review_reason"), str)
        or not review["review_reason"].strip()
        or not isinstance(review.get("scan_receipt_sha256"), str)
        or not HEX64.fullmatch(review["scan_receipt_sha256"])
    ):
        raise ValueError("NDU source continuation scope or identity changed")
    return review


def apply_ndu_source_evolution(files, sources, bindings, review):
    """Replay the sealed ledger source and admit only the newly reviewed live blob."""
    path = review["path"]
    old = review["historical_blob"]
    source = review["historical_source"]
    prior = REVIEWED_CURRENT_HISTORICAL_SOURCES[path]["prior_blob"]
    prior_source = HISTORICAL_REPLAY[path]["source"]
    if (
        set(sources) != set(files)
        or files.get(path) != old
        or sources.get(path) != path
        or bindings.get(path) != old
        or bindings.get(prior_source) != prior
        or source in files
        or source in bindings
        or source in sources.values()
    ):
        raise ValueError("NDU continuation does not extend the exact sealed replay")
    result_sources = dict(sources)
    result_bindings = dict(bindings)
    result_sources[path] = source
    result_bindings[source] = old
    result_bindings[path] = review["current_blob"]
    return result_sources, result_bindings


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


def load_research_continuation_review(data, expected_digest):
    """Keep the new main source review separate from every earlier scan."""
    if hashlib.sha256(data).hexdigest() != expected_digest:
        raise ValueError("research continuation review changed")
    review = json.loads(data)
    prior = {
        "base": CURRENT_REVIEW_DIGEST,
        "supplement": CURRENT_SUPPLEMENT_DIGEST,
        "integration": CURRENT_INTEGRATION_DIGEST,
        "main_sync": CURRENT_MAIN_SYNC_DIGEST,
        "main_continuation": CURRENT_MAIN_CONTINUATION_DIGEST,
        "source_capsule": CURRENT_SOURCE_CAPSULE_DIGEST,
        "consolidation": CURRENT_CONSOLIDATION_DIGEST,
        "ndu_source_evolution": CURRENT_NDU_EVOLUTION_DIGEST,
    }
    fields = {
        "schema",
        "review_state",
        "scanner_version",
        "source_commit",
        "source_tree",
        "prior_review_sha256",
        "configuration",
        "entries",
        "existing_encoding_warnings",
        "frozen_source_bindings",
    }
    if (
        not isinstance(review, dict)
        or set(review) != fields
        or review.get("source_commit") != CURRENT_RESEARCH_CONTINUATION_COMMIT
        or review.get("source_tree") != CURRENT_RESEARCH_CONTINUATION_TREE
        or review.get("prior_review_sha256") != prior
        or review.get("frozen_source_bindings") != RESEARCH_CONTINUATION_FROZEN_SOURCES
        or not isinstance(review.get("entries"), list)
        or len(review["entries"]) != len(RESEARCH_CONTINUATION_SOURCES)
    ):
        raise ValueError("research continuation source or review basis changed")
    for entry in review["entries"]:
        if not isinstance(entry, dict) or set(entry) != {
            "path",
            "blob",
            "origin_commit",
            "origin_blob",
            "review_basis",
            "review_note",
            "diagnostics",
        }:
            raise ValueError("research continuation entry fields changed")
        source = RESEARCH_CONTINUATION_SOURCES.get(entry["path"])
        if (
            source is None
            or entry["blob"] != source["blob"]
            or entry["origin_blob"] != source["blob"]
            or entry["origin_commit"] != CURRENT_RESEARCH_CONTINUATION_COMMIT
            or entry["review_basis"] != source["review_basis"]
            or entry["diagnostics"] != source["diagnostics"]
            or not isinstance(entry["review_note"], str)
            or not entry["review_note"].strip()
        ):
            raise ValueError("research continuation exact source or finding changed")
    files, expected, warnings = _load_current_scan_review(
        data,
        expected_digest,
        "task-authorized-research-continuation-scan-review",
        (3, 6, 0),
        {"preserved source identifier", "citation URL hostname"},
    )
    if files.keys() & RESEARCH_CONTINUATION_FROZEN_SOURCES.keys():
        raise ValueError("research continuation evidence overlaps source bindings")
    files.update(RESEARCH_CONTINUATION_FROZEN_SOURCES)
    return files, expected, warnings


def load_main_transport_review(data, expected_digest):
    """Bind the new main source transports without changing earlier reviews."""
    if hashlib.sha256(data).hexdigest() != expected_digest:
        raise ValueError("main transport review changed")
    review = json.loads(data)
    prior = {
        "base": CURRENT_REVIEW_DIGEST,
        "supplement": CURRENT_SUPPLEMENT_DIGEST,
        "integration": CURRENT_INTEGRATION_DIGEST,
        "main_sync": CURRENT_MAIN_SYNC_DIGEST,
        "main_continuation": CURRENT_MAIN_CONTINUATION_DIGEST,
        "source_capsule": CURRENT_SOURCE_CAPSULE_DIGEST,
        "consolidation": CURRENT_CONSOLIDATION_DIGEST,
        "ndu_source_evolution": CURRENT_NDU_EVOLUTION_DIGEST,
        "research_continuation": CURRENT_RESEARCH_CONTINUATION_DIGEST,
    }
    if (
        not isinstance(review, dict)
        or set(review)
        != {
            "schema",
            "review_state",
            "scanner_version",
            "source_commit",
            "source_tree",
            "prior_review_sha256",
            "integrity_review_sha256",
            "configuration",
            "entries",
            "existing_encoding_warnings",
        }
        or review.get("source_commit") != CURRENT_MAIN_TRANSPORT_COMMIT
        or review.get("source_tree") != CURRENT_MAIN_TRANSPORT_TREE
        or review.get("prior_review_sha256") != prior
        or review.get("integrity_review_sha256") != MAIN_TRANSPORT_INTEGRITY_REVIEW
        or not isinstance(review.get("entries"), list)
        or len(review["entries"]) != len(MAIN_TRANSPORT_SOURCES)
    ):
        raise ValueError("main transport source or review basis changed")
    for entry in review["entries"]:
        if not isinstance(entry, dict) or set(entry) != {
            "path",
            "blob",
            "origin_commit",
            "origin_blob",
            "review_basis",
            "review_note",
            "diagnostics",
        }:
            raise ValueError("main transport entry fields changed")
        source = MAIN_TRANSPORT_SOURCES.get(entry["path"])
        if (
            source is None
            or entry["blob"] != source["blob"]
            or entry["origin_blob"] != source["blob"]
            or entry["origin_commit"] != CURRENT_MAIN_TRANSPORT_COMMIT
            or entry["review_basis"] != source["review_basis"]
            or entry["diagnostics"] != source["diagnostics"]
            or not isinstance(entry["review_note"], str)
            or not entry["review_note"].strip()
        ):
            raise ValueError("main transport exact source or finding changed")
    return _load_current_scan_review(
        data,
        expected_digest,
        "task-authorized-main-transport-scan-review",
        (4, 26, 0),
        {"encoded source payload", "preserved source identifier"},
    )


def load_main_research_review(data, expected_digest):
    """Bind later research findings without changing any earlier reviewed scope."""
    if hashlib.sha256(data).hexdigest() != expected_digest:
        raise ValueError("main research scan review changed")
    review = json.loads(data)
    prior = {
        CURRENT_REVIEW_PATH: CURRENT_REVIEW_DIGEST,
        CURRENT_SUPPLEMENT_PATH: CURRENT_SUPPLEMENT_DIGEST,
        CURRENT_INTEGRATION_PATH: CURRENT_INTEGRATION_DIGEST,
        CURRENT_MAIN_SYNC_PATH: CURRENT_MAIN_SYNC_DIGEST,
        CURRENT_MAIN_CONTINUATION_PATH: CURRENT_MAIN_CONTINUATION_DIGEST,
        CURRENT_SOURCE_CAPSULE_PATH: CURRENT_SOURCE_CAPSULE_DIGEST,
    }
    if (
        review.get("source_commit") != CURRENT_MAIN_RESEARCH_COMMIT
        or review.get("prior_review_sha256") != prior
        or any(
            not isinstance(entry.get("review_note"), str)
            or not entry["review_note"].strip()
            for entry in review["entries"]
        )
    ):
        raise ValueError("main research source or prior review changed")
    return _load_current_scan_review(
        data,
        expected_digest,
        "task-authorized-main-research-scan-review",
        (14, 108, 0),
        {
            "encoded source payload",
            "preserved source identifier",
            "citation URL hostname",
            "mathematical identifier",
            "frozen source comment",
        },
    )


CURRENT_MAIN_CUSTODY_PATH = "scripts/codespell_main_source_custody_review.json"
CURRENT_MAIN_CUSTODY_DIGEST = (
    "6a2bf1a4a277e00531cc90a1482e719c29fbe6ed74e290b2d9cd0c15adf63f90"
)
CURRENT_MAIN_CUSTODY_COMMIT = "96e54c8797b4f4979d07402698993a0d210c58d2"
CURRENT_MAIN_CUSTODY_TREE = "5adde511104f81107c84bca62fa324855ebde131"
CURRENT_MAIN_CUSTODY_BINARY_PATH = (
    "tools/hcsn/causal_belief_readout_20270101/runs/github_v1/export/ARTIFACTS.part02"
)
CURRENT_MAIN_CUSTODY_SOURCES = {
    "research/cell_system_review_20261231/fee_act_native_actions_r1_review/SOURCE_TRANSPORT_R1.json": "e12bedb52b518cb206f7fcac27faf185f99dcb63",
    "research/cell_system_review_20261231/fee_act_native_actions_r2_review/COMPLETE_SOURCE_TRANSPORT_R2.json": "f18e613a4437e166f7c1bef5978d10125f720cc4",
    "research/cell_system_review_20261231/fee_act_native_actions_r3_actual/COMPLETE_PUBLIC_TRANSPORT_R3.json": "85c8014432e3517a4aa798f34bfbd2c5272d7cf1",
    "research/cell_system_review_20261231/fee_act_native_actions_r3_review/COMPLETE_SOURCE_TRANSPORT_R3.json": "de48aee5ead891d68a65bc16026cba7a0331d8c0",
    "research/cell_system_review_20261231/gaussian_prior_native_qualification_r1/prototype/FIXTURE_SOURCE_R0.json": "33d17feadcbfdf93a11709294c05bc6ae0fa18c4",
    "research/cell_system_review_20261231/gaussian_prior_native_qualification_review_r1/CONTROL_CAPSULE_R1.json": "3dd9821c4fc6aa8b3aecac6d3498a088c43460af",
    "research/hcsn_fbsde_review_20261231/path_edit_admission_20270102/THEORY_ZH.md": "08425b6d533c0e1ec14936b1bf3a61fd64bf56d7",
    "research/ndu_portfolio_continuation_20261229/RESEARCH_CONTINUITY_ZH.md": "155ab3cefab3106cb9c53409e729bbb65d4144f6",
    "tools/hcsn/causal_belief_readout_20270101/runs/github_v1/export/ARTIFACTS.part02": "8138afde21ac5f48606859338f29a93ba14dda98",
}
CURRENT_MAIN_CUSTODY_BINDINGS = {
    "tools/hcsn/causal_belief_readout_20270101/runs/github_v1/export/ARTIFACTS.part00": "d2e38c03410a5c55531e9a6445926c0af79e5729",
    "tools/hcsn/causal_belief_readout_20270101/runs/github_v1/export/ARTIFACTS.part01": "1bd34b332760018c79e8cb06bd1c603094c57150",
    "tools/hcsn/causal_belief_readout_20270101/runs/github_v1/export/ARTIFACTS.part02": "8138afde21ac5f48606859338f29a93ba14dda98",
    "tools/hcsn/causal_belief_readout_20270101/runs/github_v1/export/ARTIFACTS.part03": "e69de29bb2d1d6434b8b29ae775ad8c2e48c5391",
    "tools/hcsn/causal_belief_readout_20270101/runs/github_v1/export/ARTIFACTS.part04": "e69de29bb2d1d6434b8b29ae775ad8c2e48c5391",
    "tools/hcsn/causal_belief_readout_20270101/runs/github_v1/export/ARTIFACTS.part05": "e69de29bb2d1d6434b8b29ae775ad8c2e48c5391",
    "tools/hcsn/causal_belief_readout_20270101/runs/github_v1/export/ARTIFACTS.part06": "e69de29bb2d1d6434b8b29ae775ad8c2e48c5391",
    "tools/hcsn/causal_belief_readout_20270101/runs/github_v1/export/ARTIFACTS.part07": "e69de29bb2d1d6434b8b29ae775ad8c2e48c5391",
    "tools/hcsn/causal_belief_readout_20270101/runs/github_v1/export/ARTIFACTS.part08": "e69de29bb2d1d6434b8b29ae775ad8c2e48c5391",
    "tools/hcsn/causal_belief_readout_20270101/runs/github_v1/export/ARTIFACTS.part09": "e69de29bb2d1d6434b8b29ae775ad8c2e48c5391",
    "tools/hcsn/causal_belief_readout_20270101/runs/github_v1/export/ARTIFACTS.part10": "e69de29bb2d1d6434b8b29ae775ad8c2e48c5391",
    "tools/hcsn/causal_belief_readout_20270101/runs/github_v1/export/ARTIFACTS.part11": "e69de29bb2d1d6434b8b29ae775ad8c2e48c5391",
    "tools/hcsn/causal_belief_readout_20270101/runs/github_v1/export/ARTIFACTS.part12": "e69de29bb2d1d6434b8b29ae775ad8c2e48c5391",
    "tools/hcsn/causal_belief_readout_20270101/runs/github_v1/export/ARTIFACTS.part13": "e69de29bb2d1d6434b8b29ae775ad8c2e48c5391",
    "tools/hcsn/causal_belief_readout_20270101/runs/github_v1/export/ARTIFACTS.part14": "e69de29bb2d1d6434b8b29ae775ad8c2e48c5391",
    "tools/hcsn/causal_belief_readout_20270101/runs/github_v1/export/ARTIFACTS.part15": "e69de29bb2d1d6434b8b29ae775ad8c2e48c5391",
    "tools/hcsn/causal_belief_readout_20270101/runs/github_v1/export/ARTIFACTS.part16": "e69de29bb2d1d6434b8b29ae775ad8c2e48c5391",
    "tools/hcsn/causal_belief_readout_20270101/runs/github_v1/export/ARTIFACTS.part17": "e69de29bb2d1d6434b8b29ae775ad8c2e48c5391",
    "tools/hcsn/causal_belief_readout_20270101/runs/github_v1/export/ARTIFACTS.part18": "e69de29bb2d1d6434b8b29ae775ad8c2e48c5391",
    "tools/hcsn/causal_belief_readout_20270101/runs/github_v1/export/ARTIFACTS.part19": "e69de29bb2d1d6434b8b29ae775ad8c2e48c5391",
    "tools/hcsn/causal_belief_readout_20270101/runs/github_v1/export/INDEX.json": "82e19e69d0f327c7141512359393b4b7a66294c6",
    "tools/hcsn/causal_belief_readout_20270101/runs/github_v1/export/LOGGED_EXPORT_INDEX.json": "7721b2a47ad94e6a2a1df500281c276894d2d662",
    "tools/hcsn/causal_belief_readout_20270101/runs/github_v1/export/STATUS.json": "74e795da4292c1f13cdbb844631a0ab8a5588504",
}
CURRENT_MAIN_CUSTODY_PRIOR_REVIEWS = (
    (
        "scripts/codespell_current_scan_review.json",
        "cabaeee8f0a47f866e6f59caf95fa4f45d7927e0b3e40a942a7d29e387c7ab5a",
    ),
    (
        "scripts/codespell_current_scan_supplement.json",
        "067b5b0b51708ce193bd9e6e2c57b220f47f150304c00a2e285ba888e2183565",
    ),
    (
        "scripts/codespell_integration_scan_review.json",
        "034157019b735d145d67eca187ac4f3151b1651d9a6a823f53f830e2cb34e6ed",
    ),
    (
        "scripts/codespell_main_sync_scan_review.json",
        "28da4e885c569315b25d38281354cb5ad48c5fd56b6fa5be570a4395d0942c81",
    ),
    (
        "scripts/codespell_main_continuation_review.json",
        "3a21fe7404b12bba54ef82ef115d61d27c48484d1cf70bbf68e5288dcd5e1626",
    ),
    (
        "scripts/codespell_fixed_source_capsule_review.json",
        "2c04fba9cfa5c6926d5ac87c1815751a5a9c6829788ab507b8772cac17cbfe02",
    ),
    (
        "scripts/codespell_rust_consolidation_review.json",
        "0e7a970ab3eb544764d0207a229ec8150e07e388c7680cfcb0cdd161dda7ebd3",
    ),
    (
        "scripts/codespell_research_continuation_review.json",
        "96ffa01c7e406229a52039b8cc30728cf0fd07f8adbd3fa5b09df0a4dcf92f2f",
    ),
    (
        "scripts/codespell_main_transport_review.json",
        "b416fa3dfdc0acfa1f124227735df4d0e9bcd93129c8364306607277b3b936e4",
    ),
    (
        "scripts/codespell_main_research_scan_review.json",
        "8f3f966831e072f7610189a4aeabe733ad4503535cff0a43af884dca8284b78e",
    ),
    (
        "scripts/codespell_main_research_followup_review.json",
        "c685de26bbb3df2f9995b446594560e754493bde8e94c5a9d736fedaa7cf026f",
    ),
    (
        "scripts/codespell_ndu_evolution_review.json",
        "72731ec51e6c3e07398117f706174fa58ba0527402cb6c64f8254ca476a3a41a",
    ),
    (
        "scripts/codespell_historical_source_evolution.json",
        "d7c2692e4df955a3bfdfa8f11800da9e16575d882cdca6ed95b2dcf305c6958a",
    ),
    (
        "scripts/codespell_frozen_evidence_addendum.json",
        "eeeb7de9859265c46cc81bf08104d49da22f90ab6cd0d801ab43f8f63009d183",
    ),
    (
        "scripts/codespell_evidence_ledger.json",
        "b155945f95e214b14c8ce4852e8cc8c1c71e2d3562b43447bd9b78647d4c6e59",
    ),
)
CURRENT_MAIN_CUSTODY_EVIDENCE = {
    "binary_carrier_findings": 212,
    "binary_whole_bytes": 10159569,
    "binary_whole_sha256": "ce662ae15b7c949381bbb657d31186ccb088ce91dc7f5b861f32930d083c33d2",
    "classification_sha256": "774d66d7f4eaa714d7b43a949835eb1aa03243f473eb3b7ed8f78a4e2d8b24aa",
    "encoded_field_attribution_sha256": "7f2b012e65ec7040e1781dbf60951d6d24badb7bc371264d3e00546dabe8adbd",
    "encoded_payload_findings": 57,
    "formula_and_url_findings": 3,
    "independent_lexical_review_sha256": "47294f349f186c725b015bcd0791fab40a176d70901cd73b963a7688882f04b7",
    "original_scan_result_sha256": "2a1150e05a9357f34ebdda682e25ae663929ed77316687156774435274e8cd09",
    "original_scan_stderr_sha256": "8d788cbe7f1a51e1a6acfca76bf0dc56fbf5a8052f60dd686cbd994b94bd16b4",
    "original_scan_stdout_sha256": "a9e6ba3e45014edfd61fdf7bc713617c79549c57f0285f87ccbee4a0cf5a1e95",
    "qualification_executed": False,
    "scientific_claims_evaluated": False,
    "untracked_tool_environment_findings_excluded": 3,
}


def load_main_research_followup_review(data, expected_digest):
    """Bind the later three files without changing any earlier reviewed scope."""
    if hashlib.sha256(data).hexdigest() != expected_digest:
        raise ValueError("main research followup review changed")
    review = json.loads(data)
    prior = {
        CURRENT_REVIEW_PATH: CURRENT_REVIEW_DIGEST,
        CURRENT_SUPPLEMENT_PATH: CURRENT_SUPPLEMENT_DIGEST,
        CURRENT_INTEGRATION_PATH: CURRENT_INTEGRATION_DIGEST,
        CURRENT_MAIN_SYNC_PATH: CURRENT_MAIN_SYNC_DIGEST,
        CURRENT_MAIN_CONTINUATION_PATH: CURRENT_MAIN_CONTINUATION_DIGEST,
        CURRENT_SOURCE_CAPSULE_PATH: CURRENT_SOURCE_CAPSULE_DIGEST,
        CURRENT_MAIN_RESEARCH_PATH: CURRENT_MAIN_RESEARCH_DIGEST,
    }
    if (
        review.get("source_commit") != CURRENT_MAIN_RESEARCH_FOLLOWUP_COMMIT
        or review.get("prior_review_sha256") != prior
        or any(
            not isinstance(entry.get("review_note"), str)
            or not entry["review_note"].strip()
            for entry in review["entries"]
        )
    ):
        raise ValueError("main research followup source or prior review changed")
    return _load_current_scan_review(
        data,
        expected_digest,
        "task-authorized-main-research-followup-review",
        (3, 29, 0),
        {"encoded source payload", "program identifier"},
    )


def load_historical_source_evolution(data, expected_digest):
    """Keep a later source insertion separate from the sealed historical ledger."""
    if hashlib.sha256(data).hexdigest() != expected_digest:
        raise ValueError("historical source evolution review changed")
    review = json.loads(data)
    if (
        review.get("schema") != 1
        or review.get("review_state")
        != "task-authorized-historical-source-evolution-review"
        or review.get("scanner_version") != SCANNER_VERSION
        or review.get("source_commit") != HISTORICAL_EVOLUTION_COMMIT
        or review.get("ledger_sha256") != LEDGER_DIGEST
        or not isinstance(review.get("review_note"), str)
        or not review["review_note"].strip()
    ):
        raise ValueError("unreviewed historical source evolution")
    entry = review.get("entry")
    fields = {
        "path",
        "reviewed_blob",
        "current_blob",
        "retained_path",
        "reviewed_bytes",
        "reviewed_sha256",
        "current_bytes",
        "current_sha256",
        "insert_after_line",
        "inserted_lines",
        "inserted_bytes",
        "inserted_sha256",
    }
    if not isinstance(entry, dict) or set(entry) != fields:
        raise ValueError("invalid historical source evolution fields")
    path = canonical_path(entry["path"])
    sealed = REVIEWED_CURRENT_HISTORICAL_SOURCES.get(path)
    if (
        sealed is None
        or sealed["ledger_digest"] != LEDGER_DIGEST
        or entry["reviewed_blob"] != sealed["current_blob"]
        or not isinstance(entry["current_blob"], str)
        or not HEX40.fullmatch(entry["current_blob"])
        or entry["current_blob"] in {entry["reviewed_blob"], sealed["prior_blob"]}
        or canonical_path(entry["retained_path"])
        != f"{HISTORICAL_REPLAY_PREFIX}/{entry['reviewed_blob']}/{PurePosixPath(path).name}.bin"
    ):
        raise ValueError("historical source evolution lacks its exact sealed source")
    for name in ("reviewed_bytes", "current_bytes", "inserted_bytes"):
        if type(entry[name]) is not int or entry[name] <= 0:
            raise ValueError("invalid historical source evolution size")
    for name in ("reviewed_sha256", "current_sha256", "inserted_sha256"):
        if not isinstance(entry[name], str) or not HEX64.fullmatch(entry[name]):
            raise ValueError("invalid historical source evolution digest")
    if (
        type(entry["insert_after_line"]) is not int
        or entry["insert_after_line"] != 1
        or type(entry["inserted_lines"]) is not int
        or entry["inserted_lines"] != 4
        or entry["current_bytes"] != entry["reviewed_bytes"] + entry["inserted_bytes"]
    ):
        raise ValueError("historical source evolution must preserve every old byte")
    return entry


def apply_historical_source_evolution(files, sources, bindings, entry):
    """Replay the sealed generation while requiring exactly one later live source."""
    path = entry["path"]
    retained = entry["retained_path"]
    sealed = REVIEWED_CURRENT_HISTORICAL_SOURCES[path]
    original = HISTORICAL_REPLAY[path]["source"]
    if (
        files.get(path) != entry["reviewed_blob"]
        or sources.get(path) != path
        or bindings.get(path) != entry["reviewed_blob"]
        or bindings.get(original) != sealed["prior_blob"]
        or retained in files
        or retained in bindings
        or retained in sources.values()
    ):
        raise ValueError("historical source evolution is outside its sealed replay")
    evolved_sources = dict(sources)
    evolved_bindings = dict(bindings)
    evolved_sources[path] = retained
    evolved_bindings[path] = entry["current_blob"]
    evolved_bindings[retained] = entry["reviewed_blob"]
    return evolved_sources, evolved_bindings


def verify_historical_source_evolution(root, entry):
    """Require the complete old document plus the one reviewed insertion."""
    verify_files(
        root,
        {
            entry["path"]: entry["current_blob"],
            entry["retained_path"]: entry["reviewed_blob"],
        },
    )
    old = (root / entry["retained_path"]).read_bytes()
    current = (root / entry["path"]).read_bytes()
    lines = current.splitlines(keepends=True)
    start = entry["insert_after_line"]
    stop = start + entry["inserted_lines"]
    insertion = b"".join(lines[start:stop])
    if (
        len(old) != entry["reviewed_bytes"]
        or hashlib.sha256(old).hexdigest() != entry["reviewed_sha256"]
        or len(current) != entry["current_bytes"]
        or hashlib.sha256(current).hexdigest() != entry["current_sha256"]
        or len(insertion) != entry["inserted_bytes"]
        or hashlib.sha256(insertion).hexdigest() != entry["inserted_sha256"]
        or b"".join(lines[:start] + lines[stop:]) != old
    ):
        raise ValueError("historical source evolution changes the reviewed document")


def load_main_custody_review(data, expected_digest):
    """Bind the nine reviewed sources without changing earlier scan partitions."""
    if hashlib.sha256(data).hexdigest() != expected_digest:
        raise ValueError("main source custody review changed")
    review = json.loads(data)
    fields = {
        "schema",
        "review_state",
        "scanner_version",
        "source_commit",
        "source_tree",
        "prior_review_sha256",
        "configuration",
        "entries",
        "existing_encoding_warnings",
        "source_bindings",
        "review_evidence",
    }
    prior = dict(CURRENT_MAIN_CUSTODY_PRIOR_REVIEWS)
    if (
        not isinstance(review, dict)
        or set(review) != fields
        or review.get("source_commit") != CURRENT_MAIN_CUSTODY_COMMIT
        or review.get("source_tree") != CURRENT_MAIN_CUSTODY_TREE
        or review.get("prior_review_sha256") != prior
        or review.get("source_bindings") != CURRENT_MAIN_CUSTODY_BINDINGS
        or review.get("review_evidence") != CURRENT_MAIN_CUSTODY_EVIDENCE
        or not isinstance(review.get("entries"), list)
        or len(review["entries"]) != len(CURRENT_MAIN_CUSTODY_SOURCES)
    ):
        raise ValueError("main source custody source or review basis changed")
    seen = set()
    for entry in review["entries"]:
        if (
            not isinstance(entry, dict)
            or set(entry)
            != {"path", "blob", "review_basis", "review_note", "diagnostics"}
            or not isinstance(entry.get("path"), str)
            or entry.get("path") in seen
            or entry.get("path") not in CURRENT_MAIN_CUSTODY_SOURCES
            or entry.get("blob") != CURRENT_MAIN_CUSTODY_SOURCES.get(entry.get("path"))
            or not isinstance(entry.get("diagnostics"), list)
            or not isinstance(entry.get("review_note"), str)
            or not entry["review_note"].strip()
        ):
            raise ValueError("main source custody entry changed")
        for finding in entry["diagnostics"]:
            if not isinstance(finding, dict) or set(finding) != {
                "line",
                "diagnostic_sha256",
                "count",
            }:
                raise ValueError("main source custody diagnostic shape changed")
        seen.add(entry["path"])
    if seen != set(CURRENT_MAIN_CUSTODY_SOURCES):
        raise ValueError("main source custody source scope changed")
    expected_warning = {
        "path": CURRENT_MAIN_CUSTODY_BINARY_PATH,
        "blob": CURRENT_MAIN_CUSTODY_SOURCES[CURRENT_MAIN_CUSTODY_BINARY_PATH],
        "from_encoding": "utf-8",
        "to_encoding": "iso-8859-1",
        "count": 1,
    }
    if review["existing_encoding_warnings"] != [expected_warning]:
        raise ValueError("main source custody encoding scope changed")
    return _load_current_scan_review(
        data,
        expected_digest,
        "task-authorized-main-source-custody-review",
        (9, 272, 1),
        {
            "encoded source payload",
            "frozen binary carrier",
            "mathematical identifier",
            "citation URL hostname",
        },
    )


MAIN_FIXTURE_COPY_REVIEW_PATH = "scripts/codespell_main_fixture_copy_review.json"
MAIN_FIXTURE_COPY_REVIEW_DIGEST = (
    "a5d4ca59a8815c24dda1c82360197a87a4cb65c487d82b36d409a19dc56065a7"
)
MAIN_FIXTURE_COPY_BASE = "3f5d53f69a584709cfc268a554e249d1ee4c7c1c"
MAIN_FIXTURE_COPY_COMMIT = "0294711298298ee0b8916fffa9efc39633e600d2"
MAIN_FIXTURE_COPY_ORIGINAL_PATH = "research/cell_system_review_20261231/gaussian_prior_native_qualification_r1/prototype/FIXTURE_SOURCE_R0.json"
MAIN_FIXTURE_COPY_SOURCE_PATH = "research/cell_system_review_20261231/gaussian_prior_native_qualification_r2/prototype/FIXTURE_SOURCE_R0.json"
MAIN_FIXTURE_COPY_BLOB = "33d17feadcbfdf93a11709294c05bc6ae0fa18c4"
MAIN_FIXTURE_COPY_DIAGNOSTICS = [
    {
        "count": 1,
        "diagnostic_sha256": "ee1f403f42bd7d06b19891225f2721733b8fd687256648480760a7c2d99f1f9a",
        "line": 25,
    }
]
MAIN_FIXTURE_COPY_BINDINGS = {
    "research/cell_system_review_20261231/gaussian_prior_native_qualification_r1/prototype/FIXTURE_SOURCE_R0.json": "33d17feadcbfdf93a11709294c05bc6ae0fa18c4",
    "research/cell_system_review_20261231/gaussian_prior_native_qualification_r2/prototype/FIXTURE_SOURCE_R0.json": "33d17feadcbfdf93a11709294c05bc6ae0fa18c4",
}
MAIN_FIXTURE_COPY_EVIDENCE = {
    "decoded_field_identity": {
        "bytes": 17584,
        "git_blob": "97fbb6d518d28109aed5458f4aecc06fbaf3efef",
        "sha256": "dbf6c2beb9416588cb523520899bdf4b83472e71dc224ac6219a28f5d1fd03ea",
    },
    "encoded_field_path": ["files", 2, "content"],
    "encoded_field_sha256": "702be6b72c4f567e78be67f00be2e8c095255189f8bde927213238d32a65ae3f",
    "exact_source_bytes": 76227,
    "exact_source_sha256": "11d2e015ef222b41b70891d51de6937f37fcf50c7104010fec83d7feed9947a8",
    "native_qualification_executed": False,
    "new_diagnostics": 1,
    "new_encoding_warnings": 0,
    "original_120_path_scan_receipt_sha256": "41dd2eff2a4a3eac3577af21f0744451f0c3d0f853367726f0379251efb22328",
    "path_receipt_sha256": "002a90aac7020712db367eb1b2f7237f565344922d866b371a3b5f0040f842f0",
    "prior_encoded_field_attribution_sha256": "7f2b012e65ec7040e1781dbf60951d6d24badb7bc371264d3e00546dabe8adbd",
    "source_input_receipt_sha256": "b166c03ecaa85f27d088e2148a7596d688fd7e04d3bb88449a01b34886554bce",
    "source_paths_scanned": 120,
}


def load_main_fixture_copy_review(data, expected_digest):
    """Bind the additional fixture path to the already reviewed exact bytes."""
    if hashlib.sha256(data).hexdigest() != expected_digest:
        raise ValueError("main fixture copy review changed")
    review = json.loads(data)
    fields = {
        "schema",
        "review_state",
        "scanner_version",
        "base_commit",
        "source_commit",
        "prior_review_sha256",
        "configuration",
        "entries",
        "existing_encoding_warnings",
        "source_bindings",
        "review_evidence",
    }
    if (
        not isinstance(review, dict)
        or set(review) != fields
        or review.get("base_commit") != MAIN_FIXTURE_COPY_BASE
        or review.get("source_commit") != MAIN_FIXTURE_COPY_COMMIT
        or review.get("prior_review_sha256")
        != {CURRENT_MAIN_CUSTODY_PATH: CURRENT_MAIN_CUSTODY_DIGEST}
        or review.get("source_bindings") != MAIN_FIXTURE_COPY_BINDINGS
        or review.get("review_evidence") != MAIN_FIXTURE_COPY_EVIDENCE
        or review.get("existing_encoding_warnings") != []
        or not isinstance(review.get("entries"), list)
        or len(review["entries"]) != 1
    ):
        raise ValueError("main fixture copy source or review basis changed")
    entry = review["entries"][0]
    if (
        not isinstance(entry, dict)
        or set(entry) != {"path", "blob", "review_basis", "review_note", "diagnostics"}
        or entry.get("path") != MAIN_FIXTURE_COPY_SOURCE_PATH
        or entry.get("blob") != MAIN_FIXTURE_COPY_BLOB
        or entry.get("review_basis") != "encoded source payload"
        or not isinstance(entry.get("review_note"), str)
        or not entry["review_note"].strip()
        or entry.get("diagnostics") != MAIN_FIXTURE_COPY_DIAGNOSTICS
    ):
        raise ValueError("main fixture copy entry changed")
    return _load_current_scan_review(
        data,
        expected_digest,
        "task-authorized-main-fixture-copy-review",
        (1, 1, 0),
        {"encoded source payload"},
    )


COUNT_POSTERIOR_CAPSULE_REVIEW_PATH = (
    "scripts/codespell_count_posterior_capsule_review.json"
)
COUNT_POSTERIOR_CAPSULE_REVIEW_DIGEST = (
    "f9489d54c15bbee402da3b8af3f80f9bbee4bc4bc1dd640ab30efa47794c6f8c"
)
COUNT_POSTERIOR_CAPSULE_COMMIT = "aaa132218e006844ec9c3ec8547ba51f0e7e2bf1"
COUNT_POSTERIOR_CAPSULE_TREE = "fa46ab7cd706a60030c2817589d3ace5200fcf9f"
COUNT_POSTERIOR_CAPSULE_SOURCE_PATH = (
    "tools/hcsn/count_posterior_consumer_20270102/count_posterior_colab_v2.py"
)
COUNT_POSTERIOR_CAPSULE_BLOB = "75f64a8d5583135a0b34d2dfe00c77c1be02e8b8"
COUNT_POSTERIOR_CAPSULE_DIAGNOSTICS_SHA256 = (
    "62e7d3bb22a520b97d03a8114b7a21df46cbdd8424d281931e2d21d45a88f643"
)
COUNT_POSTERIOR_CAPSULE_EVIDENCE_SHA256 = (
    "3eb1146f96f90240a6413cf853f20411fffcbdec07764ec7fe1733e717cca321"
)
COUNT_POSTERIOR_CAPSULE_BINDINGS = {
    "tools/hcsn/count_posterior_consumer_20270102/count_posterior_colab_v2.py": "75f64a8d5583135a0b34d2dfe00c77c1be02e8b8",
    "tools/hcsn/count_posterior_consumer_20270102/readout.py": "2dc1be7e190b1f4e09967e57d315e87c3f43a7f4",
    "tools/hcsn/count_posterior_consumer_20270102/qualify.py": "c35f7a1b311209283a7de689c6415c7dec9a7a70",
    "tools/hcsn/continuous_prior_reference_20261231/continuous_count.py": "f4500922c702a2963f15eef7a5fe35f4531f508b",
    "tools/hcsn/continuous_prior_reference_20261231/path_oracle.py": "b0467cf8f3fe3fec81d66ab5b84384fda98e8367",
    "tools/hcsn/continuous_prior_reference_20261231/long_pattern_oracle.py": "18c91e85803c3255d0575262990d7153e7a12602",
    "research/cell_system_review_20261231/pred_count_kernel/REFERENCE_FIXTURES_R0.json": "d972c188c74cc288bfe1d770a0b722b567918fcd",
}


def load_count_posterior_capsule_review(data, expected_digest):
    """Bind the single encoded capsule while retaining every prior review."""
    if hashlib.sha256(data).hexdigest() != expected_digest:
        raise ValueError("count posterior capsule review changed")
    review = json.loads(data)
    fields = {
        "schema",
        "review_state",
        "scanner_version",
        "source_commit",
        "source_tree",
        "prior_review_sha256",
        "configuration",
        "entries",
        "existing_encoding_warnings",
        "source_bindings",
        "review_evidence",
    }
    if (
        not isinstance(review, dict)
        or set(review) != fields
        or review.get("source_commit") != COUNT_POSTERIOR_CAPSULE_COMMIT
        or review.get("source_tree") != COUNT_POSTERIOR_CAPSULE_TREE
        or review.get("prior_review_sha256")
        != {MAIN_FIXTURE_COPY_REVIEW_PATH: MAIN_FIXTURE_COPY_REVIEW_DIGEST}
        or review.get("source_bindings") != COUNT_POSTERIOR_CAPSULE_BINDINGS
        or hashlib.sha256(
            json.dumps(
                review.get("review_evidence"),
                ensure_ascii=True,
                sort_keys=True,
                separators=(",", ":"),
            ).encode()
        ).hexdigest()
        != COUNT_POSTERIOR_CAPSULE_EVIDENCE_SHA256
        or review.get("existing_encoding_warnings") != []
        or not isinstance(review.get("entries"), list)
        or len(review["entries"]) != 1
    ):
        raise ValueError("count posterior capsule source or review basis changed")
    entry = review["entries"][0]
    if (
        not isinstance(entry, dict)
        or set(entry) != {"path", "blob", "review_basis", "review_note", "diagnostics"}
        or entry.get("path") != COUNT_POSTERIOR_CAPSULE_SOURCE_PATH
        or entry.get("blob") != COUNT_POSTERIOR_CAPSULE_BLOB
        or entry.get("review_basis") != "encoded source payload"
        or not isinstance(entry.get("review_note"), str)
        or not entry["review_note"].strip()
        or hashlib.sha256(
            json.dumps(
                entry.get("diagnostics"),
                ensure_ascii=True,
                sort_keys=True,
                separators=(",", ":"),
            ).encode()
        ).hexdigest()
        != COUNT_POSTERIOR_CAPSULE_DIAGNOSTICS_SHA256
    ):
        raise ValueError("count posterior capsule entry changed")
    return _load_current_scan_review(
        data,
        expected_digest,
        "task-authorized-count-posterior-capsule-review",
        (1, 63, 0),
        {"encoded source payload"},
    )


FROZEN_JANUARY_CAPSULE_REVIEW_PATH = (
    "scripts/codespell_frozen_january_capsule_review.json"
)
FROZEN_JANUARY_CAPSULE_REVIEW_DIGEST = (
    "ad691c609605f55caef40189d85bf0dc446ce075bee8b6ac2def9d5e737bae3e"
)
FROZEN_JANUARY_CAPSULE_COMMIT = "c5ea6bb869e09dcfd936946ecccd9ced6b5cfd71"
FROZEN_JANUARY_CAPSULE_TREE = "a67cb22162739e0d00e5468bada872eeaee9f9b5"
FROZEN_JANUARY_CAPSULE_BINDINGS = {
    "tools/hcsn/stateful_linear_operator_20261231_r19/bounded_risk_admission_20270102/runs/optimizer_pocket4_v1/RUN_FROZEN_V1.py": "b0952d62d27b5e60ac338d5381444363560b90fd",
    "research/cell_system_review_20261231/gaussian_prior_native78_github_r0_review/PUBLIC_FULL_SOURCE_R3.json": "2b1cc30b0debb3a0104a590e91e6470ccce0b6f6",
    "research/cell_system_review_20261231/gaussian_prior_native78_github_r0/prototype/FIXTURE_SOURCE_R0.json": "33d17feadcbfdf93a11709294c05bc6ae0fa18c4",
    "codex-rs/hepta-neuron/fixtures/gaussian_pairwise_v1/model.bin": "ee654f4d0ab071fda1925f762a987d242ba570b2",
    "codex-rs/hepta-neuron/fixtures/gaussian_pairwise_v1/native_seed.bin": "b29028ab0e0ec6fb7565cc638a3aa3ed2b0e2366",
    "codex-rs/hepta-neuron/fixtures/gaussian_pairwise_v1/native_t1.bin": "97fbb6d518d28109aed5458f4aecc06fbaf3efef",
    "codex-rs/hepta-neuron/fixtures/gaussian_pairwise_v1/native_t64.bin": "c98ae56b2c228a73589a67bbcb4fc4b5a5086a57",
}
FROZEN_JANUARY_CAPSULE_CONFIGURATION = {
    ".codespellrc": "93e11ad4de5e6101c298abea6cb424a162414eac",
    ".codespellignore": "f9df6d14f1031619e19ed04b4418236e5769a64f",
    ".codespell-exclude-lines": "d9601b19f4cf19fbe1990f71727eb4e68948e6ff",
}
FROZEN_JANUARY_CAPSULE_ENTRIES_SHA256 = (
    "afe4458fb02246290fec6919a3eac6798f98336ea3ea83fcbd45178a9522d8d3"
)
FROZEN_JANUARY_CAPSULE_EVIDENCE_SHA256 = (
    "84a24eaae20ab7ccaaefa9d7dbabb087200b376b1a396e72dc2df3165fb2afa1"
)


def load_frozen_january_capsule_review(data, expected_digest):
    """Bind three reports to the preserved source capsules and decoded inputs."""
    if hashlib.sha256(data).hexdigest() != expected_digest:
        raise ValueError("frozen January capsule review changed")
    review = json.loads(data)
    if (
        not isinstance(review, dict)
        or set(review)
        != {
            "schema",
            "review_state",
            "scanner_version",
            "source_commit",
            "source_tree",
            "prior_review_sha256",
            "configuration",
            "entries",
            "existing_encoding_warnings",
            "source_bindings",
            "review_evidence",
        }
        or review.get("source_commit") != FROZEN_JANUARY_CAPSULE_COMMIT
        or review.get("source_tree") != FROZEN_JANUARY_CAPSULE_TREE
        or review.get("prior_review_sha256")
        != {COUNT_POSTERIOR_CAPSULE_REVIEW_PATH: COUNT_POSTERIOR_CAPSULE_REVIEW_DIGEST}
        or review.get("source_bindings") != FROZEN_JANUARY_CAPSULE_BINDINGS
        or review.get("configuration") != FROZEN_JANUARY_CAPSULE_CONFIGURATION
        or review.get("existing_encoding_warnings") != []
        or hashlib.sha256(
            json.dumps(
                review.get("entries"),
                ensure_ascii=True,
                sort_keys=True,
                separators=(",", ":"),
            ).encode()
        ).hexdigest()
        != FROZEN_JANUARY_CAPSULE_ENTRIES_SHA256
        or hashlib.sha256(
            json.dumps(
                review.get("review_evidence"),
                ensure_ascii=True,
                sort_keys=True,
                separators=(",", ":"),
            ).encode()
        ).hexdigest()
        != FROZEN_JANUARY_CAPSULE_EVIDENCE_SHA256
    ):
        raise ValueError("frozen January capsule proof or source changed")
    return _load_current_scan_review(
        data,
        expected_digest,
        "task-authorized-frozen-january-capsule-review",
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
        ndu_evolution_path = root / CURRENT_NDU_EVOLUTION_PATH
        ndu_evolution = load_ndu_evolution(
            ndu_evolution_path.read_bytes(), CURRENT_NDU_EVOLUTION_DIGEST
        )
        ndu_evolution_blob = actual_blob(root, CURRENT_NDU_EVOLUTION_PATH)
        ndu_sources, ndu_bindings = apply_ndu_source_evolution(
            historical_files, historical_sources, files, ndu_evolution
        )
        evolution_path = root / HISTORICAL_EVOLUTION_PATH
        evolution = load_historical_source_evolution(
            evolution_path.read_bytes(), HISTORICAL_EVOLUTION_DIGEST
        )
        evolution_blob = actual_blob(root, HISTORICAL_EVOLUTION_PATH)
        historical_sources, files = apply_historical_source_evolution(
            historical_files, historical_sources, files, evolution
        )
        if historical_sources != ndu_sources or files != ndu_bindings:
            raise ValueError("historical source evolution proofs disagree")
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
        consolidation_path = root / CURRENT_CONSOLIDATION_PATH
        consolidation = load_consolidation_review(
            consolidation_path.read_bytes(), CURRENT_CONSOLIDATION_DIGEST
        )
        consolidation_blob = actual_blob(root, CURRENT_CONSOLIDATION_PATH)
        current_files, current_expected, current_warnings = combine_current_reviews(
            (current_files, current_expected, current_warnings), consolidation
        )
        research_continuation_path = root / CURRENT_RESEARCH_CONTINUATION_PATH
        research_continuation = load_research_continuation_review(
            research_continuation_path.read_bytes(),
            CURRENT_RESEARCH_CONTINUATION_DIGEST,
        )
        research_continuation_blob = actual_blob(
            root, CURRENT_RESEARCH_CONTINUATION_PATH
        )
        current_files, current_expected, current_warnings = combine_current_reviews(
            (current_files, current_expected, current_warnings), research_continuation
        )
        main_transport_path = root / CURRENT_MAIN_TRANSPORT_PATH
        main_transport = load_main_transport_review(
            main_transport_path.read_bytes(), CURRENT_MAIN_TRANSPORT_DIGEST
        )
        main_transport_blob = actual_blob(root, CURRENT_MAIN_TRANSPORT_PATH)
        current_files, current_expected, current_warnings = combine_current_reviews(
            (current_files, current_expected, current_warnings), main_transport
        )
        research_path = root / CURRENT_MAIN_RESEARCH_PATH
        research = load_main_research_review(
            research_path.read_bytes(), CURRENT_MAIN_RESEARCH_DIGEST
        )
        research_blob = actual_blob(root, CURRENT_MAIN_RESEARCH_PATH)
        current_files, current_expected, current_warnings = (
            combine_main_research_review(
                (current_files, current_expected, current_warnings), research
            )
        )
        followup_path = root / CURRENT_MAIN_RESEARCH_FOLLOWUP_PATH
        followup = load_main_research_followup_review(
            followup_path.read_bytes(), CURRENT_MAIN_RESEARCH_FOLLOWUP_DIGEST
        )
        followup_blob = actual_blob(root, CURRENT_MAIN_RESEARCH_FOLLOWUP_PATH)
        current_files, current_expected, current_warnings = combine_current_reviews(
            (current_files, current_expected, current_warnings), followup
        )
        custody_path = root / CURRENT_MAIN_CUSTODY_PATH
        custody = load_main_custody_review(
            custody_path.read_bytes(), CURRENT_MAIN_CUSTODY_DIGEST
        )
        custody_blob = actual_blob(root, CURRENT_MAIN_CUSTODY_PATH)
        current_files, current_expected, current_warnings = combine_current_reviews(
            (current_files, current_expected, current_warnings), custody
        )
        fixture_copy_path = root / MAIN_FIXTURE_COPY_REVIEW_PATH
        fixture_copy = load_main_fixture_copy_review(
            fixture_copy_path.read_bytes(), MAIN_FIXTURE_COPY_REVIEW_DIGEST
        )
        fixture_copy_blob = actual_blob(root, MAIN_FIXTURE_COPY_REVIEW_PATH)
        current_files, current_expected, current_warnings = combine_current_reviews(
            (current_files, current_expected, current_warnings), fixture_copy
        )
        count_capsule_path = root / COUNT_POSTERIOR_CAPSULE_REVIEW_PATH
        count_capsule = load_count_posterior_capsule_review(
            count_capsule_path.read_bytes(), COUNT_POSTERIOR_CAPSULE_REVIEW_DIGEST
        )
        count_capsule_blob = actual_blob(root, COUNT_POSTERIOR_CAPSULE_REVIEW_PATH)
        current_files, current_expected, current_warnings = combine_current_reviews(
            (current_files, current_expected, current_warnings), count_capsule
        )
        january_path = root / FROZEN_JANUARY_CAPSULE_REVIEW_PATH
        january_review = load_frozen_january_capsule_review(
            january_path.read_bytes(), FROZEN_JANUARY_CAPSULE_REVIEW_DIGEST
        )
        january_blob = actual_blob(root, FROZEN_JANUARY_CAPSULE_REVIEW_PATH)
        current_files, current_expected, current_warnings = combine_current_reviews(
            (current_files, current_expected, current_warnings), january_review
        )
        if sys.version_info < (3, 11):
            raise ValueError("the scanner requires Python with built-in TOML support")
        scanner = [sys.executable, "-I", "-B", "-m", "codespell_lib"]
        verify_files(root, files)
        verify_historical_source_evolution(root, evolution)
        verify_files(root, current_files)
        verify_files(root, CURRENT_MAIN_CUSTODY_BINDINGS)
        verify_files(root, MAIN_FIXTURE_COPY_BINDINGS)
        verify_files(root, COUNT_POSTERIOR_CAPSULE_BINDINGS)
        verify_files(root, FROZEN_JANUARY_CAPSULE_BINDINGS)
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
        if actual_blob(root, CURRENT_MAIN_TRANSPORT_PATH) != main_transport_blob:
            raise ValueError("main transport review changed during scan")
        if actual_blob(root, CURRENT_NDU_EVOLUTION_PATH) != ndu_evolution_blob:
            raise ValueError("NDU source continuation review changed during scan")
        if (
            actual_blob(root, CURRENT_RESEARCH_CONTINUATION_PATH)
            != research_continuation_blob
        ):
            raise ValueError("research continuation review changed during scan")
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
        if actual_blob(root, CURRENT_CONSOLIDATION_PATH) != consolidation_blob:
            raise ValueError("Rust consolidation review changed during scan")
        if actual_blob(root, CURRENT_MAIN_RESEARCH_PATH) != research_blob:
            raise ValueError("main research scan review changed during scan")
        if actual_blob(root, MAIN_FIXTURE_COPY_REVIEW_PATH) != fixture_copy_blob:
            raise ValueError("main fixture copy review changed during scan")
        if actual_blob(root, CURRENT_MAIN_CUSTODY_PATH) != custody_blob:
            raise ValueError("main source custody review changed during scan")
        if actual_blob(root, CURRENT_MAIN_RESEARCH_FOLLOWUP_PATH) != followup_blob:
            raise ValueError("main research followup review changed during scan")
        if actual_blob(root, COUNT_POSTERIOR_CAPSULE_REVIEW_PATH) != count_capsule_blob:
            raise ValueError("count posterior capsule review changed during scan")
        if actual_blob(root, FROZEN_JANUARY_CAPSULE_REVIEW_PATH) != january_blob:
            raise ValueError("frozen January capsule review changed during scan")
        if actual_blob(root, HISTORICAL_EVOLUTION_PATH) != evolution_blob:
            raise ValueError("historical source evolution review changed during scan")
        load_historical_source_evolution(
            evolution_path.read_bytes(), HISTORICAL_EVOLUTION_DIGEST
        )
        verify_files(root, files)
        verify_historical_source_evolution(root, evolution)
        verify_files(root, current_files)
        verify_files(root, CURRENT_MAIN_CUSTODY_BINDINGS)
        verify_files(root, MAIN_FIXTURE_COPY_BINDINGS)
        verify_files(root, COUNT_POSTERIOR_CAPSULE_BINDINGS)
        verify_files(root, FROZEN_JANUARY_CAPSULE_BINDINGS)
        load_main_transport_review(
            main_transport_path.read_bytes(), CURRENT_MAIN_TRANSPORT_DIGEST
        )
        load_ledger(ledger_path.read_bytes(), LEDGER_DIGEST)
        load_research_continuation_review(
            research_continuation_path.read_bytes(),
            CURRENT_RESEARCH_CONTINUATION_DIGEST,
        )
        load_ndu_evolution(
            ndu_evolution_path.read_bytes(), CURRENT_NDU_EVOLUTION_DIGEST
        )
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
        load_consolidation_review(
            consolidation_path.read_bytes(), CURRENT_CONSOLIDATION_DIGEST
        )
        load_main_research_review(
            research_path.read_bytes(), CURRENT_MAIN_RESEARCH_DIGEST
        )
        load_main_research_followup_review(
            followup_path.read_bytes(), CURRENT_MAIN_RESEARCH_FOLLOWUP_DIGEST
        )
        load_main_custody_review(custody_path.read_bytes(), CURRENT_MAIN_CUSTODY_DIGEST)
        load_main_fixture_copy_review(
            fixture_copy_path.read_bytes(), MAIN_FIXTURE_COPY_REVIEW_DIGEST
        )
        load_count_posterior_capsule_review(
            count_capsule_path.read_bytes(), COUNT_POSTERIOR_CAPSULE_REVIEW_DIGEST
        )
        verify_frozen_bindings(root, addendum)
        load_frozen_january_capsule_review(
            january_path.read_bytes(), FROZEN_JANUARY_CAPSULE_REVIEW_DIGEST
        )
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
            "The separate Rust consolidation review adds exactly 76 diagnostics "
            "in 23 preserved source files and no encoding warnings. "
            "All configuration, exact-line "
            "exclusions and evidence remain bound to their reviewed bytes. "
            "No additional spelling diagnostic was accepted."
        )
        print(
            "The separate research continuation review matches exactly 6 findings "
            "in 3 current source files, with both original source proofs bound. "
            "All earlier scan partitions and encoding-warning counts remain unchanged."
        )
        print(
            "The separate main transport review matches exactly 26 findings in "
            "4 preserved sources and no encoding warnings. All earlier source, "
            "configuration, diagnostic and warning bindings remain unchanged."
        )
        print(
            "The separate main research review verifies exactly 108 diagnostics. "
            "Its 75 identical diagnostics in the nine explicitly bound shared "
            "sources are counted once, adding 33 diagnostics. Its followup adds "
            "exactly 29 diagnostics in 3 files. The combined current review "
            "contains 1045 diagnostics and 16 encoding warnings, without changing "
            "earlier source or warning partitions."
        )
        print(
            "The separate main source custody review matches exactly 272 findings "
            "in 9 preserved files and 1 binary encoding warning. The prior "
            "1045 findings and 16 warnings remain unchanged; their reviewed union "
            "is exactly 1317 findings and 17 warnings. Untracked tool "
            "environment files are not reviewed evidence."
        )
        print(
            "The separate main fixture copy review adds exactly 1 finding in "
            "1 byte-identical source path and no encoding warnings. All earlier "
            "partitions remain unchanged; their prior reviewed union contains exactly "
            "1318 findings and 17 warnings."
        )
        print(
            "The separate count posterior capsule review adds exactly 63 findings "
            "in 1 unchanged encoded source file and no encoding warnings. Its six "
            "decoded source inputs remain byte-bound. The preceding reviewed union "
            "contains exactly 1381 findings and 17 warnings, with every earlier "
            "partition and all configuration unchanged."
        )
        print(
            "The frozen January capsule review adds exactly 3 reports in "
            "3 unchanged source carriers. The full current scan matches "
            "1384 findings and 17 warnings; all prior partitions are retained."
        )
        return 0
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        print(f"Codespell evidence check failed: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
