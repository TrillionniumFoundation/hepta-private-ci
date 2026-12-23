"""Independent artifact, provenance and dataset checks; no network or training."""

import csv
import hashlib
import io
import json
import stat
import zipfile
from pathlib import Path, PurePosixPath

import numpy as np

PROTOCOL_SHA256 = "d2cde87cfedbc1f6449d4c45fb995cd669f5077b3595a6fe4793c54644f6f611"
V2_ZIP_SHA256 = "3db4507fb59dd7a48503292bdcaac281e757a93df0773073defab259a190acef"
IMPLEMENTATION_SHA256 = {
    "confirmation.py": "0aff52fa90e03f27e231fc26df4bd65d1a81c90b131aa7def27006085c08a1ef",
    "confirmation_data.py": "6df949dd3924cccebd80a063e5fe0150c8e1c3f426de6441f364439c7873755c",
}
SEEDS = (1103, 2207, 3301)
ROUTES = ("", "T", "TI", "I", "IT")
MODES = ("dynamic", "static")
METRICS = ("utility", "quality", "accuracy", "pixel_error", "macs")
MASTER_SEED = 2026122303
COUNT = 3823
FEE = 0.000005


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read_npz(path):
    with np.load(path, allow_pickle=False) as archive:
        return {name: archive[name].copy() for name in archive.files}


def array_digest(array):
    value = np.ascontiguousarray(array)
    header = json.dumps({"shape": list(value.shape), "dtype": value.dtype.str}, sort_keys=True).encode()
    return hashlib.sha256(header + b"\0" + value.tobytes()).hexdigest()


def compare(actual, expected, name, atol=0.0):
    a, b = np.asarray(actual), np.asarray(expected)
    require(a.shape == b.shape, name + ": shape mismatch")
    require(np.isfinite(a).all() and np.isfinite(b).all(), name + ": nonfinite value")
    error = float(np.max(np.abs(a.astype(np.float64) - b.astype(np.float64)))) if a.size else 0.0
    require(error <= atol, name + ": numeric mismatch")
    return error


def receipt_hash(receipt, field):
    value = receipt
    for key in field.split("."):
        require(isinstance(value, dict) and key in value, "Receipt hash field missing")
        value = value[key]
    require(isinstance(value, str) and len(value) == 64
            and all(char in "0123456789abcdef" for char in value), "Invalid receipt SHA256")
    return value


def safe_extract(archive_path, receipt_path, field, destination):
    destination = Path(destination).resolve()
    require(not destination.exists(), "Extraction directory must be new")
    require(all(not Path(path).resolve().is_relative_to(destination)
                for path in (archive_path, receipt_path)), "Extraction overlaps an input file")
    expected = receipt_hash(read_json(receipt_path), field)
    require(digest(archive_path) == expected, "Outer receipt artifact hash mismatch")
    require(Path(archive_path).stat().st_size <= 33554432, "Archive exceeds frozen 32 MiB limit")
    with zipfile.ZipFile(archive_path) as archive:
        entries = archive.infolist()
        require(len(entries) <= 1024 and sum(item.file_size for item in entries) <= 134217728,
                "Unexpected archive expansion")
        names = []
        for item in entries:
            relative = PurePosixPath(item.filename)
            require(not relative.is_absolute() and bool(relative.parts)
                    and not any(part in ("", ".", "..") for part in relative.parts)
                    and "\\" not in item.filename and "\0" not in item.filename and ":" not in item.filename,
                    "Unsafe archive member name")
            mode = stat.S_IFMT(item.external_attr >> 16)
            require(mode in (0, stat.S_IFREG, stat.S_IFDIR), "Nonregular archive member")
            names.append(item.filename)
        require(len(names) == len(set(names)), "Duplicate archive member names")
        destination.mkdir(parents=True, exist_ok=False)
        for item in entries:
            path = destination.joinpath(*PurePosixPath(item.filename).parts)
            require(path.resolve().is_relative_to(destination), "Archive member escapes extraction directory")
            if item.is_dir():
                path.mkdir(parents=True, exist_ok=True)
            else:
                path.parent.mkdir(parents=True, exist_ok=True)
                with path.open("xb") as handle:
                    handle.write(archive.read(item))
    manifest = read_json(destination / "FILE_MANIFEST.json")
    files = manifest["files"]
    actual_names = {path.relative_to(destination).as_posix() for path in destination.rglob("*") if path.is_file()}
    require(actual_names == set(files) | {"FILE_MANIFEST.json"}, "Manifest does not cover exact payload")
    for name, record in files.items():
        path = destination / name
        require(path.stat().st_size == record["bytes"] and digest(path) == record["sha256"],
                "File manifest mismatch: " + name)
    return dict(artifact_sha256=expected, receipt_sha256=digest(receipt_path),
                receipt_hash_field=field, verified_payload_files=len(files),
                file_manifest_sha256=digest(destination / "FILE_MANIFEST.json"))


