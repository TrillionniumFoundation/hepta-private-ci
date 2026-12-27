"""Reassemble the Dec 27 snapshot from commit IDs. Read only designated content."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import tip_sources
import tip_read
import tip_supplement
import dec27_links as tip_links
from tree_survey import survey

tip_read.LINKS.update(factual_a=b"fit_selected_forecast_from_owner_v1",
                      factual_b=b"AgentdForecastTrialV1",factual_c=b"AgentdForecastReadV1")
HERE = Path(__file__).resolve().parent
AT_HEADS = "a09f6a410113eea200c5d4651d1c61d8dc7e0fea"
EXPECTED = "87e4c453d96587618cb117fd1dc27a9e7877af6c5b507cbee5611d780823fa50"
NAMES = ["main","research/seven-cell-robust-credit-f6484b50"]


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


def names():
    manifest = b"".join((HERE/("dec27_heads%d.txt"%i)).read_bytes() for i in range(4))
    require(sha256(manifest).hexdigest()==EXPECTED)
    heads = manifest.decode("ascii").splitlines()
    require(heads[0]==AT_HEADS and len(heads)==5929 and len(set(heads))==5925 and heads[2:]==sorted(heads[2:]))
    return "".join(k+"\trefs/heads/"+(NAMES[i] if i<2 else "replay/"+str(i))+"\n"
                   for i,k in enumerate(heads)).encode()


def census(repo,out):
    out.mkdir(mode=0o700)
    ref = out/"masked.refs"
    write(ref,names())
    actual = survey(repo,ref,out/"service.names")
    note(out,"tree_nlu",actual)
    tip_sources.HERE = out
    report = tip_sources.index(repo,ref,out/"source.ids")
    note(out,"tip_sources",report)
    return dict(manifest=EXPECTED,replay=digest(ref),tree=actual,sources=report)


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
    operations = dict(census=census,originals=originals,combined=combined)
    print(json.dumps(operations[sys.argv[1]](*map(Path,sys.argv[2:])),sort_keys=True,indent=2))
