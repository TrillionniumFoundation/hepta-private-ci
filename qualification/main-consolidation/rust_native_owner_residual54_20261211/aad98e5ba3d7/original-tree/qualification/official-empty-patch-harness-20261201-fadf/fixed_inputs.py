"""Read only the frozen first task and the already qualified official source."""
import gzip
import hashlib
import json
from pathlib import Path

from host_commands import require

ROOT = Path(__file__).resolve().parent
REPOSITORY = ROOT.parents[1]

def read_frozen():
    baseline = json.loads((ROOT / "BASELINE.json").read_bytes())
    compressed = REPOSITORY / baseline["source"]["fixed_inputs_path"]
    raw = gzip.decompress(compressed.read_bytes())
    require(len(raw)==73010 and hashlib.sha256(raw).hexdigest()==
            "6552af5df1a58bebd80578ae52316176c0db8d9dc08de89447e99bc173d1da2d", "original dependency/source input")
    frozen = json.loads(raw)
    require(len(frozen["packages"])==53 and len(frozen["official"]["files"])==97,"original denominators")
    return baseline, frozen

def load_inputs(directory, official):
    baseline, frozen = read_frozen()
    files = frozen["official"]["files"]
    observed = {str(path.relative_to(official)) for path in official.rglob("*") if path.is_file()}
    require(observed==set(files) and len(files)==97, "entire original official source closure")
    for name, pin in files.items():
        content = (official / name).read_bytes()
        blob = hashlib.sha1(b"blob "+str(len(content)).encode()+b"\0"+content).hexdigest()
        require(len(content)==pin["bytes"] and blob==pin["git_blob"], "original official source "+name)
    payload = {}
    for name,pin in baseline["generated_members"].items():
        content = (directory / name).read_bytes()
        require(len(content)==pin["bytes"] and hashlib.sha256(content).hexdigest()==pin["sha256"],
                "actual original generated member "+name)
        payload[name] = content
    spec = json.loads(payload["TEST_SPEC.json"])
    task = baseline["original_first_panel_row"]
    require((spec["instance_id"],spec["repo"],spec["version"],spec["arch"])==
            (task["official_instance_id"],task["repo"],task["version"],"x86_64"), "fixed original first task")
    require(len(spec["FAIL_TO_PASS"])==10 and len(spec["PASS_TO_PASS"])==36, "all frozen test denominators")
    require(len(set(spec["FAIL_TO_PASS"]+spec["PASS_TO_PASS"]))==46, "distinct frozen test identifiers")
    require(baseline["patch"]["bytes"]==0 and baseline["patch"]["teacher_or_model_patch"] is False,
            "controlled empty patch only")
    return baseline, frozen, spec, payload["eval.sh"]
