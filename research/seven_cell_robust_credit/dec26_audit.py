"""Verify two consecutive updates to main and reassemble a redacted snapshot of the branch tips."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

from main_inventory import tree
from nlu_refresh import inspect
import tip_sources
import tip_read
import tip_supplement
import tip_links
from tree_survey import survey

HERE = Path(__file__).resolve().parent
BEFORE = "da9e4800954dba524804a4e5ad93ca60c29af66e"
AT_HEADS = "d41e7663870ad0cdebbdacc98a1d11986b31911c"
AFTER = "f18f3635228b79e35f3406f5dd4fa98581dc9a39"
EXPECTED = "d9f132972e7f0aab246bcbbb4ddf0118be3c77e5db8b4ae8e79ffc463313bb1a"
NAMES = ["main","research/seven-cell-robust-credit-f6484b50","integration/rust-reviewed102-full-ci-22661"]
AREA = "research/wsp_continuation_20261226_e044/"


def require(ok):
    if not ok:
        raise ValueError("repository evidence mismatch")


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def write(path,body):
    with path.open("xb") as target:
        target.write(body)


def note(root,name,content):
    write(root/(name+".json"),(json.dumps(content,sort_keys=True,indent=2)+"\n").encode())


def main(repo):
    prior = json.loads((HERE/"late26_main.json").read_bytes())
    old,h = tree(repo,BEFORE)
    require(prior["manifest"]==h and prior["main"]==BEFORE)
    reports = []
    for prev,rev,n in [(BEFORE,AT_HEADS,4),(AT_HEADS,AFTER,38)]:
        parent = subprocess.check_output(["git","-C",repo,"--no-lazy-fetch","rev-parse",rev+"^"]).decode().strip()
        require(parent==prev)
        new,d = tree(repo,rev)
        require(old.items()<=new.items() and len(new)-len(old)==n)
        members = {k.decode():[v[1].decode()] for k,v in new.items()}
        extra = {k:v for k,v in members.items() if k.encode() not in old}
        require(all(k.startswith(AREA) for k in extra))
        summary = inspect(repo,members,True)
        delta = inspect(repo,extra)
        require(summary["path_bytes"]==prior["all_main"]["path_bytes"]+delta["path_bytes"])
        current = dict(main=rev,parent=prev,manifest=d,all_main=summary,added=delta,
                       rust=sum(k.endswith(".rs") for k in members),
                       hia=sum(k.endswith((".hia",".hepta")) for k in members))
        reports.append(current)
        prior,old = current,new
    return dict(source=digest(Path(__file__)),reports=reports)


def names():
    manifest = HERE/"dec26_heads.txt"
    require(digest(manifest)==EXPECTED)
    heads = manifest.read_text().splitlines()
    require(heads[0]==AT_HEADS and len(heads)==5907 and len(set(heads))==5903 and heads[3:]==sorted(heads[3:]))
    return "".join(k+"\trefs/heads/"+(NAMES[i] if i<3 else "replay/"+str(i))+"\n"
                   for i,k in enumerate(heads)).encode()


def census(repo,out):
    out.mkdir(mode=0o700)
    ref = out/"masked.refs"
    write(ref,names())
    actual = survey(repo,ref,out/"service.names")
    expected = json.loads((HERE/"dec26_tree.json").read_bytes())
    old = expected["snapshot"]
    expected["snapshot"] = digest(ref)
    require(actual==expected)
    note(out,"tree_nlu",actual)
    tip_sources.HERE = out
    report = tip_sources.index(repo,ref,out/"source.ids")
    known = json.loads((HERE/"dec26_sources.json").read_bytes())
    require(known["snapshot"]==old)
    known["snapshot"] = digest(ref)
    require(report==known)
    note(out,"tip_sources",report)
    return dict(source=digest(Path(__file__)),manifest=EXPECTED,original=old,replay=digest(ref),
                tree=digest(out/"tree_nlu.json"),sources=digest(out/"tip_sources.json"))


def originals(repo,where):
    # Only selected text objects. tip_supplement also needs the two selected trees.
    require((where/"masked.refs").read_bytes()==names())
    tip_read.HERE = where
    report = tip_read.read(repo,where/"source.ids",where/"symbols")
    note(where,"tip_read",report)
    tip_supplement.HERE = where
    subset = tip_supplement.run(repo,where/"source.ids",where/"symbols",where/"joined")
    note(where,"tip_supplement",subset)
    return dict(source=digest(Path(__file__)),content=report,aliases=subset)


def combined(repo,where):
    require((where/"masked.refs").read_bytes()==names())
    tip_links.HERE = where
    return tip_links.run(repo,where/"masked.refs",where/"joined")


if __name__=="__main__":
    operations = dict(main=main,census=census,originals=originals,combined=combined)
    print(json.dumps(operations[sys.argv[1]](*map(Path,sys.argv[2:])),sort_keys=True,indent=2))
