"""One-way release of a pre-verified plain string array, without answer or index metadata."""
from pathlib import Path
import json
import sys

D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from seal import approvals,put,verify,need,encode,sha,MODEL,PHASE
PANEL="35d472331b78ee87f135cc48c4d7f04870b0c913eedfa19a8cff879053267fab"
AUDIT="c9f33aafde247bb10a7eb2415e7f3c1339b934b503943b867aa9ceb8ddf765ff"


def panel():
    approvals()
    meta=json.loads(verify(D/"PANEL.json",PANEL))
    audit=json.loads(verify(D/"AUDIT.json",AUDIT))
    need(meta["prereg"]==PHASE and meta["model"]==MODEL)
    need(audit["verified_pairs"]==meta["rows"]==sum(meta["counts"].values()))
    need(audit["numeric_failures"]==audit["text_failures"]==0)
    need(all(audit["overlap"][k]==0 for k in ["number_order_hits","template_hits","text_hits"]))
    return meta


def release(work):
    meta=panel()
    folder=work/"quantity_next"
    src=folder/"private"/"questions.json"
    need(not src.is_symlink() and src.is_file())
    raw=verify(src,meta["projection"]["questions.json"])
    doc=json.loads(raw.decode("utf8"))
    need(type(doc) is list and len(doc)==meta["rows"] and all(type(s) is str for s in doc))
    need(encode(doc)==raw)
    put(folder/"heldout.json",raw)
    return dict(rows=len(doc),questions=sha(raw),model=MODEL,panel=PANEL)


if __name__=="__main__":
    print(json.dumps(release(Path(sys.argv[1]).resolve()),sort_keys=True))
