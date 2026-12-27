"""Stage only the author-defined DOCCI test pairing after the source was frozen."""
import json
import os
from pathlib import Path
import shutil
import sys
import tarfile
import urllib.request

out = Path(__file__).resolve().parent
sys.path.insert(0,str(Path(os.environ.get("MSP_LAB_ROOT", "."))/"track_b_prototype_20261206"))
from harness.runtime_limits import verify_slurm_limits

limits = verify_slurm_limits()
policy = json.loads((out/"user_decisions.json").read_text())["A7"]
# English: the approval string reads "approve the DOCCI split" and comes from the authors' decision record, which is not distributed.
assert policy["approval"] == "批准 DOCCI 划分"
base = "https://storage.googleapis.com/docci/data/"
dest = out/"A7_docci"
data = dest/"steward_test"
data.mkdir(mode=0o700)
ordered = []
with urllib.request.urlopen(base+"docci_descriptions.jsonlines",timeout=30) as response:
    for line in response:
        row = json.loads(line)
        if row["split"]=="test":
            ordered.append({key:row[key] for key in ("example_id","image_file","description")})
ordered.sort(key=lambda row:row["example_id"])
expected = {Path(row["image_file"]).name for row in ordered}
assert len(ordered)==len(expected)==5000
assert len({row["example_id"] for row in ordered})==5000
assert all(row["example_id"].startswith("test_") for row in ordered)
manifest=data/"official_test.jsonl"
manifest.write_text("".join(json.dumps(row,ensure_ascii=False)+"\n" for row in ordered))
images=data/"images"
images.mkdir(mode=0o700)
seen=set()
print("Selected 5000 official test IDs. Streaming Google archive.",flush=True)
with urllib.request.urlopen(base+"docci_images.tar.gz",timeout=60) as response:
    with tarfile.open(fileobj=response,mode="r|gz") as archive:
        for member in archive:
            name=Path(member.name).name
            if name not in expected:
                continue
            if not member.isfile() or name in seen:
                raise ValueError("Expected exactly one JPEG per registered test image")
            with archive.extractfile(member) as stream,(images/name).open("xb") as output:
                shutil.copyfileobj(stream,output,1024*1024)
            seen.add(name)
            if len(seen)%500==0:
                print(f"Extracted {len(seen)} of 5000 official test images",flush=True)
            if seen==expected:
                break
if seen!=expected:
    raise ValueError(f"{len(expected-seen)} registered test images missing")
record=dict(complete=True,n=len(seen),manifest=str(manifest),only_official_test_images_persisted=True,
            downloaded_source=base+"docci_images.tar.gz",test_data_exposed_to_candidate=False,
            frozen_before_test_intake=True,limits=limits)
(dest/"preparation_receipt.json").write_text(json.dumps(record,indent=2)+"\n")
print(json.dumps(dict(complete=True,test_images=len(seen))))
