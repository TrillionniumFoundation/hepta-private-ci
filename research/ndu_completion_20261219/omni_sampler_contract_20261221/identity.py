"""Byte-only gates, independent of Fraction/Torch fixture implementation."""
from pathlib import Path

from common import HERE, PLAN, SOURCES, identity, read_json, require


def collect():
    binding = read_json(HERE / "ENVIRONMENT_BINDING.json")
    require(binding["schema"] == "hepta.omni.sampler.environment.v1" and len(binding["files"]) == 14,
            "Fixed fourteen explicit external identities")
    files = {"source/" + name: identity(HERE / name) for name in SOURCES}
    for name, entry in sorted(binding["files"].items()):
        require(Path(entry["path"]).is_absolute(), "Absolute externally observed source/tool path")
        observed = identity(entry["path"])
        require(observed == {k: entry[k] for k in ("bytes", "sha256")}, "Unchanged external identity: " + name)
        files["external/" + name] = observed
    require(len(files) == 26, "Twelve local source/protocol and fourteen external identities")
    return dict(schema="hepta.omni.sampler.freeze.v1", plan=PLAN, files=files,
        identity_scope="Byte hashes only; no Torch import, fixture generation, model/data read or native compilation")


def verify(expected_sha256):
    path = HERE / "SOURCE_FREEZE.json"
    require(identity(path)["sha256"] == expected_sha256, "Published source-freeze bytes")
    fixed = read_json(path)
    actual = collect()
    require(actual == fixed, "All frozen identities and plan match")
    return actual


def publication_gate(publication, receipt_path, receipt_sha256, freeze_sha256):
    receipt = Path(receipt_path)
    require(identity(receipt)["sha256"] == receipt_sha256, "Fixed root publication receipt")
    value = read_json(receipt)
    require(len(publication) == 40 and all(c in "0123456789abcdef" for c in publication)
            and value["schema"] == "hepta.omni.sampler.publication.v1"
            and value["publication"] == publication and value["source_freeze_sha256"] == freeze_sha256
            and value["remote_content_and_git_blobs_verified"] is True, "Root's real remote publication evidence")
    names = (*SOURCES, "SOURCE_FREEZE.json")
    require(set(value["files"]) == set(names) and value["files"] == {n: identity(HERE / n) for n in names},
            "All thirteen published source/freeze contents")
    return dict(publication=publication, receipt=identity(receipt), files=value["files"])