def unique_member(archive, basename):
    names = [item.filename for item in archive.infolist()
             if not item.is_dir() and PurePosixPath(item.filename).name == basename]
    require(len(names) == 1, "Ambiguous archived basename: " + basename)
    return archive.read(names[0]), names[0]


def verify_provenance(root, v2_archive):
    protocol_path = root / "source/confirmation/PROTOCOL.json"
    require(digest(protocol_path) == PROTOCOL_SHA256, "Frozen confirmation protocol changed")
    protocol = read_json(protocol_path)
    identity = read_json(root / "INPUT_IDENTITIES.json")
    expected_identities = {"confirmation/PROTOCOL.json": PROTOCOL_SHA256}
    for name, expected in IMPLEMENTATION_SHA256.items():
        require(digest(root / "source/confirmation" / name) == expected, "Confirmation implementation changed")
        expected_identities["confirmation/" + name] = expected
    for name, expected in protocol["provenance"]["v2_source_sha256"].items():
        require(digest(root / "source" / name) == expected, "V2 source changed: " + name)
        expected_identities["v2/" + name] = expected
    for name, expected in protocol["provenance"]["old_bundle_files_sha256"].items():
        require(digest(root / "old_bundle" / name) == expected, "Old data/weight source changed: " + name)
        expected_identities["old_bundle/" + name] = expected
    require(identity["source_and_old_bundle"] == expected_identities, "Input identity receipt mismatch")
    require(digest(v2_archive) == V2_ZIP_SHA256, "Previously fixed V2 ZIP identity mismatch")
    with zipfile.ZipFile(v2_archive) as archive:
        _, policy_member = unique_member(archive, "policies.json")
        selection_folder = PurePosixPath(policy_member).parent
        for name in ("policies.json", "SELECTION_FIXED_BEFORE_TEST.json", "training_split.json", "environment.json"):
            value = archive.read(str(selection_folder / name))
            require(value == (root / "v2_selection" / name).read_bytes(), "V2 selection copy changed: " + name)
    seal = read_json(root / "v2_selection/SELECTION_FIXED_BEFORE_TEST.json")
    policy_path = root / "v2_selection/policies.json"
    require(seal["selection_complete"] is True and seal["test_data_read"] is False, "Invalid selection seal")
    require(digest(policy_path) == seal["policies_sha256"] == identity["selected_policy_sha256"], "Policy seal mismatch")
    require(digest(root / "v2_selection/SELECTION_FIXED_BEFORE_TEST.json") == identity["selection_seal_sha256"], "Seal identity mismatch")
    require(digest(root / "v2_selection/training_split.json") == seal["training_split_sha256"], "Split identity mismatch")
    environment = read_json(root / "v2_selection/environment.json")
    require(environment["source_sha256"] == protocol["provenance"]["v2_source_sha256"], "V2 source receipt mismatch")
    split = read_json(root / "v2_selection/training_split.json")
    train = read_npz(root / "old_bundle/data/train.npz")
    ids = split["child_ids"] + split["root_ids"]
    require(len(split["child_ids"]) == len(split["root_ids"]) == 539 and len(set(ids)) == 1078
            and sorted(ids) == sorted(train["id"].tolist()), "Fixed child/root split changed")
    choices = read_json(policy_path)
    require(set(choices) == {str(seed) for seed in SEEDS}, "Wrong seed coverage")
    for seed in SEEDS:
        choice = choices[str(seed)]
        policy = choice["policies"]["100"]
        require(choice["head_family"] == "token-conditioned" and policy["width"] == 100
                and choice["static_route"] in ROUTES and type(choice["fallback_dynamic"]) is bool,
                "Policy family, width or static route changed")
        require(choice["checkpoint_sha256"] == digest(root / f"old_bundle/run/training/seed_{seed}/joint.npz"),
                "Policy-generator identity mismatch")
        require(policy["ridge"] in (0.0001, 0.01, 1.0) and policy["margin"] in (0.0, 0.005, 0.02), "Unregistered settings")
        for name, outputs in (("root", 2), ("after_t", 1), ("after_i", 1)):
            w, b = np.asarray(policy[name]["weight"]), np.asarray(policy[name]["bias"])
            require(w.shape == (10, 100, outputs) and b.shape == (10, outputs)
                    and np.isfinite(w).all() and np.isfinite(b).all(), "Invalid sealed head")
    return protocol, choices


