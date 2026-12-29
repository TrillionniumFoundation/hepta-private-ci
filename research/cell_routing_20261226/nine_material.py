"""Assemble the pinned source capsule from private archives in a new directory."""
import json
from pathlib import Path
import sys
import tarfile
import zipfile

from nine_marginal import pin,check,FREEZE,MANIFEST,ARCHIVE,DIR
from nine_original import DRIVER,checked


def materialize(archive,truth,models,out,*sources):
    check(pin(archive.read_bytes())["sha256"]==ARCHIVE,"archive")
    out.mkdir(mode=0o700)
    with tarfile.open(archive,"r|xz") as tar:
        for item in tar:
            if not item.isfile():
                continue
            if item.name=="nine_readout_work/v1/fresh_nine_readout_v1.py":
                data = tar.extractfile(item).read()
                check(pin(data)["sha256"]==DRIVER,"evaluator")
                write(out,"driver.py",data,pin(data))
            elif item.name.startswith(DIR):
                name = item.name[len(DIR):]
                if (name.startswith(("worlds/","actions/")) or name in
                        ("CANDIDATES_BEFORE_TRUTH_AND_ENTROPY.private.json",
                         "OUTPUT_MANIFEST.private.json","FROZEN_BINDING.private.json")):
                    data = tar.extractfile(item).read()
                    write(out/"old",name,data,pin(data))
    f = json.loads(checked(out/"old/FROZEN_BINDING.private.json",dict(bytes=20265,sha256=FREEZE)))
    index = json.loads(checked(out/"old/OUTPUT_MANIFEST.private.json",
                               dict(bytes=485180,sha256=MANIFEST)))["files"]
    for p in (out/"old").rglob("*"):
        if p.is_file() and p.name!="OUTPUT_MANIFEST.private.json":
            checked(p,index[p.relative_to(out/"old").as_posix()])
    needed = {}
    for root,locks in (("source",f["request"]["source_pins"]),
                       ("source/reference/assets/learned",{**f["learned_sources"],
                                                          "generator.json":f["generator"]}),
                       ("evaluation",f["evaluation_sources"])):
        for name,identity in locks.items():
            needed.setdefault(identity["sha256"],[]).append((root,name,identity))
    def accept(data):
        for root,name,identity in needed.pop(pin(data)["sha256"],[]):
            write(out/root,name,data,identity)
    accept(checked(truth,f["evaluation_sources"]["truth_transitions.npz"]))
    for path in sources:
        with zipfile.ZipFile(path) as z:
            for member in z.infolist():
                if member.file_size<=1<<20:
                    accept(z.read(member))
    check(not needed,"source or generator unresolved")
    for label,meta in f["request"]["models"].items():
        name = label+".json.gz"
        write(out/"models",name,checked(models/name,meta["identity"]),meta["identity"])


def write(root,name,raw,identity):
    path = Path(name)
    check(not path.is_absolute() and ".." not in path.parts and pin(raw)==identity,"material")
    target = root/path
    target.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    with target.open("xb") as f:
        f.write(raw)


if __name__=="__main__":
    materialize(*map(Path,sys.argv[1:]))
