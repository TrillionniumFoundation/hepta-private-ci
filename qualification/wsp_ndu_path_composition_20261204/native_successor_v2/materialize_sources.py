"""Extract only manifest-pinned original sources, never overwrite changed files."""
import hashlib
import json
from pathlib import Path, PurePosixPath
import sys
import zipfile


def main():
    root = Path(sys.argv[1]).resolve()
    plan = json.loads((root / "PLAN.json").read_bytes())
    archive = root / "ORIGINAL_SOURCE.zip"
    raw = archive.read_bytes()
    pin = plan["qualification_sources"]["ORIGINAL_SOURCE.zip"]
    assert len(raw) == pin["bytes"] and hashlib.sha256(raw).hexdigest() == pin["sha256"]
    manifest_raw = (root / "SOURCE_MANIFEST.json").read_bytes()
    assert hashlib.sha256(manifest_raw).hexdigest() == plan["qualification_sources"]["SOURCE_MANIFEST.json"]["sha256"]
    expected = json.loads(manifest_raw)["original_sources"]
    with zipfile.ZipFile(archive) as z:
        assert len(z.namelist()) == len(set(z.namelist()))
        assert set(z.namelist()) == set(expected)
        for name in sorted(expected):
            rel = PurePosixPath(name)
            assert not rel.is_absolute() and ".." not in rel.parts
            data = z.read(name)
            assert len(data) == expected[name]["bytes"]
            assert hashlib.sha256(data).hexdigest() == expected[name]["sha256"]
            target = root / name
            if target.exists():
                assert target.is_file() and not target.is_symlink() and target.read_bytes() == data
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                with target.open("xb") as stream:
                    stream.write(data)
    print(json.dumps({"original_sources_materialized": len(expected), "all_bytes_verified": True}))


if __name__ == "__main__":
    main()
