"""Bind the exact installed scorer code, package metadata and official constraint profile."""
import hashlib
import importlib.metadata as metadata
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
REQUIRED={"math-verify":"0.9.0","latex2sympy2_extended":"1.11.0","antlr4-python3-runtime":"4.13.2",
          "sympy":"1.14.0","mpmath":"1.3.0","nltk":"3.9.2","langdetect":"1.0.9",
          "absl-py":"2.3.1","immutabledict":"4.2.1","six":"1.17.0"}
TRANSITIVE=("regex","click","joblib","cloudpickle","tqdm")

def sha(p):
    with Path(p).open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()

def collect():
    versions={k:metadata.version(k) for k in (*REQUIRED,*TRANSITIVE)}
    if any(versions[k]!=v for k,v in REQUIRED.items()):raise ValueError("Scorer version mismatch")
    files={}
    for name in versions:
        d=metadata.distribution(name)
        for relative in d.files or ():
            s=str(relative)
            if "__pycache__" in s or s.endswith(".pyc") or s.startswith("../"):continue
            if s.endswith((".py",".so",".dylib","/METADATA")) or "/profiles/" in s:
                p=Path(d.locate_file(relative)).resolve()
                if p.is_file():files[str(p)]=sha(p)
    supply=json.loads((ROOT/"evidence/grader_supply_chain.json").read_text())
    task_files={}
    for row in supply["nltk_data"]["files"]:task_files[row["path"]]=sha(ROOT/row["path"])
    for row in json.loads((ROOT/"evidence/ifeval_source_manifest.json").read_text())["files"]:
        task_files[row["path"]]=sha(ROOT/row["path"])
    for relative in ("evidence/grader_supply_chain.json","evidence/ifeval_constructor_profile.json",
                     "evidence/ifeval_source_manifest.json"):
        task_files[relative]=sha(ROOT/relative)
    return {"python":sys.version,"versions":versions,"files":files,"task_files":task_files}

def verify(record):
    if sys.version!=record["python"]:raise ValueError("Scorer Python runtime changed")
    for name,version in record["versions"].items():
        if metadata.version(name)!=version:raise ValueError("Scorer version changed: "+name)
    for path,digest in record["files"].items():
        if sha(path)!=digest:raise ValueError("Scorer implementation changed: "+path)
    for path,digest in record["task_files"].items():
        if sha(ROOT/path)!=digest:raise ValueError("Scorer input changed: "+path)

def main():
    record=collect();path=ROOT/"evidence/grader_identity.json"
    if path.exists():
        if json.loads(path.read_text())!=record:raise ValueError("Existing scorer identity differs")
    else:path.write_text(json.dumps(record,indent=2)+"\n")
    verify(record)
    print(json.dumps({"sha256":sha(path),"versions":record["versions"],"implementation_files":len(record["files"]),
                      "task_files":len(record["task_files"])}),flush=True)
if __name__=="__main__":main()

