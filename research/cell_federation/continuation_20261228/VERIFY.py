"""Verify saved continuation inputs; no experiment or native execution."""
import hashlib
import io
import json
from pathlib import Path
import sys
import zipfile

def need(value, message):
    if not value:
        raise RuntimeError(message)

def main(folder):
    manifest = json.loads((folder / "MANIFEST.json").read_bytes())
    raw = (folder / "ROOT_EVIDENCE.zip").read_bytes()
    sha = lambda b: hashlib.sha256(b).hexdigest()
    need(len(raw) == manifest["archive"]["bytes"]
         and sha(raw) == manifest["archive"]["sha256"], "archive identity")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        names = [row.filename for row in archive.infolist()]
        need(len(names) == len(set(names))
             and set(names) == set(manifest["inputs"]), "archive inventory")
        files = {name: archive.read(name) for name in names}
    for name, row in manifest["inputs"].items():
        need(len(files[name]) == row["bytes"] and sha(files[name]) == row["sha256"],
             "input identity: " + name)
    inventories = []
    for label, expected_heads, expected_paths, expected_main in (
        ("hepta", 5945, 22068, "a09f6a410113eea200c5d4651d1c61d8dc7e0fea"),
        ("chain", 439, 41872, "660e56ddb933c9a30740599d86ea932d07dc6f5e"),
    ):
        base = label + "-remote-inventory-20261228-v1/"
        summary = json.loads(files[base + "SUMMARY.json"])
        heads_raw = files[base + "remote-heads.stdout"]
        paths_raw = files[base + "main-tracked-paths.stdout"]
        heads = [line.split() for line in heads_raw.decode().splitlines()]
        paths = paths_raw.decode().splitlines()
        need(len(heads) == expected_heads and len(paths) == expected_paths,
             "complete inventory count")
        need(next(row[0] for row in heads if row[1] == "refs/heads/main")
             == expected_main == summary["main"], "main identity")
        for content, receipt in ((heads_raw, summary["remote_command"]),
                                 (paths_raw, summary["main_tree"])):
            need(receipt["exit_code"] == 0 and len(content) == receipt["stdout_bytes"]
                 and sha(content) == receipt["stdout_sha256"], "inventory command binding")
        inventories.append(dict(repository=summary["repository"], main=expected_main,
                                remote_heads=len(heads), main_tracked_paths=len(paths)))
    hybrid = json.loads(files["hcsn-hybrid-continuation-root-readback-v2/READBACK.json"])
    need(hybrid["actual_main_native_scalar_calls"] == 1024
         and hybrid["separate_probe_native_scalar_calls"] == 2
         and hybrid["original_suite_passed"] is False
         and hybrid["continuation_passed"] is True, "hybrid outcomes")
    chain = json.loads(files["chain-v19-root-review-v2/ROOT_REVIEW.json"])
    need(chain["metadata_commit"] == "9ba0a3103fa9459869c774d0821e5491d46ab20d"
         and chain["ordinary_fast_forward_publication_ready"] is True
         and chain["production_activation"] is False, "C19 review boundary")
    print(json.dumps(dict(schema="hepta.continuation-packaged-readback.v1",
        original_input_bindings=len(files), inventories=inventories,
        original_hybrid_failure_retained=True, distinct_continuation_passed=True,
        original_root_reader_failures_retained=True,
        c19_source_review_bound=True, new_native_or_model_executions=0,
        all_blockers_closed=False), indent=2, sort_keys=True))

if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent)
