"""Reapply only missing typed learning and cold recovery changes on 609a143a."""
from pathlib import Path
from hashlib import sha256
import base64
import bz2
import difflib
import json
import sys
from ..int01_20261229 import port, emit

ROOT=Path(__file__).resolve().parents[3]
REPORT=ROOT/"research/hcsn_main_delta9_20261229"
COLD=ROOT/"research/hcsn_int01_20261229/COLD"
BASE=port.BASE
DIR="hepta-neuron/src/"
APPEND='\n#[path = "cell_next_snapshot.rs"]\nmod next_snapshot;\n'


def sha(b):
    return sha256(b).hexdigest()


def pack(x):
    return json.dumps(x,sort_keys=True,separators=(",",":")).encode()


def create(main):
    src=json.loads((REPORT/"SOURCES.json").read_bytes())
    changed={x["filename"][9:]:x["sha"] for x in src["changes"] if x["filename"].startswith("codex-rs/")}
    port.need(len(changed)==25 and all(k.startswith(DIR) for k in changed),"upstream scope")
    baseline={**BASE,**changed}
    new=json.loads((COLD/"TREE.json").read_bytes())
    old_files=new["files"]
    exact=[k for k,v in changed.items() if old_files[k]["tree"]==v]
    port.need(len(exact)==17,"shared files")
    attached={k:port.read(main/k,v) for k,v in changed.items()}
    patch={}
    for name,fn in (("cell_update",port.proposal),("cell_journal_history",port.history),
                    ("cell_journal_readback",port.readback)):
        key=DIR+name+".rs"
        patch[key]=fn(port.read(main/key,baseline[key]))
    for name in ["cell_next_snapshot","cell_cold"]:
        key=DIR+name+".rs"
        patch[key]=(port.HERE/(name+".rs")).read_text()
        if name=="cell_next_snapshot":
            patch[key]+=port.COLD_MARKER
    mixed=DIR+"cell_mixed_journal_tests.rs"
    patch[mixed]=attached[mixed]+APPEND
    parts=[]
    delta={}
    for k,s in sorted(patch.items()):
        prev=port.read(main/k,baseline[k]) if k in baseline else ""
        port.need(port.blob(s.encode())==old_files[k]["tree"],"expected exact COLD piece "+k)
        path="codex-rs/"+k
        parts.append(f"diff --git a/{path} b/{path}\n")
        if not prev:
            parts.append("new file mode 100644\n")
        parts.extend(difflib.unified_diff(prev.splitlines(True),s.splitlines(True),
                      fromfile="a/"+path if prev else "/dev/null",tofile="b/"+path))
        delta[k]=dict(main=baseline.get(k),tree=port.blob(s.encode()),sha256=sha(s.encode()))
    diff="".join(parts).encode()
    final={**baseline,**{k:v["tree"] for k,v in delta.items()}}
    meta=dict(main=src["main"],robust=new["robust"],patch_sha256=sha(diff),files=delta,
              before=sha(pack(baseline)),index_sha256=sha(pack(final)),tree_files=len(final),
              exact=sorted(exact),changed=sorted(set(changed)-set(exact)))
    port.need(len(baseline)==177 and len(final)==179,"source counts")
    return baseline,meta,diff,attached


def prepare(baseline,meta,diff,attached):
    loader=(ROOT/"tools/hcsn/rust_consume_20261228/crates.py").read_bytes()
    port.need(sha(loader)=="412bca6134cfa80faa3b9208b589b3ff8d2615c0e31ca043f7ced563bd420c46","loader")
    text=loader.decode().split("def cargo(")[0]+emit.template(True)
    for name,b in [("base",pack(baseline)),("meta",pack(meta)),("delta",diff),("files",pack(attached))]:
        value=base64.b64encode(bz2.compress(b))
        text+=f"\n{name}=bz2.decompress(base64.b64decode({value!r},validate=True))\n"
        text+=f"ensure(sha({name})=='{sha(b)}','transport {name}')\n"
    text+="\nroots=[p/'codex-rs' for p in sorted(Path.home().glob('hepta*')) if (p/'codex-rs/hepta-neuron').is_dir()]\n"
    text+="invoke(json.loads(base),json.loads(meta),delta,roots,json.loads(files))\n"
    compile(text,"trial","exec")
    return text.encode()


if __name__=="__main__":
    src=Path(sys.argv[1])
    base,meta,diff,attached=create(src)
    destination=Path(sys.argv[2])
    destination.mkdir(exist_ok=True,parents=True)
    script=prepare(base,meta,diff,attached)
    (destination/"TEST.py").write_bytes(script)
    (destination/"SUCCESSOR.patch").write_bytes(diff)
    (destination/"REBASE.json").write_text(json.dumps(meta,sort_keys=True,indent=2)+"\n")
    print(len(script),sha(script),len(diff),sha(diff))
