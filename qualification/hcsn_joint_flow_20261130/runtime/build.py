"""Build a reproducible pure-Python wheel offline using only the standard library."""
import argparse
import base64
import csv
import hashlib
import io
import json
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parent
NAME = "hepta_continuous_spiking"
VERSION = "0.1.0"
DIST_INFO = f"{NAME}-{VERSION}.dist-info"
WHEEL = f"{NAME}-{VERSION}-py3-none-any.whl"
META = f"""Metadata-Version: 2.4
Name: hepta-continuous-spiking
Version: {VERSION}
Summary: Finite-volume continuous spiking research network with a common-wall American put
License-Expression: Apache-2.0
License-File: LICENSE
License-File: NOTICE
Requires-Python: >=3.10
Requires-Dist: torch>=2.6
Requires-Dist: numpy
Requires-Dist: scipy
"""


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def verify_sources(repo=None):
    provenance = json.loads((ROOT / "upstream.json").read_bytes())
    for item in provenance["files"].values():
        if sha256((ROOT / item["local"]).read_bytes()) != item["local_sha256"]:
            raise ValueError(f"Pinned local source changed: {item['local']}")
    if repo is None:
        return
    archive = repo / provenance["archive"]
    vendor = repo / provenance["vendor_manifest"]
    if sha256(archive.read_bytes()) != provenance["archive_sha256"] or (
            sha256(vendor.read_bytes()) != provenance["vendor_manifest_sha256"]):
        raise ValueError("Upstream zip or source manifest changed")
    upstream = json.loads(vendor.read_bytes())
    with zipfile.ZipFile(archive) as zf:
        for name, item in provenance["files"].items():
            original = zf.read(name)
            git_blob = hashlib.sha1(b"blob " + str(len(original)).encode() + b"\0" + original).hexdigest()
            if (sha256(original) != item["sha256"] or git_blob != item["git_blob"]
                    or any(upstream[name][key] != item[key] for key in upstream[name])):
                raise ValueError(f"Original pin failed: {name}")
            local = (ROOT / item["local"]).read_text()
            # Verify the complete permitted diff, independently of the two digests.
            allowed = original.decode()
            for absolute, relative in (("hepta_spiking.network", ".network"),
                                       ("hepta_spiking.pricing", ".pricing"),
                                       ("torch_fv", ".torch_fv"), ("put_pricing", ".put_pricing")):
                allowed = allowed.replace(f"from {absolute} import", f"from {relative} import")
            if allowed != original.decode():
                allowed = "# Relative package imports adapted for redistribution.\n" + allowed
            if local != allowed:
                raise ValueError(f"Unexpected upstream diff in {name}")


def build(output, repo=None):
    verify_sources(repo)
    sources = ROOT / "src"
    files = {p.relative_to(sources).as_posix(): p.read_bytes() for p in (sources / NAME).glob("*.py")}
    for license_name in ("LICENSE", "NOTICE"):
        files[f"{DIST_INFO}/licenses/{license_name}"] = (ROOT / license_name).read_bytes()
    files[f"{DIST_INFO}/METADATA"] = META.encode()
    files[f"{DIST_INFO}/WHEEL"] = (b"Wheel-Version: 1.0\nGenerator: hepta-offline-build\n"
                                  b"Root-Is-Purelib: true\nTag: py3-none-any\n")
    files[f"{DIST_INFO}/upstream.json"] = (ROOT / "upstream.json").read_bytes()
    record = io.StringIO(newline="")
    writer = csv.writer(record, lineterminator="\n")
    for name, data in sorted(files.items()):
        digest = base64.urlsafe_b64encode(hashlib.sha256(data).digest()).decode().rstrip("=")
        writer.writerow((name, "sha256=" + digest, len(data)))
    record_name = f"{DIST_INFO}/RECORD"
    writer.writerow((record_name, "", ""))
    files[record_name] = record.getvalue().encode()
    output.mkdir(parents=True, exist_ok=True)
    target = output / WHEEL
    # ZIP_STORED and fixed metadata give identical bytes across zlib builds and time zones.
    with zipfile.ZipFile(target, "w", compression=zipfile.ZIP_STORED) as zf:
        for name, data in sorted(files.items()):
            info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            zf.writestr(info, data)
    return target


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "dist")
    parser.add_argument("--verify-upstream", type=Path, metavar="REPO_ROOT")
    args = parser.parse_args()
    built = build(args.out, args.verify_upstream)
    print(built.name, sha256(built.read_bytes()))
