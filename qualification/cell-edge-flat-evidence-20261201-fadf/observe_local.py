"""Read the fixed original ZIPs using retained actual GitHub API responses."""

import argparse
import base64
import gzip
import importlib.util
import json
from pathlib import Path
import shutil

root = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("owned_reader", root / "read_artifact.py")
reader = importlib.util.module_from_spec(spec)
spec.loader.exec_module(reader)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    out = parser.parse_args().output.resolve()
    reader.require(not out.is_relative_to(root), "output must be outside immutable input")
    out.mkdir(parents=True, exist_ok=False)
    source = {
        name: reader.identity((root / name).read_bytes())
        for name in ("read_artifact.py", "observe_local.py")
    }
    reader.save(out / "READER_SOURCE.json", source)
    for name in source:
        shutil.copyfile(root / name, out / name)
    try:
        cache = (root / "GIT_API_READS.json.gz").read_bytes()
        reader.require(reader.identity(cache) == {
            "bytes": 1076650,
            "sha256": "e202801a57a4339407c50a9433eb632c3c70728c63e02ffd2628914e7f2e7da8",
        }, "retained Git API archive differs")
        records_bytes = gzip.decompress(cache)
        records = json.loads(records_bytes)

        def cached_api(path):
            if path in records["git"]:
                return records["git"][path]
            actual = records["published"][path]
            reader.require(actual["encoding"] == "utf-8", "decoded Git source encoding")
            return dict(sha=actual["sha"], encoding="base64",
                        content=base64.b64encode(actual["content"].encode()).decode())

        reader.api_json = cached_api
        summary = {}
        for case, pin in reader.CASES.items():
            output = out / case
            output.mkdir(exist_ok=False)
            raw = (root / (case.upper() + "_ORIGINAL.zip")).read_bytes()
            reader.require(reader.identity(raw) == dict(bytes=pin["size"], sha256=pin["sha256"]),
                           "original ZIP identity differs")
            result = reader.inspect(case, pin, raw, output)
            result["local_reader_sources"] = source
            result["actual_retained_git_api_identity"] = reader.identity(records_bytes)
            reader.save(output / "READBACK.json", result)
            summary[case] = dict(status=result["status"], original=result["original"],
                members=result["archive_members"], manifest=result["manifest_entries"],
                git_source_files=len(result["verified_git_sources"]),
                archive_contents_executed=False, native_tests_executed=False, model_executions=0)
        reader.save(out / "SUMMARY.json", summary)
        print(json.dumps(summary, sort_keys=True))
    except BaseException as error:
        reader.save(out / "READ_FAILURE.json", dict(type=type(error).__name__, message=str(error),
                    archive_contents_executed=False, native_tests_executed=False, model_executions=0))
        raise
    finally:
        reader.save(out / "MANIFEST.json", {p.relative_to(out).as_posix(): reader.identity(p.read_bytes())
                    for p in sorted(out.rglob("*")) if p.is_file()})


if __name__ == "__main__":
    main()
