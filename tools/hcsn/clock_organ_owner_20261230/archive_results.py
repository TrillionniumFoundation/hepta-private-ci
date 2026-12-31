"""Post-run byte archive; imports no model and performs no new core calls."""
from pathlib import Path
import argparse
import gzip
import hashlib
import io
import json
import tarfile


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def archive(source, destination):
    source, destination = Path(source).resolve(), Path(destination).resolve()
    result = json.loads((source/"QUALIFICATION.json").read_text())
    expected = {
        "DIRECT_REFERENCE.json": "1e7f3554b5f8405f96002aea74ac667e0d2dbc56329abbb1d5a95d21c75d9780",
        "DRIVER_CORE_WORK.jsonl": "9f6428b58077207e57b246367791b850ddcd90d45d53e195d3dd2feeadc55625",
        "PARTIAL_CHECKS.json": "ca548098607fa2f00413785f6755fd4310cbb5b3c4d179fd17545daabf2463a2",
        "PROCESS_RUNS.json": "a88cf2929f347209bb85185c732bc1314bff2455c98883c7d425fc7c8c8ab319",
        "QUALIFICATION.json": "bf70e86ae044723e1ee80fb3903d8c49cc6734bd9abb882b534eefe42ad189ea",
        "SOURCES_BEFORE.json": "01cf87883b2c03b6a6b4ae6a5a595eb088a2e5e444f384d283dcda9a743e6125",
        "alias.sqlite": "f0e7a9f528f5098417aa4b60fc6b5bfe32e891882caabf7fc902949f85ceceed",
        "continuous.sqlite": "cb38eb4b47cb2edc965f23560a48d8cfa4dc497b4e7b323bec6c5c6ef5627521",
        "corrupt.sqlite": "d5d91c5540eada3c8b5f336cff29995f3cc167f1aaebc74a496c63dfe626b022",
        "crash.sqlite": "2f8397145d1abea6ac1cce437c35c57336f4e3a5b91c63878c7a3a5f42f00886",
        "races.sqlite": "9196856d5cfd82b6a4e7297d0dd0ff7c9e54282a4f717ba6e15f3a1eaaa4cfc3",
        "segmented.sqlite": "598c49572d779a07a822a36b5bd1fefdcc16332ce07e7f8fd8ea71a6d846573b",
    }
    if sha((source/"QUALIFICATION.json").read_bytes()) != expected["QUALIFICATION.json"]:
        raise ValueError("this byte archive is pinned to the one published mechanical run")
    for process in result["processes"]:
        for stream in ("stdout", "stderr"):
            expected[process[stream+"_file"]] = process[stream+"_sha256"]
    originals, records, auxiliaries = {}, [], []
    for path in sorted(source.iterdir()):
        if not path.is_file() or path.is_symlink():
            raise ValueError("only original regular files may enter this archive")
        raw = path.read_bytes()
        if path.name not in expected:
            if not path.name.endswith((".sqlite-shm", ".sqlite-wal")):
                raise ValueError("unknown post-run file: "+path.name)
            if path.name.endswith("-wal") and raw:
                raise ValueError("nonempty WAL prevents standalone original-DB archival")
            auxiliaries.append(dict(path=path.name, bytes=len(raw), sha256=sha(raw),
                role="post-run read-only SQLite inspection auxiliary; not an original experiment file",
                archived=False, removed=False))
            continue
        if sha(raw) != expected[path.name]:
            raise ValueError("original evidence changed: "+path.name)
        originals[path.name] = raw
        records.append(dict(path=path.name, original_path=str(path), origin="qualification_directory",
            bytes=len(originals[path.name]), sha256=sha(originals[path.name]),
            role="intentional checksum-corruption fixture" if path.name == "corrupt.sqlite" else "original evidence"))
    if set(originals) != set(expected):
        raise ValueError("missing original evidence")
    original_file_count = len(originals)
    for suffix, name in (("execution.jsonl", "EXECUTION.jsonl"), ("stdout.log", "STDOUT.log"),
                         ("stderr.log", "STDERR.log")):
        path = source.parent/(source.name+"."+suffix)
        if name in originals:
            raise ValueError("wrapper name collides with an original result")
        raw = path.read_bytes()
        originals[name] = raw
        records.append(dict(path=name, original_path=str(path), origin="execution_wrapper",
                            bytes=len(raw), sha256=sha(raw), role="original evidence"))
    if original_file_count != 50 or len(originals) != 53:
        raise ValueError("this publication archive expects the observed 50+3 original files")
    destination.mkdir(parents=True, exist_ok=False)
    stream = io.BytesIO()
    with tarfile.open(fileobj=stream, mode="w", format=tarfile.USTAR_FORMAT) as archive_file:
        for name in sorted(originals):
            raw = originals[name]
            entry = tarfile.TarInfo(name)
            entry.size, entry.mode, entry.mtime = len(raw), 0o644, 0
            entry.uid, entry.gid, entry.uname, entry.gname = 0, 0, "", ""
            archive_file.addfile(entry, io.BytesIO(raw))
    packed = io.BytesIO()
    with gzip.GzipFile(filename="", mode="wb", fileobj=packed, mtime=0, compresslevel=9) as compressed:
        compressed.write(stream.getvalue())
    blob = packed.getvalue()
    with (destination/"RAW_EVIDENCE.tar.gz").open("xb") as output:
        output.write(blob)
    with tarfile.open(fileobj=io.BytesIO(gzip.decompress(blob)), mode="r:") as check:
        if sorted(check.getnames()) != sorted(originals):
            raise ValueError("archive members differ from original inventory")
        for item in check.getmembers():
            if check.extractfile(item).read() != originals[item.name]:
                raise ValueError("raw evidence bytes changed during archival")
    for name in ("QUALIFICATION.json", "EXECUTION.jsonl"):
        with (destination/name).open("xb") as output:
            output.write(originals[name])
    index = dict(schema="hepta.hcsn.clock-owner-byte-archive.v1",
        owner_protocol_commit=result["owner_protocol_commit"], source_directory=str(source),
        original_directory_files=original_file_count, original_wrapper_files=3,
        original_entries=len(originals), original_bytes=sum(len(raw) for raw in originals.values()),
        archive=dict(path="RAW_EVIDENCE.tar.gz", bytes=len(blob), sha256=sha(blob),
                     format="USTAR with zero time/uid/gid, gzip with zero time and no filename"),
        all_original_bytes_recovered_and_compared=True,
        direct_readable_copies=[dict(path=name, bytes=len(originals[name]), sha256=sha(originals[name]))
                               for name in ("QUALIFICATION.json", "EXECUTION.jsonl")],
        archive_script_sha256=sha(Path(__file__).read_bytes()), additional_model_forward_calls=0,
        post_run_inspection_auxiliaries_observed=auxiliaries,
        index_self_hash_excluded=True, files=sorted(records, key=lambda item: item["path"]))
    with (destination/"INDEX.json").open("x") as output:
        output.write(json.dumps(index, ensure_ascii=False, indent=2)+"\n")
    print(json.dumps(dict(destination=str(destination), original_entries=len(originals),
        original_bytes=index["original_bytes"], archive_bytes=len(blob),
        result_files=len(list(destination.iterdir())), result_bytes=sum(p.stat().st_size for p in destination.iterdir())), indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--destination", type=Path, required=True)
    args = parser.parse_args()
    archive(args.source, args.destination)
