"""Exact real Fashion-MNIST subset; standard-library preparation, no download."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import struct
import zipfile

SOURCES = {
    "train-images-idx3-ubyte": (47040016, "c59f468a2f672dc815687fe0f83887768d799fd8a3f3276145d20f83aa44d888"),
    "train-labels-idx1-ubyte": (60008, "bad3541b69d912435c50bb6ba87bec294ff4f6a2e1246121d8633921760443d9"),
    "t10k-images-idx3-ubyte": (7840016, "5b4141f0afbad91edebe8549f8fcffe087ea10ca49f1dbef5c9a5cd8815ce37b"),
    "t10k-labels-idx1-ubyte": (10008, "0402a96d92fd2663957122ceb108a494c5af83dab82d92729df917d7dec38c34"),
}
COUNTS = {"train": 2048, "validation": 256, "test": 256}
SCHEMA = "hepta.fashion-pixel-subset.v1"
SEED = 2951


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def ranked_indices(domain, count):
    prefix = f"hepta-fashion-subset-v1:{SEED}:{domain}:"
    return sorted(range(count), key=lambda i: (hashlib.sha256((prefix + str(i)).encode()).digest(), i))


def split_indices():
    train = ranked_indices("official_train", 60000)
    return {"train": train[:2048], "validation": train[2048:2304],
            "test": ranked_indices("official_test", 10000)[:256]}


def canonical(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def prepare(raw_dir, output):
    output = Path(output).resolve()
    if output.exists() or Path(__file__).resolve().parent in output.parents:
        raise ValueError("new private archive outside the source directory required")
    raw, sources = {}, {}
    for name, (size, digest) in SOURCES.items():
        path = Path(raw_dir) / name
        if path.is_symlink() or path.stat().st_size != size:
            raise ValueError("raw source shape or link mismatch: " + name)
        data = path.read_bytes()
        if sha(data) != digest:
            raise ValueError("raw source identity mismatch: " + name)
        count = 60000 if name.startswith("train") else 10000
        header = struct.unpack(">IIII", data[:16]) if "images" in name else struct.unpack(">II", data[:8])
        if header != ((2051, count, 28, 28) if "images" in name else (2049, count)):
            raise ValueError("raw IDX header mismatch")
        raw[name] = data
        sources[name] = dict(bytes=size, sha256=digest)
    members, splits = {}, {}
    for split, indices in split_indices().items():
        prefix = "t10k" if split == "test" else "train"
        images, labels = raw[prefix + "-images-idx3-ubyte"], raw[prefix + "-labels-idx1-ubyte"]
        payloads = {"images.u8": b"".join(images[16+i*784:16+(i+1)*784] for i in indices),
                    "labels.u8": bytes(labels[8+i] for i in indices),
                    "indices.u32le": struct.pack("<" + "I"*len(indices), *indices)}
        label_counts = Counter(payloads["labels.u8"])
        if any(label not in range(10) for label in label_counts):
            raise ValueError("invalid class label")
        splits[split] = dict(count=len(indices), official_split=prefix, class_counts=dict(sorted(label_counts.items())), files={})
        for suffix, data in payloads.items():
            name = split + "." + suffix
            members[name] = data
            splits[split]["files"][name] = dict(bytes=len(data), sha256=sha(data))
    license_raw = Path(__file__).with_name("FASHION_MNIST_LICENSE.txt").read_bytes()
    manifest = dict(schema=SCHEMA, source_files=sources, shape=[28, 28], dtype="uint8", splits=splits,
                    publisher_repository="https://github.com/zalandoresearch/fashion-mnist",
                    publisher_commit="b2617bb6d3ffa2e429640350f613e3291e10b141", license="MIT",
                    license_sha256=sha(license_raw), split_ranking_seed=SEED,
                    ranking_rule="ascending SHA256 of hepta-fashion-subset-v1:2951:{domain}:{decimal_index}, then index",
                    domains=["official_train", "official_test"], normalization="float32(u8) / 255",
                    labels_used_for_training_or_selection=False, original_dataset_previously_exposed=True,
                    new_original_E64_identity_claim=False, original_pixels_unchanged=True)
    members["manifest.json"] = canonical(manifest)
    members["FASHION_MNIST_LICENSE.txt"] = license_raw
    output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for name, data in sorted(members.items()):
            info = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, data, compresslevel=6)
    return dict(archive_bytes=output.stat().st_size, archive_sha256=sha(output.read_bytes()), manifest=manifest)


def load_subset(path, expected_sha256):
    """Verify exact archive, raw payloads and deterministic split indices before tensor creation."""
    if Path(path).stat().st_size > 4_000_000:
        raise ValueError("frozen image subset archive too large")
    data = Path(path).read_bytes()
    if len(data) > 4_000_000 or sha(data) != expected_sha256:
        raise ValueError("frozen image subset identity mismatch")
    expected_names = {split + "." + suffix for split in COUNTS for suffix in ("images.u8", "labels.u8", "indices.u32le")}
    expected_names |= {"manifest.json", "FASHION_MNIST_LICENSE.txt"}
    import io
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        if len(archive.namelist()) != len(expected_names) or set(archive.namelist()) != expected_names:
            raise ValueError("unexpected archive members")
        if archive.getinfo("manifest.json").file_size > 16384:
            raise ValueError("manifest too large")
        manifest = json.loads(archive.read("manifest.json"))
        expected_sources = {name: dict(bytes=size, sha256=digest) for name, (size, digest) in SOURCES.items()}
        if manifest["schema"] != SCHEMA or manifest["source_files"] != expected_sources:
            raise ValueError("source provenance mismatch")
        if manifest["shape"] != [28, 28] or manifest["dtype"] != "uint8" or manifest["split_ranking_seed"] != SEED:
            raise ValueError("data representation mismatch")
        license_expected = Path(__file__).with_name("FASHION_MNIST_LICENSE.txt").read_bytes()
        if archive.getinfo("FASHION_MNIST_LICENSE.txt").file_size != len(license_expected):
            raise ValueError("license size mismatch")
        if archive.read("FASHION_MNIST_LICENSE.txt") != license_expected or sha(license_expected) != manifest["license_sha256"]:
            raise ValueError("license identity mismatch")
        result, indices_by_split = {}, split_indices()
        for split, count in COUNTS.items():
            if manifest["splits"][split]["count"] != count:
                raise ValueError("data count mismatch")
            values = {}
            for suffix, size in (("images.u8", count*784), ("labels.u8", count), ("indices.u32le", count*4)):
                name = split + "." + suffix
                if archive.getinfo(name).file_size != size:
                    raise ValueError("subset payload shape mismatch")
                values[suffix] = archive.read(name)
                if manifest["splits"][split]["files"][name] != dict(bytes=size, sha256=sha(values[suffix])):
                    raise ValueError("subset payload identity mismatch")
            if values["indices.u32le"] != struct.pack("<" + "I"*count, *indices_by_split[split]):
                raise ValueError("frozen split indices mismatch")
            if any(label > 9 for label in values["labels.u8"]):
                raise ValueError("label range mismatch")
            result[split] = values
    return manifest, result


def tensors(path, expected_sha256):
    import torch
    manifest, payload = load_subset(path, expected_sha256)
    result = {split: (torch.frombuffer(bytearray(value["images.u8"]), dtype=torch.uint8).reshape(-1, 28, 28).float().div(255),
                      torch.frombuffer(bytearray(value["labels.u8"]), dtype=torch.uint8).long()) for split, value in payload.items()}
    return manifest, result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--raw-dir", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    print(json.dumps(prepare(args.raw_dir, args.output), sort_keys=True, indent=2))