def check_array_receipt(path, receipt):
    require(path.stat().st_size == receipt["bytes"] and digest(path) == receipt["sha256"], "NPZ file receipt mismatch")
    arrays = read_npz(path)
    require(set(arrays) == set(receipt["arrays"]), "NPZ array inventory mismatch")
    for name, value in arrays.items():
        expected = receipt["arrays"][name]
        require(list(value.shape) == expected["shape"] and value.dtype.str == expected["dtype"]
                and array_digest(value) == expected["sha256"], "Array identity mismatch: " + name)
    return arrays


def parse_pixels(payload, count, class_counts):
    rows = list(csv.reader(io.StringIO(payload.decode("ascii"))))
    require(len(rows) == count and all(len(row) == 65 for row in rows), "Official CSV layout/count changed")
    require(all(field.strip().isdigit() for row in rows for field in row), "Noninteger official field")
    values = np.asarray([[int(field) for field in row] for row in rows], dtype=np.int64)
    require(((values[:, :64] >= 0) & (values[:, :64] <= 16)).all()
            and ((values[:, 64] >= 0) & (values[:, 64] <= 9)).all(), "Official range changed")
    compare(np.bincount(values[:, 64], minlength=10), class_counts, "Official class counts")
    return values[:, :64].astype(np.uint8), values[:, 64]


def verify_duplicates(root, tra, tra_labels, tes, tes_labels):
    def groups(pixels):
        answer = {}
        for i, row in enumerate(pixels):
            answer.setdefault(row.tobytes(), []).append(i)
        return answer
    def signature(ids, labels):
        return (tuple(ids), tuple(labels[ids].tolist()), len(set(labels[ids].tolist())) > 1)
    def saved(record):
        return (tuple(record["row_ids"]), tuple(record["labels"]), record["conflicting_labels"])
    a, b = groups(tra), groups(tes)
    record = read_json(root / "DUPLICATES.json")
    for name, grouped, labels in (("tra", a, tra_labels), ("tes", b, tes_labels)):
        expected = sorted(signature(ids, labels) for ids in grouped.values() if len(ids) > 1)
        require(sorted(saved(item) for item in record[name + "_groups"]) == expected, "Duplicate groups changed")
        require(record[name + "_repeated_rows_beyond_first"] == sum(len(ids) - 1 for ids in grouped.values()), "Duplicate count changed")
    cross = sorted((signature(ids, tra_labels), signature(b[key], tes_labels)) for key, ids in a.items() if key in b)
    require(sorted((saved(item["tra"]), saved(item["tes"])) for item in record["cross_partition_groups"]) == cross,
            "Cross-partition duplicate groups changed")
    matched = sum(len(ids) for key, ids in a.items() if key in b)
    require(record["tra_rows_matching_any_tes"] == matched, "Cross-partition duplicate count changed")
    return dict(tra_duplicate_groups=len(record["tra_groups"]),
                tra_repeated_rows_beyond_first=record["tra_repeated_rows_beyond_first"],
                cross_partition_pixel_groups=len(cross), tra_rows_matching_any_tes=matched,
                all_rows_retained=True)


