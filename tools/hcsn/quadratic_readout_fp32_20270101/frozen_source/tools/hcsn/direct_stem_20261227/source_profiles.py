"""Exact source profiles for direct-stem artifacts; no model imports.

Historical archive verification and current execution admission are distinct.
No profile is selected by shape alone, and callers cannot supply a new hash.
"""
from copy import deepcopy
import hashlib
from pathlib import Path

LEGACY_PROFILE = "direct-renewal-normalized-143a05e-v1"
CURRENT_PROFILE = "direct-renewal-stable-gap-3e9df1af-v2"
LEGACY_SCHEMA = "hepta.hcsn.direct-orthonormal-programmed-stem.v1"
CURRENT_SCHEMA = "hepta.hcsn.direct-orthonormal-programmed-stem.v2"
LEGACY_COMPILER_SHA256 = "3561face7e8c69e268644b49630a9be29f78e08be2c00c01da5627823ba7a562"
LEGACY_UPSTREAM = {
    "repository": "TrillionniumFoundation/hepta-private-ci",
    "branch": "research/hcsn-rsi-stem-20261227-49878",
    "commit": "143a05e75e0c2bc3bb2b7d23196316dff5968eb0",
    "source_directory": "tools/hcsn/rsi_stem_20261227",
    "original_git_blobs": {
        "config.py": "2d8cece354840fc1aa952d3d54ea67e97fe9d892",
        "model.py": "978240b3aeb21d5bc2149ae051bc70ab84251bb5",
    },
    "normalized_sha256": {
        "config.py": "82686f883b18754989cf09ed63f972168576a2bf2967073e4793eeb0f4da909e",
        "model.py": "ae37b71c544e7159ed83d7cf728e53e60badd4c351184ad3b82fc3fbbe52cb26",
    },
    "normalization": "config.py unchanged; model.py only removes the future annotations import",
}

CURRENT_UPSTREAM = {
    "repository": "TrillionniumFoundation/hepta-private-ci",
    "commit": "82655405824dbd8bd56d55fd86ae0d11ae35d849",
    "source_directory": "tools/hcsn/direct_stem_20261227/upstream",
    "git_blobs": {
        "config.py": "2d8cece354840fc1aa952d3d54ea67e97fe9d892",
        "model.py": "36f6c71d0b01cfab16bb28f2d6e22041587444cd",
    },
    "normalized_sha256": {
        "config.py": "82686f883b18754989cf09ed63f972168576a2bf2967073e4793eeb0f4da909e",
        "model.py": "3e9df1af745713b8f974836a91a2ef3c7a95ead66229235cc796e9143de1b8e3",
    },
    "normalization": "verbatim files at the pinned commit; no source rewriting",
    "predecessor_profile": LEGACY_PROFILE,
    "numerical_change": "slow-decay evaluation of the affine integral for negative gaps",
    "cross_profile_bitwise_equivalence": False,
}


def profile_definition_sha256():
    return hashlib.sha256(Path(__file__).read_bytes()).hexdigest()


def source_for(profile):
    if profile == CURRENT_PROFILE:
        return deepcopy(CURRENT_UPSTREAM)
    if profile == LEGACY_PROFILE:
        return deepcopy(LEGACY_UPSTREAM)
    raise ValueError("unknown direct-stem source profile")


def check_upstream_files(profile=CURRENT_PROFILE):
    """Exact file identity only; successful hashing is not model qualification."""
    root = Path(__file__).parent / "upstream"
    result = {}
    for name, expected in source_for(profile)["normalized_sha256"].items():
        observed = hashlib.sha256((root / name).read_bytes()).hexdigest()
        if observed != expected:
            raise ValueError("direct-stem source profile mismatch: " + profile + "/" + name)
        result[name] = observed
    return result


def check_common_config():
    """Archive interpretation uses the config shared by both declared profiles."""
    expected = CURRENT_UPSTREAM["normalized_sha256"]["config.py"]
    if LEGACY_UPSTREAM["normalized_sha256"]["config.py"] != expected:
        raise ValueError("profiles no longer share their config verifier")
    path = Path(__file__).parent / "upstream" / "config.py"
    observed = hashlib.sha256(path.read_bytes()).hexdigest()
    if observed != expected:
        raise ValueError("direct-stem archive config source mismatch")
    return observed


def checkpoint_profile(metadata, *, current_compiler_sha256):
    """Verify exact declared identities, not execution or creation provenance.

    Only the audited historical compiler is recognized as V1. This does not
    claim support for other historical compiler revisions.
    """
    if type(metadata) is not dict:
        raise ValueError("direct-stem metadata object required")
    schema = metadata.get("schema")
    if schema == LEGACY_SCHEMA:
        profile, compiler = LEGACY_PROFILE, LEGACY_COMPILER_SHA256
    elif schema == CURRENT_SCHEMA:
        profile, compiler = CURRENT_PROFILE, current_compiler_sha256
        if (metadata.get("source_profile_id") != profile or
                metadata.get("source_profile_sha256") != profile_definition_sha256()):
            raise ValueError("current direct-stem profile definition mismatch")
    else:
        raise ValueError("unknown direct-stem artifact schema")
    if metadata.get("source") != source_for(profile):
        raise ValueError("direct-stem declared upstream identity mismatch")
    if metadata.get("compiler_source_sha256") != compiler:
        raise ValueError("direct-stem compiler identity mismatch")
    return profile
