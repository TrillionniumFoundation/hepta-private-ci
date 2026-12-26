"""Rebuild the complete candidate in a new directory. Never write into a study."""
from hashlib import sha1, sha256
import json
from pathlib import Path
import sys
import tarfile
from tempfile import TemporaryDirectory

from prefix_oracle import SOURCE, check, digest
from prepare import HERE, prepare

PARENT = "SOURCE_MANIFEST_B2_V4.json"
FROZEN = "bd02fc7f6d35c0682084cd510229203647a80009599542f649aa245be4db08e7"
MANIFEST = "SOURCE_MANIFEST_B2_V5.json"
PYSET = "4e95a0a220c9fff562ac43b9fc01b8084baba92d8447c35e4cc11e565c837628"
CHANGED = sorted("source/"+p+".py" for p in (
    "feature_native", "invocations", "phase_finalize", "runtime_measure",
    "session_runtime", "study_driver", "study_terminal", "incremental_cost"))


def row(root, path):
    raw = (root / path).read_bytes()
    return dict(path=path, bytes=len(raw), sha256=sha256(raw).hexdigest(),
                git_blob=sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest())


def names(root):
    return sorted(x.relative_to(root).as_posix() for x in root.rglob("*") if x.is_file())


def build(archive, root):
    check(sha256(archive.read_bytes()).hexdigest()==SOURCE, "archive")
    root.mkdir(mode=0o700)
    with tarfile.open(archive, "r:gz") as bundle:
        check(all(x.isfile() or x.isdir() for x in bundle), "regular members")
        bundle.extractall(root, filter="data")
    original = (root/PARENT).read_bytes()
    check(sha256(original).hexdigest()==FROZEN, "manifest")
    m = json.loads(original)
    listed = sorted(m["files"],key=lambda v:v["path"])
    check(len(listed)==88 and sorted([v["path"] for v in listed]+[PARENT])==names(root),
          "full parent membership")
    check(all(row(root, v["path"])==v for v in listed), "parent bytes")
    with TemporaryDirectory() as d:
        _, new, result = prepare(archive, Path(d))
        check(digest(result)==PYSET and
              result==json.loads((HERE/"candidate_python.json").read_bytes())["python_files"],
              "Python candidate")
        for path in CHANGED:
            (root/path).write_bytes((new/path).read_bytes())
        check(result=={p: row(root,p)["sha256"] for p in names(root) if p.endswith(".py")},
              "complete Python set")
    files = [row(root,p) for p in names(root)]
    check(len(files)==90 and [v["path"] for v in files if v["path"]!=PARENT and v not in listed]
          ==CHANGED, "unintended change")
    manifest = dict(schema=m["schema"],version="B2_V5_READER_AND_HOST_COST",
        state="CANDIDATE_ONLY_NO_EXECUTION_AUTHORITY",parent_manifest=row(root,PARENT),
        parent_archive_sha256=SOURCE,scientific_protocol_sha256=m["scientific_protocol_sha256"],
        accounting_mode=m["accounting_mode"],storage_contract_sha256=m["storage_contract_sha256"],
        next_use_contract=m["next_use_contract"],runtime_changed_paths=CHANGED,
        unchanged_original_members=sum(v in listed for v in files),files=files,
        python_set_sha256=PYSET,training_or_numeric_selection_algorithm_changed=False,
        a2_source_binary_and_qualification_unchanged=True,
        prior_V4_attempt_relabelled=False,historical_cost_unknowns_retained=True)
    raw=(json.dumps(manifest,sort_keys=True,indent=2)+"\n").encode()
    with (root/MANIFEST).open("xb") as f:
        f.write(raw)
    return raw


if __name__=="__main__":
    sys.stdout.buffer.write(build(Path(sys.argv[1]),Path(sys.argv[2])))
