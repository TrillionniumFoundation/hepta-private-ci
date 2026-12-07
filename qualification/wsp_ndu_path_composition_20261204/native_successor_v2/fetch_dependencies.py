"""Fetch only predeclared original-lock crate bytes into a task-local vendor.

No Cargo/global cache is changed. No dependency code is executed here. The
original checksum must match before any archive member is materialized.
"""
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import sys
import tarfile
import time
import urllib.request


def main():
    root = Path(sys.argv[1]).resolve()
    raw_plan = (root / "PLAN.json").read_bytes()
    assert hashlib.sha256(raw_plan).hexdigest() == sys.argv[2]
    plan = json.loads(raw_plan)
    assert hashlib.sha256(Path(__file__).read_bytes()).hexdigest() == plan["qualification_sources"]["fetch_dependencies.py"]["sha256"]
    start = time.perf_counter()
    result = {"schema": "hepta.ndu-qualification-exact-dependency-fetch.v1", "passed": False,
              "plan_sha256": sys.argv[2], "global_cache_modified": False,
              "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), "dependencies": []}
    vendor = root / "vendor"
    vendor.mkdir(exist_ok=False)
    (vendor / "archives").mkdir()
    try:
        for specification in plan["missing_exact_dependencies"]:
            name, version = specification["name"], specification["version"]
            prefix = name + "-" + version
            url = f"https://static.crates.io/crates/{name}/{prefix}.crate"
            assert url == specification["url"]
            remaining = plan["budgets"]["dependency_fetch_wall_seconds"] - (time.perf_counter() - start)
            assert remaining > 0
            with urllib.request.urlopen(url, timeout=min(20, remaining)) as response:
                data = response.read(2 * 1024 * 1024 + 1)
                final_url = response.geturl()
                assert final_url == url
            assert len(data) <= 2 * 1024 * 1024
            checksum = hashlib.sha256(data).hexdigest()
            assert checksum == specification["sha256"], name
            archive = vendor / "archives" / (prefix + ".crate")
            with archive.open("xb") as stream:
                stream.write(data)
            files = {}
            with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as tar:
                seen = set()
                for member in tar:
                    path = PurePosixPath(member.name)
                    assert not path.is_absolute() and ".." not in path.parts
                    assert path.parts[0] == prefix and member.name not in seen
                    seen.add(member.name)
                    if member.isdir():
                        continue
                    assert member.isfile() and not member.issym() and not member.islnk()
                    content = tar.extractfile(member).read()
                    assert len(content) == member.size
                    dest = vendor / path
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    with dest.open("xb") as stream:
                        stream.write(content)
                    files[member.name] = {"bytes": len(content), "sha256": hashlib.sha256(content).hexdigest()}
            result["dependencies"].append({**specification, "bytes": len(data), "files": files,
                                             "archive_path": str(archive.relative_to(root))})
        result["passed"] = True
    except BaseException as error:
        result["error"] = f"{type(error).__name__}: {error}"
        raise
    finally:
        result["wall_seconds"] = time.perf_counter() - start
        with (root / "DEPENDENCY_RECEIPT.json").open("x") as stream:
            json.dump(result, stream, indent=2, sort_keys=True); stream.write("\n")
        print(json.dumps({k: v for k, v in result.items() if k != "dependencies"}))


if __name__ == "__main__":
    main()
