"""Independently match the published native record to the three original sources."""
from pathlib import Path
from statistics import median
import json
import sys

from suffix_inputs import LANG,SIZES,check,body,sha
from suffix_native import NativeSuffix

SOURCES = {"en-US":"46a40cf1156aa55f79cfb5fa50a0c4f2b90ec55ed7762acdd4329b27abf3ed7f","fr-FR":"68678d22e2683398c3239170d4d92a99a46172f852b3fe4f414e605e94692b0f","it-IT":"dba545e59c4c20f37e2b4cef3300c99fcd8f8fdec76fb4c2a9381f3c3460afb7"}


def verify(r,root):
    build = json.loads((root/"suffix_train_build.json").read_bytes())
    check(build["native"]["artifact_sha256"]==r["kernel"]==NativeSuffix.image and
          build["native"]["fallback_used"] is False and
          build["native"]["python_emitter_used"] is False,"native image")
    check(r["manifest"]==sha((root/"suffix_inputs.json").read_bytes()),"inputs")
    blocks = []
    states = []
    for lang in LANG:
        src = json.loads((root/f"suffix_{lang}.json").read_bytes())
        check(src["digest"]==SOURCES[lang] and src["input_manifest"]==r["manifest"] and
              tuple(x["limit"] for x in src["records"])==SIZES,"source")
        events = 0
        for x in src["records"]:
            blocks.append(dict(lang=lang,limit=x["limit"],events=x["events"]-events,
                               bytes=x["raw_bytes"],digest=x["raw_sha256"]))
            states.append((lang,x["limit"],x["events"],x["state"]))
            events = x["events"]
    check(r["blocks"]==blocks and
          [(x["lang"],x["limit"],x["events"],x["state"]) for x in r["cumulative"]]==states,
          "source deltas and state")
    target = sha(body([x["digest"] for x in blocks]))
    totals = {"A":[],"B":[],"native":[]}
    for index,(method,s) in enumerate(zip("ABABBAABBA",r["measurements"],strict=True)):
        check(s["output"]==target and s["method"]==method and
              s["warmup"] is (index<2) and type(s["total_ns"]) is int and s["total_ns"]>0,
              "timing or identity")
        v = s["kernel_ns"]
        check(v is None if method=="A" else type(v) is int and 0<v<=s["total_ns"],"nested clock")
        if index>=2:
            totals[method].append(s["total_ns"])
            if method=="B":
                totals["native"].append(v)
    return dict(median_ns={k:median(v) for k,v in totals.items()},
                blocks=len(blocks),states=len(states),bytes=sum(b["bytes"] for b in blocks),
                events=sum(b["events"] for b in blocks),output=target)


if __name__=="__main__":
    d = Path(__file__).resolve().parent
    path = Path(sys.argv[1]) if len(sys.argv)>1 else d/"suffix_native_trial.json"
    sys.stdout.buffer.write(body(verify(json.loads(path.read_bytes()),d)))
