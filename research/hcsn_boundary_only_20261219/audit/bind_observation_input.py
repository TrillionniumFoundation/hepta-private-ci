"""Bind exact observation bytes to an independently admitted original archive."""

import argparse
import datetime
import hashlib
import io
import json
from pathlib import Path
import re
import zipfile


def digest(payload):
    return hashlib.sha256(payload).hexdigest()


def bind(directory, archive_path):
    prior_bytes = (directory / "MAIN_ADMISSION.json").read_bytes()
    prior = json.loads(prior_bytes)
    identity = re.fullmatch(r"(development|qualification)_seed([0-9]+)_level([0-9]+)", prior["case_id"])
    if (identity is None or prior["source_and_provider_join"] != "passed" or
            prior["case_returned"] is not True or prior["scientific_gate_used_for_admission"] is not False or
            prior["source_commit"] != "8ed2a476e0b334a78713bdf7a38d16776d40b95e" or
            prior["schema"] not in ("hcsn.main-cloud-admission.v1", "hcsn.main-local-admission.v1")):
        raise ValueError("An independently admitted original case is required")
    archive_bytes = archive_path.read_bytes()
    if len(archive_bytes) != prior["archive_bytes"] or digest(archive_bytes) != prior["archive_sha256"]:
        raise ValueError("Archive differs from its independent admission")
    member = "seed%s_level%s/observations.npz" % (identity.group(2), identity.group(3))
    with zipfile.ZipFile(io.BytesIO(archive_bytes)) as archive:
        members = archive.infolist()
        if (len(members) != prior["files"] or len({entry.filename for entry in members}) != len(members)
                or sum(entry.file_size for entry in members) > 128 * 1024 ** 2 or archive.testzip() is not None):
            raise ValueError("Original archive structure differs")
        inventory = json.loads(archive.read("FILES.json"))
        matches = [entry for entry in inventory["files"] if entry["path"] == member]
        observations = archive.read(member)
        if (len(matches) != 1 or matches[0]["bytes"] != len(observations)
                or matches[0]["sha256"] != digest(observations)
                or (directory / member).read_bytes() != observations):
            raise ValueError("Observed input differs from original archived and admitted bytes")
    record = dict(prior, input_binding_schema="hcsn.saved-observation-binding.v1",
        prior_main_admission_sha256=digest(prior_bytes), observations_member=member,
        observations_sha256=digest(observations), observations_bytes=len(observations),
        input_binding_recorded_at_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
        input_binding_scope="Exact original observation bytes; no model, fit, RNG or scientific endpoint selection.")
    destination = directory / "MAIN_INPUT_ADMISSION.json"
    with destination.open("x") as stream:
        json.dump(record, stream, indent=2, allow_nan=False)
        stream.write("\n")
    return {"path": str(destination), "sha256": digest(destination.read_bytes()),
            "case_id": record["case_id"], "observations_sha256": record["observations_sha256"],
            "observations_bytes": record["observations_bytes"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case-directory", type=Path, required=True)
    parser.add_argument("--archive", type=Path, required=True)
    arguments = parser.parse_args()
    print(json.dumps(bind(arguments.case_directory, arguments.archive)), flush=True)


if __name__ == "__main__":
    main()
