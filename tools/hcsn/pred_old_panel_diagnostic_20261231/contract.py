"""Frozen inputs and bounded records for an old-sample PRED diagnostic."""
import gzip
import hashlib
import io
import json
import math
from pathlib import Path
import zipfile

ARCHIVE_SHA = "d3fae97045993bf4b274ae2d5de81f954fd51cc78360ac10668b1f41d8c340c2"
PROTOCOL_SHA = "c1fbf7dbf8530662aac9c026da5eda2682c0b582459d7a5d072af32e61385c3e"
INPUT_SHA = "da8aa4b6c864b5260bcc7d288b78c890cc5504779913729e4fefbdf5aac10617"
RECORD_SHA = "d1da4413cd00650c885afb776e0920cee9c7e8fc1f22b74fef1f0b62aaf76ac9"
WEIGHT_SHA = "e4ec15b17cbf6d7bcb3faf75b98c696e8ce8c916ed06bd8762e12d278f21c4fd"
MODEL_ID = "ee218ed3b6e446a3fbe01cb81e78d32b629785e012e0adfe596476fa07055630"
BASE_ID = "ed3bb0b61218862191b93a6acf3ee8ca1be8c317f562a506d4e26d4d94ee9dff"
RUNTIME_ID = "f1b54ab0345706c54a24475c4f2d20455d913887754a55edbe886bb1fe174768"
DEPENDENCIES = {
    "tools/hcsn/numeric_belief_20261231/model.py":
        "e13a6d1c8fb72e215a20316be9d20d89736a461086083794975e61a9c026b2ee",
    "tools/hcsn/regime_belief_20261231/model.py":
        "30bf7c70e9359cf3e80db14c010d9e7097d84204bd6f118ad3a468df4ca23565",
}
FAMILIES = ("markov_iid", "markov_high_hazard")
INPUT_FIELDS = ("family", "label", "mirror", "observations", "pair", "seed")
ROW_FIELDS = set(INPUT_FIELDS) | {
    "input_sha256", "scores", "prequential_log_loss", "historical_core_calls",
    "numeric_forecast_calls", "numeric_forward_calls",
}
MEMBERS = {"PROTOCOL.json", "RECORDS.jsonl.gz", "RECOVERY_RECEIPT.json",
           "RESULT.json", "controller.py", "BUNDLE_MANIFEST.json"}
ARRAYS = {
    "log_joint": (512, 65, 12, 2),
    "joint": (512, 65, 12, 2),
    "forecast_plus": (512, 64),
    "outputs": (512, 64, 2),
    "decomposition": (512, 64, 10),
    "oracle_posterior_plus": (512, 65),
    "oracle_forecast_plus": (512, 64),
}
ARRAY_BYTES = 16715776
OTHER_LIMIT = 8 * 1024 * 1024
TOTAL_LIMIT = 64 * 1024 * 1024
SOURCE_BASE = "tools/hcsn/pred_old_panel_diagnostic_20261231/"
SCRIPTS = ("contract.py", "replay.py", "verify_saved.py")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def line(value):
    return (json.dumps(value, sort_keys=True, allow_nan=False) + "\n").encode()


def read_bounded(path, maximum):
    path = Path(path)
    require(path.is_file() and path.stat().st_size <= maximum, "input size")
    data = path.read_bytes()
    require(len(data) <= maximum, "input grew during read")
    return data


