"""Recheck retained readonly input/environment/staging evidence; no host access."""
import argparse
import base64
import csv
import gzip
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import re


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def load(path):
    return json.loads(path.read_bytes())


def tool_json(result):
    if result.get("isError"):
        raise ValueError("A failed tool result cannot establish a file identity")
    texts = [value["text"] for value in result["content"] if value["type"] == "text"]
    if len(texts) != 1:
        raise ValueError("Expected one complete original tool payload")
    return json.loads(texts[0])


def verify(private, public):
    admission = load(public/"evidence/current_admission.json")
    counter = 0

    def need(condition, label):
        nonlocal counter
        counter += 1
        if not condition:
            raise ValueError(label)

    natural = load(public/"NATURAL_INPUTS.json")
    wanted = {row["id"]: row for row in natural["inputs"]}
    observed = load(private/"P16_current_cache_info.original.json")
    cache_receipt = load(public/"evidence/current_cache_sha256.json")
    need(sha((private/"P16_current_cache_info.original.json").read_bytes()) ==
         cache_receipt["private_original_envelope_sha256"], "Original cache observation bytes")
    need(len(observed) == len(wanted) == 16, "All sixteen unique media")
    for row in observed:
        expected = wanted[row["expected"]["id"].split("/")[1]]
        current = tool_json(row["tool_result"])
        need(current["sha256"] == expected["sha256"] and current["size"] == expected["bytes"],
             "Current full media SHA256 and size")
    need(sum(row["bytes"] for row in wanted.values()) == 1956384776, "Full media byte total")
    index_raw = (private/"assembly_input_identities.original.json").read_bytes()
    need(sha(index_raw) == admission["metadata_graph"]["fixed_P4_input_index_sha256"], "Fixed original P4 index")
    index = json.loads(index_raw)
    metadata = {index["metadata_roots"][row[0]]+"/"+row[1]: (row[2], row[3]) for row in index["metadata"]}
    compressed = (private/"graph_current_full_readback.json.gz").read_bytes()
    need(sha(compressed) == admission["metadata_graph"]["compressed_private_original_readback_sha256"],
         "Complete retained graph observation archive")
    graph = json.loads(gzip.decompress(compressed))
    received = {}
    for row in graph["small_files"]:
        raw = row["text"].encode()
        need(len(raw) == row["size"] and sha(raw) == row["sha256"], "Complete received metadata body")
        need(row["path"] not in received, "Unique metadata read")
        received[row["path"]] = (len(raw), sha(raw))
    for row in graph["large_file_info"]:
        current = row["observed"]
        need(current["path"] not in received, "Unique large metadata file")
        received[current["path"]] = (current["size"], current["sha256"])
    need(received == metadata and len(received) == 445, "All actual metadata identities equal fixed graph")
    need(sum(x[0] for x in received.values()) == 5728332, "Metadata complete byte total")
    package_meta = load(private/"package_METADATA.original.json")["files"]
    wheels = load(private/"package_WHEEL.original.json")
    versions = {}
    for row in package_meta+wheels:
        raw = row["text"].encode()
        need(len(raw) == row["size"] and sha(raw) == row["sha256"], "Complete installed metadata/WHEEL")
    for row in package_meta:
        name = re.search(r"^Name:\s*(.+)$", row["text"], re.MULTILINE)[1].strip().lower()
        name = re.sub(r"[-_.]+", "-", name)
        version = re.search(r"^Version:\s*(.+)$", row["text"], re.MULTILINE)[1].strip()
        need(name not in versions, "Unique installed distribution")
        versions[name] = version
    need(len(package_meta) == len(wheels) == len(versions) == 39 and
         versions == admission["environment"]["packages"] == load(public/"DEPENDENCIES.json")["packages"],
         "All thirty-nine actual versions equal the frozen lock")
    records = {}
    for row in load(private/"package_RECORD_small.original.json"):
        raw = row["text"].encode()
        need(len(raw) == row["size"] and sha(raw) == row["sha256"], "Complete small installed RECORD")
        records[row["path"].split("/site-packages/")[1]] = raw
    for path in sorted(private.glob("*_RECORD_chunks.original.json")):
        file = load(path)
        raw = b""
        for chunk in sorted(file["chunks"], key=lambda value: value["request"]["offset"]):
            observed = chunk["response"]
            piece = base64.b64decode(observed["data_base64"], validate=True)
            need(observed["offset"] == len(raw) and observed["version"] == file["pin"]["version"]
                 and observed["size"] == file["pin"]["size"] and sha(piece) == observed["chunk_sha256"]
                 and observed["next_offset"] == len(raw)+len(piece), "Continuous version-pinned RECORD chunk")
            raw += piece
        need(observed["eof"] and len(raw) == file["pin"]["size"] and sha(raw) == file["pin"]["sha256"],
             "Complete full installed RECORD SHA256")
        records[file["pin"]["name"]] = raw
    compressed = (private/"all39_RECORD.original.json.gz").read_bytes()
    need(sha(compressed) == admission["environment"]["all39_RECORD_compressed_private_original_sha256"],
         "Retained all-RECORD archive identity")
    need({name: value.decode() for name, value in records.items()} == json.loads(gzip.decompress(compressed))
         and len(records) == 39, "Reconstructed RECORD files equal retained full archive")
    native, row_count = {}, 0
    for name, raw in records.items():
        rows = list(csv.reader(io.StringIO(raw.decode())))
        row_count += len(rows)
        if name.startswith(("av-", "numpy-", "pillow-")):
            for path, digest, size in rows:
                if ".so" in PurePosixPath(path).name:
                    need(".." not in PurePosixPath(path).parts and digest.startswith("sha256="),
                         "Actual decoder RECORD path and digest")
                    encoded = digest.split("=", 1)[1]
                    native[path] = (int(size), base64.urlsafe_b64decode(encoded+"="*((-len(encoded)) % 4)).hex())
    need(row_count == 21139 and sum(map(len, records.values())) == 2171053, "Complete RECORD rows and bytes")
    python = load(private/"python_file_info.original.json")
    need(python["size"] == admission["environment"]["python_executable_bytes"] and
         python["sha256"] == admission["environment"]["python_executable_sha256"], "Observed interpreter identity")
    site = PurePosixPath(python["path"]).parent.parent/"lib/python3.12/site-packages"
    observed_native = {}
    for row in load(private/"decoder_native_full_info.original.json"):
        actual = row["observed"]
        relative = str(PurePosixPath(actual["path"]).relative_to(site))
        need(relative not in observed_native, "Unique actual decoder native file")
        observed_native[relative] = (actual["size"], actual["sha256"])
    need(observed_native == native and len(native) == 84 and
         sum(x[0] for x in native.values()) == 175180473, "All decoder native bytes match current installed RECORD")
    build = load(public/"evidence/build_receipt.json")
    expected_stage = {"source/"+name: value for name, value in build["candidate_source_sha256"].items()}
    expected_stage["p16_affinity_exec.py"] = build["shim_sha256"]
    staged = load(private/"staged_file_info.original.json")
    need({x["relative_path"]: x["observed"]["sha256"] for x in staged} == expected_stage and len(staged) == 11,
         "All staged actual source files equal the reviewed package")
    need(sum(x["observed"]["size"] for x in staged) == 138175, "Complete staged source bytes")
    return dict(schema="hepta.ndu.p16-current-admission-validation.v1", passed=True,
        checks=counter, checker_sha256=sha(Path(__file__).read_bytes()),
        admission_sha256=sha((public/"evidence/current_admission.json").read_bytes()),
        video_files=16, metadata_files=445, distributions=39, RECORD_rows=row_count,
        decoder_native_files=84, staged_source_files=11, host_requests_by_checker=0,
        native_decoder_execution=False, scientific_execution=False,
        publisher_wheel_attestation=False, atomic_snapshot=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private-root", type=Path, required=True)
    parser.add_argument("--public-root", type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = verify(args.private_root, args.public_root)
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True, allow_nan=False)+"\n")
    print(json.dumps(result, indent=2))
