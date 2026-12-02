"""Acquire the exact English Punkt tables for a NEW standalone run workspace."""
from pathlib import Path
import hashlib
import io
import json
import urllib.request
import zipfile
ROOT=Path(__file__).resolve().parents[1]
reference=ROOT/"reference/grader_supply_chain.json"
source=json.loads(reference.read_text());profile=source["nltk_data"]
with urllib.request.urlopen(profile["archive_url"],timeout=120) as r:data=r.read()
assert hashlib.sha256(data).hexdigest()==profile["archive_sha256"]
with zipfile.ZipFile(io.BytesIO(data)) as archive:
    for item in profile["files"]:
        name=item["path"].removeprefix("nltk_data/tokenizers/")
        payload=archive.read(name)
        assert hashlib.sha256(payload).hexdigest()==item["sha256"]
        target=ROOT/item["path"];target.parent.mkdir(parents=True,exist_ok=True)
        if target.exists():assert target.read_bytes()==payload
        else:target.write_bytes(payload)
(ROOT/"evidence").mkdir(exist_ok=True)
record={"nltk_data":profile,"original_supply_chain_reference_sha256":hashlib.sha256(reference.read_bytes()).hexdigest(),
        "package_installation_record":"evidence/pip_install_report.json",
        "scope":"New workspace: original package wheel hashes are reference evidence, not asserted identities for this install."}
target=ROOT/"evidence/grader_supply_chain.json"
if target.exists():raise ValueError("Refusing to overwrite existing run supply-chain evidence")
target.write_text(json.dumps(record,indent=2)+"\n")
print(json.dumps({"nltk_files_verified":len(profile["files"]),"supply_chain":str(target)}))

