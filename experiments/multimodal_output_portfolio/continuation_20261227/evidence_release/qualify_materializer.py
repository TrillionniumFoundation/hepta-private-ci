"""Offline boundary checks for complete-file evidence restoration."""

import copy
import hashlib
import io
import json
from pathlib import Path
import tempfile

import fetch_evidence_assets as materializer


DATA = bytes(range(256)) * 47


class Response(io.BytesIO):
    status = 200

    def geturl(self):
        return "https://release-assets.githubusercontent.com/qualification-fixture"


def fixture():
    tag, name = "synthetic-qualification-only", "fixture.bin"
    return {"schema": "hepta.ndu.complete-evidence-release.v1",
            "repository": materializer.REPOSITORY, "release_id": 1,
            "release_published": True, "tag": tag,
            "assets": [{"name": name, "asset_id": 2, "bytes": len(DATA),
                        "sha256": hashlib.sha256(DATA).hexdigest(),
                        "browser_download_url": "https://github.com/" + materializer.REPOSITORY +
                            "/releases/download/" + tag + "/" + name,
                        "full_download_readback_verified": True,
                        "restore_path": materializer.PREFIX + "qualification/fixture.bin"}]}


def rejected(function):
    try:
        function()
    except (ValueError, OSError) as error:
        return {"exception": type(error).__name__, "message": str(error)}
    raise AssertionError("An invalid or incomplete restore was accepted")


def main():
    result = {"schema": "hepta.ndu.evidence-materializer-qualification.v1",
              "all_inputs_synthetic": True, "actual_network_downloads": 0, "checks": []}
    good = fixture()
    asset = materializer.validate_manifest(good)[0]
    with tempfile.TemporaryDirectory(prefix="ndu-materializer-", dir="/home/agent") as temporary:
        root = Path(temporary)
        calls = []

        def opener(request, timeout):
            calls.append({"url": request.full_url, "timeout": timeout})
            return Response(DATA)

        first = materializer.fetch_one(asset, root / "success", opener=opener)
        path = Path(first["path"])
        assert path.read_bytes() == DATA and first["status"] == "downloaded_complete_file_verified"
        again = materializer.fetch_one(asset, root / "success", opener=opener)
        assert len(calls) == 1 and again["status"] == "existing_complete_file_verified"
        result["checks"].append({"name": "complete_bytes_and_matching_existing_file", "passed": True})
        path.write_bytes(b"previous user's different evidence")
        failure = rejected(lambda: materializer.fetch_one(asset, root / "success", opener=opener))
        assert path.read_bytes() == b"previous user's different evidence" and len(calls) == 1
        result["checks"].append({"name": "mismatched_existing_file_preserved", "passed": True, **failure})
        for name, payload in (("truncated", DATA[:-1]), ("overlong", DATA + b"x"),
                              ("same_length_wrong_content", b"x" * len(DATA))):
            folder = root / name
            failure = rejected(lambda folder=folder, payload=payload: materializer.fetch_one(
                asset, folder, opener=lambda request, timeout: Response(payload)))
            assert not (folder / asset["restore_path"]).exists()
            assert not list(folder.rglob("*.partial"))
            result["checks"].append({"name": name + "_not_adopted", "passed": True, **failure})
        outside = root / "outside"
        outside.mkdir()
        symlink_root = root / "symlink_root"
        symlink_root.symlink_to(outside, target_is_directory=True)
        rejected(lambda: materializer.fetch_one(asset, symlink_root, opener=opener))
        nested = root / "nested"
        nested.mkdir()
        (nested / "experiments").symlink_to(outside, target_is_directory=True)
        rejected(lambda: materializer.fetch_one(asset, nested, opener=opener))
        assert not list(outside.iterdir())
        result["checks"].append({"name": "symlink_roots_and_parent_paths_rejected", "passed": True})
        class BadHost(Response):
            def geturl(self):
                return "https://example.invalid/fixture"
        rejected(lambda: materializer.fetch_one(asset, root / "bad_host",
                     opener=lambda request, timeout: BadHost(DATA)))
        assert not (root / "bad_host" / asset["restore_path"]).exists()
        result["checks"].append({"name": "unexpected_redirect_not_adopted", "passed": True})
        race_root = root / "race"
        race_path = materializer.destination(race_root, asset["restore_path"])
        def raced_opener(request, timeout):
            race_path.write_bytes(b"concurrent file")
            return Response(DATA)
        rejected(lambda: materializer.fetch_one(asset, race_root, opener=raced_opener))
        assert race_path.read_bytes() == b"concurrent file"
        result["checks"].append({"name": "concurrent_destination_preserved", "passed": True})
    mutations = [
        ("unpublished", lambda m: m.update(release_published=False)),
        ("wrong_repository", lambda m: m.update(repository="other/repository")),
        ("wrong_asset_url", lambda m: m["assets"][0].update(browser_download_url="https://example.invalid/x")),
        ("no_completed_readback", lambda m: m["assets"][0].update(full_download_readback_verified=False)),
        ("above_size_limit", lambda m: m["assets"][0].update(bytes=materializer.MAX_ASSET_BYTES + 1)),
        ("boolean_size", lambda m: m["assets"][0].update(bytes=True)),
        ("invalid_digest", lambda m: m["assets"][0].update(sha256="unknown")),
        ("duplicate", lambda m: m["assets"].append(copy.deepcopy(m["assets"][0]))),
    ]
    for name, mutate in mutations:
        changed = copy.deepcopy(good)
        mutate(changed)
        failure = rejected(lambda: materializer.validate_manifest(changed))
        result["checks"].append({"name": name + "_manifest_rejected", "passed": True, **failure})
    for relative in ("../elsewhere.bin", materializer.PREFIX + "../../escape.bin",
                     materializer.PREFIX + ".git/config", materializer.PREFIX + "a//b",
                     materializer.PREFIX + "a\\b", "/tmp/file"):
        rejected(lambda relative=relative: materializer.check_relative(relative))
    result["checks"].append({"name": "six_noncanonical_paths_rejected", "passed": True})
    result["passed"] = all(check["passed"] for check in result["checks"])
    result["source_sha256"] = {name: materializer.file_digest(Path(__file__).parent / name)
                                 for name in ("fetch_evidence_assets.py", "qualify_materializer.py")}
    destination = Path(__file__).with_name("MATERIALIZER_QUALIFICATION.json")
    destination.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"passed": result["passed"], "groups": len(result["checks"]),
                      "source_sha256": result["source_sha256"]}, sort_keys=True))


if __name__ == "__main__":
    main()
