MATHQA_BLOB="808a04776906b1cf4630d397cef54f03d8795477"
"""Recreate pinned public inputs; no inference, search or benchmark scoring."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import time
import urllib.request

ROOT=Path(__file__).resolve().parents[1]
AUTHOR="4d09ba6d6a7e891dd8063974dfe81b3d78e3494f"

def sha(p):
    with Path(p).open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()

def fetch(url,path,sha256=None,git_blob=None):
    path.parent.mkdir(parents=True,exist_ok=True)
    def valid(p):
        if sha256 and sha(p)!=sha256:return False
        if git_blob:
            data=p.read_bytes()
            if hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()!=git_blob:return False
        return True
    if path.exists():
        if not valid(path):raise ValueError("Existing input identity differs: "+str(path))
        return
    temp=path.with_suffix(path.suffix+".part")
    with urllib.request.urlopen(url,timeout=120) as src,temp.open("wb") as dst:
        while chunk:=src.read(1024*1024):dst.write(chunk)
    if not valid(temp):raise ValueError("Downloaded input identity differs: "+url)
    temp.replace(path)

def jsonl(path,rows,expected=None):
    content="".join(json.dumps(row,ensure_ascii=False)+"\n" for row in rows)
    path.parent.mkdir(parents=True,exist_ok=True)
    if path.exists() and path.read_text()!=content:raise ValueError("Prepared data differs")
    path.write_text(content)
    if expected and sha(path)!=expected:raise ValueError("Prepared input hash mismatch")

def main(skip_model=False):
    (ROOT/"evidence").mkdir(exist_ok=True);start=time.time()
    ref=ROOT/"reference"
    upstream=json.loads((ref/"upstream_manifest.json").read_text())
    for row in upstream["files"]:
        fetch(f"https://raw.githubusercontent.com/RikiyaT/lm_understand-logs/{AUTHOR}/"+row["path"],
              ROOT/"upstream"/row["path"],row["sha256"],row["git_blob"])
    fetch(f"https://raw.githubusercontent.com/RikiyaT/lm_understand-logs/{AUTHOR}/exp8_math/code/mathqa.py",
          ROOT/"upstream/exp8_math/code/mathqa.py",git_blob=MATHQA_BLOB)
    pilot_source=ROOT/"data/source/gsm8k_train.jsonl"
    fetch(f"https://raw.githubusercontent.com/RikiyaT/lm_understand-logs/{AUTHOR}/exp8_math/practice/gsm8k_train.jsonl",
          pilot_source,git_blob="b7f4e90f198d5a4d8edfe27084ecf477007d634e")
    pilot=[json.loads(s) for s in pilot_source.read_text().splitlines()[:2]]
    assert [x["id"] for x in pilot]==["gsm8k_train_0","gsm8k_train_1"]
    jsonl(ROOT/"data/pilot.jsonl",pilot)
    (ROOT/"evidence/upstream_manifest.json").write_text(json.dumps(
        {"revision":AUTHOR,"files":upstream["files"],"pilot":upstream["pilot"],
         "acquisition":"pinned public HTTPS; per-file hashes verified"},indent=2)+"\n")
    math=json.loads((ref/"math500_manifest.json").read_text())
    raw=ROOT/"data/math500_source/test.jsonl"
    fetch(f"https://huggingface.co/datasets/{math['repo']}/resolve/{math['revision']}/test.jsonl",
          raw,math["source_sha256"])
    rows=[json.loads(s) for s in raw.read_text().splitlines() if s.strip()]
    prepared=[{"id":x["unique_id"],"problem":x["problem"],"answer":x["answer"],"kind":"math",
               "subject":x["subject"],"level":x["level"]} for x in rows]
    jsonl(ROOT/"data/math500.jsonl",prepared,math["jsonl_sha256"])
    assert [x["id"] for x in prepared]==math["item_ids"]
    (ROOT/"evidence/math500_manifest.json").write_text((ref/"math500_manifest.json").read_text())
    retain=json.loads((ref/"ifeval_source_manifest.json").read_text())
    for row in retain["files"]:
        repo_path=row["path"].removeprefix("upstream/google_research/")
        fetch(f"https://raw.githubusercontent.com/{retain['repository']}/{retain['revision']}/"+repo_path,
              ROOT/row["path"],row["sha256"],row["git_blob"])
    raw=ROOT/"upstream/google_research/instruction_following_eval/data/input_data.jsonl"
    rows=[json.loads(s) for s in raw.read_text().splitlines() if s.strip()]
    prepared=[{"id":f"ifeval_{x['key']}","kind":"ifeval","prompt":x["prompt"],"key":x["key"],
               "instruction_id_list":x["instruction_id_list"],"kwargs":x["kwargs"]} for x in rows]
    assert len(prepared)==541
    jsonl(ROOT/"data/ifeval.jsonl",prepared,retain["prepared_data_sha256"])
    (ROOT/"evidence/ifeval_source_manifest.json").write_text((ref/"ifeval_source_manifest.json").read_text())
    mixed=(ROOT/"data/math500.jsonl").read_bytes()+(ROOT/"data/ifeval.jsonl").read_bytes()
    mixedpath=ROOT/"data/stage1.jsonl"
    if mixedpath.exists() and mixedpath.read_bytes()!=mixed:raise ValueError("Mixed input already differs")
    mixedpath.write_bytes(mixed)
    if not skip_model:
        from huggingface_hub import hf_hub_download
        model=json.loads((ref/"base_download_manifest.json").read_text())
        before=time.time()
        for row in model["files"]:
            path=ROOT/"models/base"/row["path"]
            if not path.exists():
                hf_hub_download(repo_id="Qwen/Qwen3.5-0.8B",filename=row["path"],revision=model["revision"],
                    local_dir=ROOT/"models/base",cache_dir=ROOT/"cache",token=False)
            if sha(path)!=row["sha256"]:raise ValueError("Parent model/config hash differs: "+str(path))
        record={"revision":model["revision"],"files":model["files"],"start_unix":before,"end_unix":time.time()}
        (ROOT/"evidence/base_download_manifest.json").write_text(json.dumps(record,indent=2)+"\n")
    print(json.dumps({"acquisition_start_unix":start,"end_unix":time.time(),
                     "stage1_rows":1041,"stage1_sha256":sha(mixedpath),"model_skipped":skip_model}),flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--skip-model",action="store_true");args=p.parse_args()
    main(args.skip_model)