def json_bytes(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def write_new(path, value):
    data = json_bytes(value)
    with Path(path).open("xb") as handle:
        handle.write(data)
    return len(data)


def check_sources(root, protocol):
    require(set(protocol["sources"]) == set(DEPENDENCIES) |
            {SOURCE_BASE + name for name in SCRIPTS}, "exact source set")
    actual = {}
    for relative, expected in protocol["sources"].items():
        raw = read_bounded(Path(root) / relative, 131072)
        actual[relative] = sha(raw)
        require(actual[relative] == expected, "changed source: " + relative)
    for relative, expected in DEPENDENCIES.items():
        require(actual[relative] == expected, "frozen runtime source")
    return actual


def read_panel(path):
    raw = read_bounded(path, 670011)
    require(len(raw) == 670011 and sha(raw) == ARCHIVE_SHA, "original panel bytes")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        entries = archive.infolist()
        require(len(entries) == 6 and {e.filename for e in entries} == MEMBERS,
                "exact original archive members")
        require(sum(e.file_size for e in entries) < 1048576, "original ZIP bound")
        parts = {e.filename: archive.read(e) for e in entries}
    manifest = json.loads(parts["BUNDLE_MANIFEST.json"])
    require(set(manifest["files"]) == MEMBERS - {"BUNDLE_MANIFEST.json"},
            "original member manifest")
    require(all(sha(parts[name]) == expected
                for name, expected in manifest["files"].items()), "original member bytes")
    require(sha(parts["PROTOCOL.json"]) == PROTOCOL_SHA and
            sha(parts["RECORDS.jsonl.gz"]) == RECORD_SHA, "protocol and records")
    original = json.loads(parts["PROTOCOL.json"])
    require(original["inputs_sha256"] == INPUT_SHA and
            original["examples"] == 2560 and original["independent_pairs"] == 1280,
            "original panel dimensions")
    require(original["artifacts"]["regime"]["model_id"] == MODEL_ID and
            original["artifacts"]["regime"]["artifact_sha256"] == WEIGHT_SHA and
            original["artifacts"]["base"]["model_id"] == BASE_ID, "original actor identity")
    with gzip.GzipFile(fileobj=io.BytesIO(parts["RECORDS.jsonl.gz"])) as handle:
        expanded = handle.read(16 * 1024 * 1024 + 1)
    require(len(expanded) <= 16 * 1024 * 1024 and expanded.endswith(b"\n"),
            "bounded complete JSONL")
    rows = [json.loads(value) for value in expanded.splitlines()]
    require(len(rows) == 2560, "complete old records")
    require(sha(b"".join(line({key: row[key] for key in INPUT_FIELDS}) for row in rows))
            == INPUT_SHA, "original input projection")
    for index, row in enumerate(rows):
        family_index, local = divmod(index, 256)
        pair, mirror_index = divmod(local, 2)
        family, phases, _ = original["scenarios"][family_index]
        require(set(row) == ROW_FIELDS and row["family"] == family and
                type(row["pair"]) is int and row["pair"] == pair and
                type(row["mirror"]) is int and row["mirror"] == (1, -1)[mirror_index] and
                type(row["seed"]) is int and row["seed"] == 91031000 + family_index*100000 + pair,
                "old record identity and order")
        observations = row["observations"]
        require(isinstance(observations, str) and len(observations) == phases[-1][0]
                and set(observations) <= {"+", "-"} and
                sha(observations.encode()) == row["input_sha256"], "observations")
        require(type(row["label"]) is int and row["label"] in (-1, 1), "terminal label")
        require(all(math.isfinite(value) for key in ("scores", "prequential_log_loss")
                    for value in row[key].values()), "finite saved scores")
    selected = rows[256:512] + rows[1024:1280]
    for i, family in enumerate(FAMILIES):
        require(original["scenarios"][(1, 4)[i]][1] ==
                [[64, 0.8, (0.125, 0.25)[i]]], "original known-law diagnostic scope")
        block = selected[i*256:(i+1)*256]
        require(all(row["family"] == family and len(row["observations"]) == 64
                    for row in block), "frozen two-family selection")
        for pair in range(128):
            positive, negative = block[2*pair:2*pair+2]
            require(positive["label"] == -negative["label"] and
                    negative["observations"] ==
                    positive["observations"].translate(str.maketrans("+-", "-+")),
                    "complete dependent mirror pair")
    return selected, original


def check_quota(output):
    files = [p for p in Path(output).rglob("*") if p.is_file()]
    total = sum(p.stat().st_size for p in files)
    other = sum(p.stat().st_size for p in files
                if p.suffix != ".npy" and p.name != "RAW_DIAGNOSTIC.zip")
    require(other <= OTHER_LIMIT and total <= TOTAL_LIMIT, "frozen output quota")
    return {"files": len(files), "bytes": total, "other_bytes": other}
