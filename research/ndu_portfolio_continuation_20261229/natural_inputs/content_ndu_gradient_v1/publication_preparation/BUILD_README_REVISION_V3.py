"""Apply two root-requested documentation identity corrections; no science."""
import hashlib
import json
from pathlib import Path
import shutil
import difflib

OWN = Path("/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229/content_ndu_gradient_publication_v1")
CANON = "research/ndu_portfolio_continuation_20261229/natural_inputs/content_ndu_gradient_v1"
OLD = OWN/"snapshot_v2"/CANON
NEW_ROOT = OWN/"snapshot_v3"
NEW = NEW_ROOT/CANON

def identity(raw):
    return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())

def encoded(value):
    return (json.dumps(value,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()

def row(relative,path,group,original,nonmechanical):
    raw=path.read_bytes()
    return dict(relative_path=CANON+"/"+relative,source_path=str(path),original_path=str(original),
        snapshot_path=str(path),**identity(raw),
        git_blob_sha1=hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest(),
        group=group,lines=len(raw.splitlines()),nonmechanical_lines=nonmechanical,
        publication_precondition="absent")

def main():
    old_manifest=(OLD/"PUBLICATION_MANIFEST_V2.json").read_bytes()
    assert hashlib.sha256(old_manifest).hexdigest()=="7cda40a66bdc5fe68e2a57ce4df4532d58f5e525108eef2d83d562d13efa34f5"
    m=json.loads(old_manifest)
    before=(OLD/"README_ZH.md").read_bytes()
    assert hashlib.sha256(before).hexdigest()=="994466518e1aa3ad812176779dafe5912bdca1b49ae6fe572bddee9558ea038a"
    text=before.decode()
    changes=[("1a2c43cc9080","1a2c43cc908-49c7-1b3ef"),("四层态分量","两层的四个状态分量")]
    for old,new in changes:
        assert text.count(old)==1
        text=text.replace(old,new)
    after=text.encode()
    assert not NEW_ROOT.exists()
    for item in m["files"]:
        raw=Path(item["source_path"]).read_bytes()
        assert identity(raw)=={k:item[k] for k in ("bytes","sha256")}
    shutil.copytree(OLD,NEW)
    (NEW/"PUBLICATION_MANIFEST_V2.json").unlink()
    draft=OWN/"README_DRAFT_V3_ZH.md"
    with draft.open("xb") as stream: stream.write(after)
    (NEW/"README_ZH.md").write_bytes(after)
    patch="".join(difflib.unified_diff(before.decode().splitlines(True),text.splitlines(True),
        fromfile="README_ZH.md@V2",tofile="README_ZH.md@V3")).encode()
    revision=dict(schema="hepta.publication-documentation-revision.v1",
        reason="Root exact identity review: job id and two-layer four-state wording",
        old_readme=identity(before),new_readme=identity(after),old_manifest=identity(old_manifest),
        literal_replacements=[dict(before=a,after=b) for a,b in changes],
        scientific_sources_changed=False,actual_results_changed=False,model_calls=0,
        previous_snapshot_retained=str(OLD),publication_authorization="Root approved FF after these two corrections")
    extras=[
        ("publication_preparation/BUILD_README_REVISION_V3.py",Path(__file__).read_bytes(),"publication_history",Path(__file__)),
        ("publication_preparation/README_REVISION_V3.patch",patch,"documentation",OWN/"README_REVISION_V3.patch"),
        ("publication_preparation/README_REVISION_V3.json",encoded(revision),"documentation",OWN/"README_REVISION_V3.json"),
        ("source_history/README_PRE_IDENTITY_CORRECTION_V2.md",before,"documentation",OLD/"README_ZH.md")]
    for relative,raw,group,origin in extras:
        target=NEW/relative
        target.parent.mkdir(parents=True,exist_ok=True)
        with target.open("xb") as stream:stream.write(raw)
        if origin.parent==OWN and origin!=Path(__file__):
            with origin.open("xb") as stream:stream.write(raw)
    newrows=[]
    for item in m["files"]:
        relative=item["relative_path"].removeprefix(CANON+"/")
        origin=draft if relative=="README_ZH.md" else item["original_path"]
        newrows.append(row(relative,NEW/relative,item["group"],origin,item["nonmechanical_lines"]))
    for relative,raw,group,origin in extras:
        nonmechanical=len(raw.splitlines()) if relative.endswith((".py",".md")) else 0
        newrows.append(row(relative,NEW/relative,group,origin,nonmechanical))
    m.update(files=newrows,file_count=len(newrows),total_bytes=sum(x["bytes"] for x in newrows),
        source_directory=str(NEW_ROOT),documentation_revision="publication_preparation/README_REVISION_V3.json")
    for group in m["groups"]:
        values=[x for x in newrows if x["group"]==group["name"]]
        group.update(file_count=len(values),nonmechanical_lines=sum(x["nonmechanical_lines"] for x in values))
        assert group["nonmechanical_lines"]<500
    manifest=NEW/"PUBLICATION_MANIFEST_V3.json"
    manifest.write_bytes(encoded(m))
    receipt=dict(schema="hepta.content-gradient-publication-prepare.v3",passed=True,
        manifest=dict(path=str(manifest),**identity(manifest.read_bytes())),
        readme=dict(path=str(NEW/"README_ZH.md"),**identity(after)),
        diff=dict(path=str(OWN/"README_REVISION_V3.patch"),**identity(patch)),
        revision=dict(path=str(OWN/"README_REVISION_V3.json"),**identity(encoded(revision))),
        file_count=len(newrows),groups=m["groups"],total_bytes=m["total_bytes"],
        original_snapshot_unchanged=True,scientific_sources_changed=False,actual_results_changed=False,
        model_calls=0,native_calls=0,tensor_deserializations=0,scientific_runs=0,git_operations=0)
    target=OWN/"PREPARE_RECEIPT_V3.json"
    with target.open("xb") as stream:stream.write(encoded(receipt))
    print(json.dumps(receipt,sort_keys=True))

if __name__=="__main__":
    main()
