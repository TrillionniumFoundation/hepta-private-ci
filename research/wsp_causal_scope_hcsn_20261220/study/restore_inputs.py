#!/usr/bin/env python3
"""Restore the ten pinned public inputs for study.py; never fetch official test.
Requires Python 3 standard library and HTTPS access to raw.githubusercontent.com.
Archives remain in memory; only four named regular members are read.
"""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import tarfile
import urllib.request

COMMIT = "c3a090dc05ece8a6c821cd9fc39fd489ec33d38b"
BASE = ("https://raw.githubusercontent.com/TrillionniumFoundation/"
        "hepta-private-ci/" + COMMIT + "/research/hcsn_continuous_boundary/")
NATIVE = "audit/native_continuation/hcsn_qvi_native/"
LIMIT = 1024 * 1024
PINS = {
    "train.npz": "f2fa113df27bcb7b79f8131e0477b7560b5d44c6788aeccd9bbe92bcb9e47160",
    "split.npz": "ebfc06efe1a440a93699e851fe9a31801e87290337905a02ad7781ef06732e20",
    "numpy_oracle.py": "57dbe6a76220da09e29e55ca53a071c67cd9d25bff9e0ea447449e6475ede199",
    "model_format.py": "85ffa65a857a44df54cbc4b7705d47ece6b3d441fe8cd06e01ca53e4ad806d48",
    "trained_raw.hcsnq": "143327a76405958b17ccf3ea6f7c3db50b5f4f9efca4c7f339104562a7b39299",
    "trained_anchored_folded.hcsnq": "0ceae27ca0dab28d059612fc88d395475e543f349c71c4122eafb3f1204e3f26",
    "trained_raw.torch_logits.bin": "fd39bbf532769494bf90e38c403e59051c1e5b54415d508e361f314def079505",
    "trained_anchored_folded.torch_logits.bin": "8572e98e2d0d3eb1fa79b4421b91ac9fbd926018ee5b30cc78415d5621c352cc",
    "original_raw_selected.npz": "c896435c592be5eab59f12d0045c684af2dae93dc6b34a7f454ae5dc67bbfaa2",
    "original_anchored_selected.npz": "664fb57393192de45959107c0549165ee41df953a629878f37801a0ab4be528a",
}
DIRECT = {
    "numpy_oracle.py": NATIVE + "fixtures/numpy_oracle.py",
    "model_format.py": NATIVE + "model_format.py",
    "trained_raw.hcsnq": NATIVE + "fixtures/trained_raw.hcsnq",
    "trained_anchored_folded.hcsnq": NATIVE + "fixtures/trained_anchored_folded.hcsnq",
    "trained_raw.torch_logits.bin": NATIVE + "fixtures/trained_raw.torch_logits.bin",
    "trained_anchored_folded.torch_logits.bin": NATIVE + "fixtures/trained_anchored_folded.torch_logits.bin",
}
ARCHIVES = (
    (
        "experiments/primary_training/archives/training_seed271_initial.tar.gz",
        "1ab993099dd0be33c78316837a4edd29f5377957fa7f7ae4f188a9eae40f4fd6",
        {
            "training/data/pendigits_train_only.npz": "train.npz",
            "training/results/split.npz": "split.npz",
            "training/results/qvi_271_selected.npz": "original_raw_selected.npz",
        },
    ),
    (
        "experiments/primary_training/archives/training_seed271_anchor_resume.tar.gz",
        "6c7d1f8c118305212db55db0c2a7e2e8665d8a2d0747cf47db4ca44a35d55499",
        {
            "training/results/qvi_anchored_271_selected.npz": "original_anchored_selected.npz",
        },
    ),
)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def require_pin(name, data, expected):
    actual = digest(data)
    if actual != expected:
        raise ValueError("SHA256 mismatch for " + name + ": " + actual)


def download(relative):
    url = BASE + relative
    request = urllib.request.Request(url, headers={"User-Agent": "hcsn-pinned-input-restore/1"})
    with urllib.request.urlopen(request, timeout=40) as response:
        if not response.geturl().startswith("https://"):
            raise ValueError("HTTPS redirect required")
        data = response.read(LIMIT + 1)
    if len(data) > LIMIT:
        raise ValueError("Download exceeds one MiB: " + relative)
    return data, url


