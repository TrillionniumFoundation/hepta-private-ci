"""Keep original timestamp semantics while admitting its added source checks."""
import hashlib
import json
from pathlib import Path

import qualification_custody as C


PROFILE = "hia/tests/fixtures/qualification_timestamp_extension.json"
PROFILE_SHA256 = "278cead0e05267c0f8a84bbb09e19615ce10a667d478cc23ae4872decea0b65c"
CONTRACT = "hia/objective_timestamp.buffer_contract.json"
DRIVER = "hia/tests/test_objective_timestamp_abi.py"


def raw_file(repo, relative):
    path = Path(relative)
    C.require(not path.is_absolute() and ".." not in path.parts
              and (repo / path).is_file() and not (repo / path).is_symlink(),
              "timestamp qualification input must be a regular repository file")
    return (repo / path).read_bytes()


def admit_extensions(repo, original_rows):
    """Prove the exact two reviewed extensions leave the original inputs intact."""
    encoded = raw_file(repo, PROFILE)
    C.require(hashlib.sha256(encoded).hexdigest() == PROFILE_SHA256,
              "timestamp source extension profile changed")
    profile = json.loads(encoded)
    C.require(profile["schema"] == "codex.hia.timestamp-qualification-extension.v1"
              and profile["source_revision"] == "2d805d3178ab7ee4eac87df8888050acb8e0faf0"
              and profile["historical_qualification_transferred"] is False,
              "timestamp source extension scope differs")
    original = {row["path"]: row for row in original_rows}
    bindings = profile["bindings"]
    C.require([row["path"] for row in bindings] == [CONTRACT, DRIVER],
              "timestamp source extensions must have the two reviewed inputs")
    current, retained = {}, {}
    for row in bindings:
        name = row["path"]
        C.require(original[name]["bytes"] == row["original_bytes"]
                  and original[name]["sha256"] == row["original_sha256"],
                  "timestamp source extension changed an original obligation")
        retained[name] = raw_file(repo, row["original_fixture"])
        current[name] = raw_file(repo, name)
        for raw, length, digest in (
                (retained[name], row["original_bytes"], row["original_sha256"]),
                (current[name], row["current_bytes"], row["current_sha256"])):
            C.require(len(raw) == length and hashlib.sha256(raw).hexdigest() == digest,
                      "timestamp original or qualification extension bytes differ: " + name)

    old_contract, new_contract = json.loads(retained[CONTRACT]), json.loads(current[CONTRACT])
    additions = {"integration_parent", "hepta_revision", "source_selection", "qualification_sources"}
    C.require(set(new_contract) == set(old_contract) | additions
              and not set(old_contract) & additions
              and {key: value for key, value in new_contract.items() if key not in additions} == old_contract,
              "timestamp qualification extension changed the original contract")
    source = current[DRIVER].decode()
    begin = source.index("QUALIFICATION_PATHS = (")
    end = source.index("def verify(args, report):", begin)
    C.require(hashlib.sha256(source[begin:end].encode()).hexdigest()
              == profile["driver_extension_sha256"],
              "timestamp qualification source checker differs")
    restored = source[:begin] + source[end:]
    call = "    qualification_files = qualification_sources(contract, report)\n"
    extended = 'ROOT / AUTHORITY["fixture"], library, *qualification_files]'
    C.require(restored.count(call) == restored.count(extended) == 1,
              "timestamp qualification insertion points differ")
    restored = restored.replace(call, "", 1).replace(
        extended, 'ROOT / AUTHORITY["fixture"], library]', 1)
    C.require(restored.encode() == retained[DRIVER],
              "timestamp qualification extension changed the original ABI driver")

    sources = new_contract["qualification_sources"]
    C.require(len(sources) == len({row["path"] for row in sources}) == 11,
              "timestamp current consumer source inventory differs")
    for row in sources:
        raw = raw_file(repo, row["path"])
        C.require(len(raw) == row["bytes"] and hashlib.sha256(raw).hexdigest() == row["sha256"],
                  "timestamp current consumer source changed: " + row["path"])
    return {row["path"]: {"original_fixture": row["original_fixture"],
                          "original_sha256": row["original_sha256"],
                          "current_sha256": row["current_sha256"],
                          "original_semantics_unchanged": True} for row in bindings}
