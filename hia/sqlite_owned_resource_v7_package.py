"""Admit a complete source-built v7 package for the explicit Cargo feature.

The static archive has a private SQLite implementation. It is copied into the
Cargo output directory after source, build and archive readback; production
transaction/lifetime qualification remains a separate requirement.
"""
import argparse
import hashlib
from pathlib import Path
import stat
import sys
import tempfile
import zipfile

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import sqlite_owned_resource_v7_producer as P

SCHEMA = "codex.hia.sqlite-owned-resource-cargo-admission.v7"


def same_content(left, right):
    return all(left[key] == right[key] for key in ("bytes", "sha256"))


class Admission:
    def __init__(self, package):
        self.package = package
        self.inputs = {}

    def read(self, path, expected=None):
        row = P.regular(path)
        if expected is not None:
            P.require(row == expected, "source role changed before package input capture")
        P.require(self.inputs.setdefault(str(path), row) == row, "package input changed during admission")
        return P.bound_read(path, row)

    def decode(self, path):
        return P.preparation.decode(self.read(path))

    def unchanged(self):
        for path, row in self.inputs.items():
            P.require(P.regular(Path(path)) == row, "package input changed after admission")

    def relocated(self, row, origin):
        P.require(type(row) is dict and set(row) == {"path", "bytes", "sha256", "mode"},
                  "invalid package file identity")
        original = Path(row["path"])
        P.require(original.is_absolute() and original.is_relative_to(origin), "package identity escapes its original root")
        relative = original.relative_to(origin).as_posix()
        P.relative(relative)
        path = self.package / relative
        observed = P.regular(path)
        P.require(all(observed[key] == row[key] for key in ("bytes", "sha256", "mode")),
                  "relocated package file differs: " + relative)
        self.read(path, observed)
        return path

    def seal(self, row, origin):
        seal_path = self.relocated(row, origin)
        value = self.decode(seal_path)
        P.require(set(value) == {"archive", "members", "all_bytes_modes_read_back"}
                  and value["all_bytes_modes_read_back"] is True, "incomplete package seal")
        archive_path = self.relocated(value["archive"], origin)
        rows = value["members"]
        P.require(type(rows) is list and rows, "empty package evidence")
        expected = {}
        for member in rows:
            P.require(type(member) is dict and set(member) == {"member", "path", "bytes", "sha256", "mode"},
                      "unexpected sealed member fields")
            name = member["member"]
            P.relative(name)
            P.require(name not in expected and Path(member["path"]) == origin / name,
                      "duplicate or misbound sealed member")
            expected[name] = member
            self.relocated({key: value for key, value in member.items() if key != "member"}, origin)
        with zipfile.ZipFile(archive_path) as archive:
            P.require(len(archive.infolist()) == len(expected) and set(archive.namelist()) == set(expected),
                      "package archive member set differs")
            for name, member in expected.items():
                info = archive.getinfo(name)
                data = archive.read(info)
                P.require(stat.S_ISREG(info.external_attr >> 16)
                          and stat.S_IMODE(info.external_attr >> 16) == member["mode"]
                          and len(data) == member["bytes"]
                          and hashlib.sha256(data).hexdigest() == member["sha256"],
                          "package archive member bytes or mode differ")
        self.unchanged()
        return value


