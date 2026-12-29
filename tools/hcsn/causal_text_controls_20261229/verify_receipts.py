"""Post-freeze aggregate checks only. No text or model inference."""
import json
import math
from pathlib import Path
from hashlib import sha256
from score import NAMES, PLAN, seal
from protocol import BOOK, LIMIT, MANIFEST, SPLITS, require

ROOT=Path(__file__).resolve().parent


def read(split):
    raw=(ROOT/("DEVELOPMENT.json" if split=="validation" else "TEST.json")).read_bytes()
    receipt=json.loads(raw)
    require(receipt["schema"]==PLAN and receipt["edition"]==BOOK and
            receipt["manifest"]==MANIFEST and receipt["freeze_sha256"]==seal() and
            receipt["split"]==split and receipt["chapter_ids"]==SPLITS[split]
            and receipt["window"]==LIMIT,"protocol")
    by=receipt["by_chapter"]
    require(set(by)==set(map(str,SPLITS[split])),"chapter ids")
    overall=receipt["overall"]
    for key in ("windows","target_bytes"):
        require(sum(row[key] for row in by.values())==overall[key],"aggregation")
    for row in by.values():
        require(row["windows"]==(row["target_bytes"]+63)//64,"coverage")
    for row in (*by.values(),overall):
        require(set(row["scores"])==set(NAMES) and
                0<=row["max_probability_mass_error"]<1e-12,"models or probability")
        for s in row["scores"].values():
            v=s["nll_nats_per_byte"]
            require(math.isfinite(v) and v>=0 and math.isclose(s["perplexity"],math.exp(v))
                    and math.isclose(s["bits_per_byte"]*math.log(2),v)
                    and 0<=s["top1"]<=s["top5"]<=1,"metric")
    for name in NAMES:
        for metric in ("nll_nats_per_byte","top1","top5"):
            counted=sum(row["scores"][name][metric]*row["target_bytes"] for row in by.values())
            require(math.isclose(counted/overall["target_bytes"],overall["scores"][name][metric],
                                 abs_tol=1e-11,rel_tol=1e-11),"byte weighting")
    return receipt,sha256(raw).hexdigest()


if __name__=="__main__":
    dev,pin=read("validation")
    test,_=read("test")
    require(test["validation_sha256"]==pin and test["book_fitted"]==dev["book_fitted"]
            and test["manual_word_types"]==dev["manual_word_types"],"split identity")
    print("aggregate receipts agree")