def checked_existing(path, expected):
    if path.is_symlink():
        raise ValueError("Refusing a symlink destination: " + str(path))
    if path.exists():
        if not path.is_file() or path.read_bytes() != expected:
            raise ValueError("Existing destination differs: " + str(path))
        return True
    return False


def write_new_or_identical(path, data):
    if checked_existing(path, data):
        return
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    flags |= getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(path, flags, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(data)


def restore(destination):
    if destination.is_symlink():
        raise ValueError("Destination directory must not be a symlink")
    restored = {}
    entries = {}
    downloads = []
    for name, relative in DIRECT.items():
        data, url = download(relative)
        require_pin(name, data, PINS[name])
        restored[name] = data
        entries[name] = {"url": url, "sha256": digest(data), "bytes": len(data)}
        downloads.append({"url": url, "sha256": digest(data), "bytes": len(data)})
    for relative, archive_sha, members in ARCHIVES:
        archive, url = download(relative)
        require_pin(relative, archive, archive_sha)
        downloads.append({"url": url, "sha256": archive_sha, "bytes": len(archive)})
        with tarfile.open(fileobj=io.BytesIO(archive), mode="r:gz") as bundle:
            names = [item.name for item in bundle.getmembers()]
            for member_name, output_name in members.items():
                if names.count(member_name) != 1:
                    raise ValueError("Missing or duplicate whitelisted member: " + member_name)
                member = bundle.getmember(member_name)
                if not member.isfile() or member.size > LIMIT:
                    raise ValueError("Expected a bounded regular file: " + member_name)
                stream = bundle.extractfile(member)
                if stream is None:
                    raise ValueError("Unreadable member: " + member_name)
                with stream:
                    data = stream.read(LIMIT + 1)
                if len(data) != member.size:
                    raise ValueError("Member size mismatch: " + member_name)
                require_pin(output_name, data, PINS[output_name])
                restored[output_name] = data
                entries[output_name] = {
                    "url": url, "archive_sha256": archive_sha, "member": member_name,
                    "sha256": digest(data), "bytes": len(data),
                }
    if set(restored) != set(PINS):
        raise AssertionError("The exact ten required inputs were not recovered")
    receipt = {
        "schema": "hcsn.public-pinned-input-restore.v1",
        "repository_visibility": "PUBLIC",
        "source_commit": COMMIT,
        "inputs": entries,
        "downloads": downloads,
        "input_count": len(restored),
        "input_bytes": sum(map(len, restored.values())),
        "all_sha256_verified": True,
        "archives_persisted": False,
        "tar_read_policy": "Only four explicitly whitelisted regular members; no extractall",
        "official_test_downloaded_or_opened": False,
        "model_inference_or_training_executed": False,
        "uci_attribution": {
            "authors": ["E. Alpaydin", "F. Alimoglu"],
            "dataset": "Pen-Based Recognition of Handwritten Digits",
            "repository": "UCI Machine Learning Repository",
            "doi": "10.24432/C5MG6K",
            "license": "CC BY 4.0",
        },
    }
    receipt_bytes = (json.dumps(receipt, indent=2, sort_keys=True) + "\n").encode()
    destination.mkdir(parents=True, exist_ok=True)
    # Check every destination before any write; existing identical inputs are reusable.
    for name, data in {**restored, "RESTORE_INPUTS.json": receipt_bytes}.items():
        checked_existing(destination / name, data)
    for name, data in restored.items():
        write_new_or_identical(destination / name, data)
    write_new_or_identical(destination / "RESTORE_INPUTS.json", receipt_bytes)
    for name, data in restored.items():
        require_pin(name, (destination / name).read_bytes(), PINS[name])
    print(json.dumps({
        "destination": str(destination.resolve()),
        "input_count": len(restored),
        "input_bytes": receipt["input_bytes"],
        "all_sha256_verified": True,
        "official_test_downloaded_or_opened": False,
        "receipt_sha256": digest(receipt_bytes),
    }, sort_keys=True))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--destination", type=Path, default=Path(__file__).resolve().parent)
    args = parser.parse_args()
    restore(args.destination)


if __name__ == "__main__":
    main()