def admit(package, repository, output, target):
    P.require(repository == Path(__file__).resolve().parent.parent,
              "Cargo repository differs from the executing admission source")
    P.require(target == "x86_64-unknown-linux-gnu" and sys.platform == "linux",
              "v7 static resource package currently requires the qualified GNU target")
    for path in (package, repository, output):
        P.require(path.is_absolute() and path.is_dir() and path.resolve(strict=True) == path,
                  "package, repository and Cargo output must be canonical directories")
    P.require(not output.is_relative_to(package) and not output.is_relative_to(repository / "hia"),
              "Cargo admission output overlaps source or package")
    run = Admission(package)
    build = run.decode(package / "build.json")
    P.require(build.get("schema") == "codex.hia.sqlite-owned-resource-build.v7"
              and build.get("status") == "built" and build.get("all_inputs_unchanged") is True,
              "v7 package did not complete its source build")
    P.require(build.get("old_v6_identity_supplied") is False, "v7 package cannot supply a v6 identity")
    origin = Path(build["library"]["path"]).parent.parent
    P.require(Path(build["library"]["path"]) == origin / "native/libhepta_sqlite_owned_v7.so",
              "unexpected original v7 library layout")
    completion = run.seal(build["completion_seal"], origin)
    pretest = run.seal(build["pretest_seal"], origin)
    completed = run.decode(package / "completed-build-observation.json")
    P.require({key: value for key, value in build.items() if key != "completion_seal"} == completed,
              "final build report differs from its sealed completion observation")
    for row in build["commands"]:
        P.require(row.get("returncode") == 0 and row.get("timed_out") is False,
                  "v7 source package contains a failed or timed out build command")
        run.relocated(row["stdout"], origin)
        run.relocated(row["stderr"], origin)
    hia = repository / "hia"
    current_contract_path = hia / "sqlite_owned_resource_v7.package_contract.json"
    contract = run.decode(current_contract_path)
    P.require(contract["schema"] == P.CONTRACT_SCHEMA and contract["target"] == target,
              "current v7 contract differs")
    P.require(run.read(package / "package-contract.json") == run.read(current_contract_path),
              "package was built for a different current contract")
    P.require(run.read(package / "Cargo.lock") == run.read(repository / "codex-rs/Cargo.lock"),
              "package Cargo dependency lock differs from the current consumer")
    P.admit_sqlite_lock(package / "Cargo.lock", contract["sqlite"])
    for name in ("toolchain.json", "native_producer_budget.S", "cargo_sqlite_owned_resource_v7.rs"):
        P.require(run.read(package / "build-drivers" / name) == run.read(hia / name),
                  "package build support differs from current consumer: " + name)
    current_python = {path.name for path in hia.glob("*.py")}
    packaged_python = {path.name for path in (package / "build-drivers").glob("*.py")}
    P.require(current_python == packaged_python, "current Python build input inventory differs")
    for name in sorted(current_python):
        P.require(run.read(package / "build-drivers" / name) == run.read(hia / name),
                  "current producer or admission source differs: " + name)
    current_root = hia / "sqlite_owned_resource_v7"
    current, current_rows, current_id = P.admit_sources(current_root, current_root / "source-manifest.json")
    retained, retained_rows, retained_id = P.admit_sources(package / "source", package / "source-manifest.json")
    P.require(current == retained and same_content(current_id, retained_id),
              "package resource source roles differ from current product sources")
    for name in current_rows:
        P.require(same_content(current_rows[name], retained_rows[name]), "current resource source differs")
        run.read(current_root / name, current_rows[name])
        run.read(package / "source" / name, retained_rows[name])
    run.read(current_root / "source-manifest.json", current_id)
    run.read(package / "source-manifest.json", retained_id)
    lock = run.decode(hia / "toolchain.json")
    P.require(build["compiler_pin"]["revision"] == contract["compiler_revision"] == lock["revision"],
              "source compiler revision differs")
    P.require(build["sqlite"]["flags"] == contract["sqlite"]["compile_flags"]
              and build["actual_abi"] == {"values": contract["hia"]["abi_probe"],
                  "sqlite_version": contract["sqlite"]["runtime_version"]}, "shared reference ABI differs")
    static = build["cargo_static"]
    P.require(static["public_exports"] == current["public_exports"]
              and static["actual_abi"] == build["actual_abi"]
              and static["system_libraries"] == ["pthread", "dl", "m"],
              "static package ABI, exports or external libraries differ")
    archive = run.relocated(static["archive"], origin)
    P.require(archive == package / "native/libhepta_sqlite_owned_v7.a", "unexpected static archive name")
    P.require(run.read(archive).startswith(b"!<arch>\n"), "expected a normal static archive")
    run.relocated(static["member"], origin)
    run.relocated(static["runtime_probe"], origin)
    for seal in (pretest, completion):
        members = {row["member"] for row in seal["members"]}
        P.require({"native/libhepta_sqlite_owned_v7.a", "native/sqlite-owned-resource-v7.o",
                   "native/cargo-abi-probe"} <= members, "static closure was not sealed")
    run.unchanged()
    destination = Path(tempfile.mkdtemp(prefix="sqlite-v7-", dir=output))
    copy = destination / archive.name
    P.retain(archive, copy, run.inputs[str(archive)])
    copied = P.regular(copy)
    P.require(all(copied[key] == static["archive"][key] for key in ("bytes", "sha256", "mode")),
              "Cargo archive copy differs")
    receipt = {"schema": SCHEMA, "target": target, "package": str(package),
               "source_manifest": current_id, "archive": copied,
               "input_count": len(run.inputs), "input_identities": run.inputs,
               "whole_product_writer_qualified": False}
    P.save(destination / "cargo-binding.json", receipt)
    run.unchanged()
    P.require(P.regular(copy) == copied, "Cargo archive changed after admission")
    return destination, copied["sha256"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("package", "repository", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--target", required=True)
    args = parser.parse_args()
    destination, digest = admit(args.package, args.repository, args.output, args.target)
    P.require("\n" not in str(destination) and "\r" not in str(destination), "invalid Cargo output spelling")
    print(SCHEMA)
    print(destination)
    print(digest)


if __name__ == "__main__":
    main()