def verify_dataset(root, protocol):
    official = root / "official/optical_recognition_handwritten_digits.zip"
    received = read_json(root / "INPUT_IDENTITIES.json")["official_zip"]
    require(digest(official) == received["sha256"] and official.stat().st_size == received["bytes"], "Official ZIP identity changed")
    members = read_json(root / "OFFICIAL_MEMBERS.json")
    metadata = protocol["official_metadata_claim"]
    with zipfile.ZipFile(official) as archive:
        datasets = {}
        for name, count, counts in (("optdigits.tes", 1797, metadata["test_label_counts"]),
                                    ("optdigits.tra", COUNT, metadata["training_label_counts"])):
            payload, member = unique_member(archive, name)
            expected = members[name]
            require(member == expected["member"] and len(payload) == expected["bytes"]
                    and hashlib.sha256(payload).hexdigest() == expected["sha256"], "Official member receipt mismatch")
            datasets[name] = parse_pixels(payload, count, counts)
    tes, tes_labels = datasets["optdigits.tes"]
    old_target = np.empty((1797, 64), dtype=np.float32)
    old_label = np.empty(1797, dtype=np.int64)
    seen = np.zeros(1797, dtype=np.int64)
    for split in ("train", "validation", "test"):
        filename = "train.npz" if split == "train" else split + "_targets.npz"
        old = read_npz(root / "old_bundle/data" / filename)
        ids = old["id"]
        require(np.issubdtype(ids.dtype, np.integer) and ((ids >= 0) & (ids < 1797)).all(), "Invalid old original IDs")
        np.add.at(seen, ids, 1)
        old_target[ids], old_label[ids] = old["target"], old["label"]
        if split != "train":
            compare(ids, read_npz(root / "old_bundle/data" / (split + "_inputs.npz"))["id"], "Old input IDs")
    compare(seen, np.ones(1797), "Exact old row coverage")
    compare(old_target, (tes / 16).astype(np.float32), "Official tes clean-pixel alignment")
    compare(old_label, tes_labels, "Official tes label alignment")
    relation = read_json(root / "SOURCE_RELATION_PASSED.json")
    require(relation["matched_rows"] == 1797 and relation["no_remapping"] is True
            and relation["tra_content_parsed_before_gate"] is False and relation["protocol_sha256"] == PROTOCOL_SHA256,
            "Source relation gate receipt mismatch")
    require(relation["clean_target_sha256"] == array_digest(old_target)
            and relation["labels_sha256"] == array_digest(old_label), "Alignment array identity mismatch")
    tra, labels = datasets["optdigits.tra"]
    corruption = read_json(root / "CORRUPTION_FIXED_BEFORE_SCORING.json")
    require(corruption["corruption"] == protocol["corruption"] and corruption["all_rows_retained"] is True
            and corruption["source_relation_passed"] is True and corruption["labels_never_passed_to_rollout"] is True,
            "Corruption freeze receipt changed")
    data = check_array_receipt(root / "confirmation_inputs.npz", corruption["input_arrays"])
    compare(data["official_tra_row_id"], np.arange(COUNT), "All official tra row IDs")
    compare(data["raw_pixels"], tra, "All official tra pixels")
    compare(data["label"], labels, "All official tra labels")
    clean = (tra / 16).astype(np.float32)
    compare(data["clean_target"], clean, "Clean target normalization")
    rebuilt = np.empty((COUNT, 128), dtype=np.float32)
    sigmas = np.empty(COUNT, dtype=np.float32)
    for row in range(COUNT):
        rng = np.random.default_rng(np.random.SeedSequence([MASTER_SEED, row]))
        sigma = (0.05, 0.2, 0.4)[int(rng.integers(3))]
        noisy = np.clip(clean[row] + rng.normal(0, sigma, size=64), 0, 1)
        visible = rng.random(64) >= 0.3
        rebuilt[row] = np.concatenate((noisy * visible, visible))
        sigmas[row] = sigma
    compare(data["x"], rebuilt, "Full fixed corruption reconstruction")
    compare(data["sigma"], sigmas, "Full sigma reconstruction")
    require(data["x"].dtype == rebuilt.dtype and data["sigma"].dtype == sigmas.dtype
            and np.array_equal(data["x"].view(np.uint32), rebuilt.view(np.uint32))
            and np.array_equal(data["sigma"].view(np.uint32), sigmas.view(np.uint32)),
            "Corruption reconstruction is not bitwise equal")
    duplicates = verify_duplicates(root, tra, labels, tes, tes_labels)
    return data, dict(official_tes_rows=1797, official_tra_rows=COUNT,
                      raw_pixel_and_label_alignment="exact", corruption_reconstruction="bitwise",
                      duplicate_diagnostics=duplicates, writer_ids_available=False)
