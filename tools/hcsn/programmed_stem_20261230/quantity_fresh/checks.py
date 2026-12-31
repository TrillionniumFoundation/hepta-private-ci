"""Synthetic procedure checks. Never open a public or held-out question."""
from pathlib import Path
import json
import tempfile
import runpy

D = Path(__file__).resolve().parent
mod = runpy.run_path(str(D/"judge.py"))
need=mod["need"]
h=mod["h"]


def rejects(f):
    try:
        f()
    except (ValueError,FileExistsError):
        return True
    raise RuntimeError("expected failure")


def run():
    smoke = mod["smoke"]()
    n=mod["N"]
    labels=[dict(lang=language,target="1/2") for language,count in mod["LOCK"]["counts"].items()
            for i in range(count)]
    raw_q=json.dumps([str(i) for i in range(n)]).encode()
    raw_a=json.dumps(labels).encode()
    fake=mod["LOCK"]
    fake["projection"]={"questions.json":h(raw_q),"labels.json":h(raw_a)}
    # Synthetic fixture only. Update the test namespace in memory, no disk lock edits.
    mod["declaration"].__globals__["LOCK_BYTES"]=json.dumps(fake).encode()
    with tempfile.TemporaryDirectory(dir=D) as tmp:
        tmp=Path(tmp)
        source=tmp/"s"
        source.mkdir()
        (source/"questions.json").write_bytes(raw_q)
        model="a"*64
        release=mod["release"]
        view=tmp/"q"
        record=release(source,view,model,"main",["main","other"])
        need(view.read_bytes()==raw_q and "target" not in record)
        need(rejects(lambda:release(source,tmp/"q2",model,"main",["main","other"])))
        preds=tmp/"p"
        preds.mkdir()
        main=preds/"main.json"
        other=preds/"other.json"
        main.write_bytes(json.dumps([None]*n).encode())
        other.write_bytes(json.dumps(["0.50"]*n).encode())
        manifest=tmp/"meta"
        seal=mod["commit"](source,preds,manifest)["sha256"]
        need(not (source/"labels.json").exists())
        score=lambda:mod["score"](source,preds,manifest,seal)
        good=main.read_bytes()
        main.write_bytes(json.dumps(["1"]*n).encode())
        need(rejects(score))
        main.write_bytes(good)
        (source/"labels.json").write_bytes(raw_a)
        need(rejects(lambda:mod["score"](source,preds,manifest,"b"*64)))
        result=score()
        need(not result["joint_pass"] and result["scores"]["other"]["both_passed"])
        need(result["scores"]["other"]["total"]["net"]==n)
        need(result["scores"]["main"]["total"]["net"]==0)
    return dict(format_and_boundaries=smoke,release_once=True,commit_without_labels=True,
                changed_prediction_rejected_before_reference=True,
                changed_manifest_digest_rejected=True,no_posthoc_winner=True)


if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True,indent=2))
