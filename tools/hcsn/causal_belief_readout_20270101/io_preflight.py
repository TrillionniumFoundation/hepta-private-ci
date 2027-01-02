"""Synthetic byte-transport check only; no original or new task/model evaluation."""
import hashlib,io,json,sys,tarfile
from pathlib import Path
import numpy as np
from artifact_io import CHUNK_BYTES, save_npz, package

root = Path(sys.argv[1])
root.mkdir(parents=True, exist_ok=False)
rawdir, export = root / "raw", root / "export"
rawdir.mkdir()
export.mkdir()
array = np.random.Generator(np.random.PCG64(2718)).integers(
    0, 256, CHUNK_BYTES + 4096, dtype=np.uint8)
expected = io.BytesIO()
np.savez_compressed(expected, fixture=array)
receipt = save_npz(rawdir / "fixture.npz", fixture=array)
joined = b"".join((rawdir / part["name"]).read_bytes() for part in receipt["parts"])
assert joined == expected.getvalue() and len(receipt["parts"]) == 2
assert all(part["bytes"] <= CHUNK_BYTES for part in receipt["parts"])
index = package(rawdir, export)
bundle = b"".join((export / row["name"]).read_bytes() for row in index["slots"] if row["used"])
assert hashlib.sha256(bundle).hexdigest() == index["whole_sha256"]
with tarfile.open(fileobj=io.BytesIO(bundle), mode="r:gz") as archive:
    for member in index["members"]:
        value = archive.extractfile(member["path"]).read()
        assert hashlib.sha256(value).hexdigest() == member["sha256"]
result = dict(passed=True, fixture_is_synthetic_byte_array=True, npz_parts=len(receipt["parts"]),
    exported_slots=len(index["slots"]), used_slots=sum(row["used"] for row in index["slots"]),
    max_slot_bytes=max(row["bytes"] for row in index["slots"]), all_whole_and_member_bytes_recovered=True,
    artifact_io_sha256=hashlib.sha256(Path(__file__).with_name("artifact_io.py").read_bytes()).hexdigest(),
    model_calls=0, new512_panel_evaluations=0)
(root / "IO_PREFLIGHT_RESULT.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
print(json.dumps(result, sort_keys=True))
