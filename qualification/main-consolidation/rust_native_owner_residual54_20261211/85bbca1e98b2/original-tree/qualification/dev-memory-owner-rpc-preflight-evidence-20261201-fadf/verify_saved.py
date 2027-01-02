"""Recheck the four original failed preflight archives and lossless containers."""

import argparse
import gzip
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import stat
import zipfile


def require(value, message):
    if not value:
        raise ValueError(message)


def identity(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest(),
                git_blob=hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest())


def parse(raw):
    def pairs(rows):
        result = {}
        for key, value in rows:
            require(key not in result, "duplicate JSON key")
            result[key] = value
        return result
    return json.loads(raw, object_pairs_hook=pairs,
                      parse_constant=lambda value: (_ for _ in ()).throw(ValueError("nonfinite JSON")))


def verify(root):
    provenance = parse((root / "PROVENANCE.json").read_bytes())
    artifacts = provenance["artifacts"]
    require([r["artifact"] for r in artifacts] == [15506667703, 15509445660, 15509897339, 15508503842],
            "fixed artifact denominator")
    containers = parse((root / "CONTAINERS.json").read_bytes())
    require(len(containers["files"]) == 11, "original container denominator")
    originals = {}
    for row in containers["files"]:
        path = PurePosixPath(row["path"])
        require(len(path.parts) == 1 and path.suffix == ".gz", "container path")
        raw = (root / path).read_bytes()
        require(identity(raw) == row["gzip"], "gzip bytes")
        unpacked = gzip.decompress(raw)
        require(identity(unpacked) == row["raw"], "lossless original container")
        originals[row["path"][:-3]] = unpacked
    reports = []
    for row in artifacts:
        path = PurePosixPath(row["path"])
        require(path.parts == ("epoch" + str(row["epoch"]), str(row["artifact"])), "artifact path")
        raw = (root / path / "ORIGINAL.zip").read_bytes()
        require(identity(raw) == row["archive"], "original archive bytes")
        archive = zipfile.ZipFile(io.BytesIO(raw))
        infos = archive.infolist()
        require(len(infos) == 174 and sum(i.file_size for i in infos) <= 32 * 1024 * 1024, "archive bounds")
        files = {}
        for item in infos:
            name, p = item.filename, PurePosixPath(item.filename)
            require(name not in files and not item.is_dir() and not p.is_absolute()
                    and ".." not in p.parts and p.as_posix() == name and "\\" not in name
                    and not item.flag_bits & 1 and not stat.S_ISLNK(item.external_attr >> 16), "archive path")
            files[name] = archive.read(item)
        prefix = "dev-memory-owner-rpc-native/"
        require(all(n.startswith(prefix) or n == "owner-tmp-controls.log" for n in files), "archive scope")
        inner = {n[len(prefix):]: value for n, value in files.items() if n.startswith(prefix)}
        manifest = parse(inner["MANIFEST.json"])
        require(len(manifest) == 172 and set(manifest) == set(inner) - {"MANIFEST.json"}, "manifest denominator")
        for name, pin in manifest.items():
            require(len(inner[name]) == pin["bytes"] and identity(inner[name])["sha256"] == pin["sha256"],
                    "manifest identity")
        source = parse(inner["SOURCE.json"])
        git = parse(originals["EPOCH" + str(row["epoch"]) + "_SOURCE_GIT_INPUT.json"])
        require(source["commit"] == git["source_commit"] == row["source_commit"]
                and source["tree"] == git["source_tree"] == row["source_tree"]
                and git["git_tree_entries"] == 12732 and git["truncated"] is False, "exact source input")
        require(len(git["files"]) == 159 and set(git["files"]) == set(source["files"])
                == {n[len("SOURCE_BEFORE/"):] for n in inner if n.startswith("SOURCE_BEFORE/")}, "selected sources")
        compared = []
        for name, pin in sorted(git["files"].items()):
            actual = identity(inner["SOURCE_BEFORE/" + name])
            require(pin["mode"] in ["100644", "100755"] and actual["git_blob"] == pin["git_blob"]
                    and actual["bytes"] == pin["bytes"] and source["files"][name] == actual["sha256"],
                    "actual Git source byte comparison")
            compared.append(dict(path=name, mode=pin["mode"], **actual))
        execution = parse(inner["EXECUTION.json"])
        require(execution["status"] == "incomplete" and len(execution["commands"]) == 1
                and execution["commands"][0]["name"] == "preflight-format"
                and execution["commands"][0]["exit_code"] == 1, "original failure boundary")
        require(execution["commands"][0]["argv"] == ["just", "fmt", "--check", "--base",
                "a468dec1a7b91e39c82b82f989c292853ce87294"], "unchanged formatter gate")
        log = inner["logs/preflight-format.log"]
        require((b"dotslash" in log if row["epoch"] == 1
                 else b"codex-rs/hepta-agentd/BUILD.bazel # reformat" in log), "original failure cause")
        require(inner["FINAL_DIFF.patch"] == b"" and inner["INDEX_DIFF.patch"] == b""
                and parse(inner["CHANGED_PATHS.json"]) == [], "unchanged original source")
        require(not any(n in inner for n in ["QUALIFICATION.json", "ORIGINAL.junit.xml",
                                            "CROSS_UID_RESULT.json"]), "later gates did not execute")
        temp = parse(inner["TEMP_ROOT.json"])
        require(temp["cleaned"] is True and temp["root_exists"] is False and temp["cleanup_error"] is None,
                "owned temporary root cleanup")
        packed = (root / path / "READBACK.json.gz").read_bytes()
        require(identity(packed) == row["readback_gzip"], "original readback container")
        report_raw = gzip.decompress(packed)
        require(identity(report_raw) == row["readback_raw"], "original readback bytes")
        report = parse(report_raw)
        require(report["source_files"] == compared and report["source_count"] == 159
                and report["original_zip"] == row["archive"] and report["command"] == execution["commands"][0]
                and report["native_tests_executed"] == 0 and report["cross_uid_parent_executed"] == 0,
                "original independent readback")
        reports.append(dict(artifact=row["artifact"], manifest_files=172, selected_sources=159,
                            qualification="failed at format preflight", native_tests=0))
    return dict(status="passed", interpretation="Original failures verified, no qualification upgrade",
                artifacts=reports, containers_verified=11, original_archives_executed=False,
                native_or_model_execution=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = verify(args.root)
    with args.output.open("x") as stream:
        json.dump(result, stream, indent=2, sort_keys=True)
        stream.write("\n")
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
