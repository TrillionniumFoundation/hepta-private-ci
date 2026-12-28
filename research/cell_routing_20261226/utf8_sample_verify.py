"""Standard library audit of the paired native samplers and their reports."""
from pathlib import Path
import json
from random import Random
import sys

from utf8_alphabet_build import source,sha256,WORK
from utf8_fused_verify import verify as scorer,require,load

PINS={
    "utf8_sample_repeat.json":"e2c5cbe3fee3ee586af5334d136890a818da2b28a564d71394314c332532a0f5",
    "utf8_alphabet.hepta":"8d965575539d74e3aa1b64805019a7422b8aab3dc0c8c5af5400a950c5aaea4a",
    "utf8_alphabet_build.json":"70bdacaef4ae08eb3fbe54c6a6ee2818db217b93e2569090275646e8ee70b9ee",
    "utf8_alphabet_build.py":"c94d85a2b33164b1303d5cc090571a8645ea9866033e5bd35f2cb6fcede6793c",
    "utf8_alphabet_check.json":"d88cd0e5b8f04000494db8e2fdb48c7c712803d0783f8a84310176a1ddc9356c",
    "utf8_alphabet_trial.json":"61aa786f2109c2f57c88ff5b85f0f7ba6e35daf2f94a734b3e773e1fd53b508e",
    "utf8_alphabet_trial.py":"364b1fa1485addb9d0f69a90a052ad482dc67c14f18178e06b03e554f6bfdd91",
    "utf8_sample.hepta":"61efe8c03f6659632c8b35941560ca9ef89fb6b7cfc965b90e3a929b3378bd96",
    "utf8_sample.py":"4bc07556d1a1083f7a903e07170edee2e37eba395a0ac541bf316022ec6a5d3f",
    "utf8_sample_build.json":"1f9a74d86ccd7bb6184fbdaf2a68061986ac4b8119ee0c8a3df0d97b281d97ee",
    "utf8_sample_check.json":"f014b2b92aceaca851e70ab6b2512c9303eb4fa10b0ccdf8e05f5d8d63ad0f71",
    "utf8_sample_check.py":"9ca80c6fae3ee3ca8e84e83949a00d1530675bb8fd15d41f7c01c90a37f7e13a",
    "utf8_sample_trial.json":"29726d6b0377909070da48f94591f12f6b96404b35ed0a25c305c1a02616101a",
    "utf8_sample_trial.py":"8f1d6a3d6011dc5bd6214fe6affde9b2df04a1c1c23cce3811dc18cd62c12db2",
}


def inspect(a,image):
    require(a["image"]==image and (a["seed"],a["span"],a["requests"])==(528251,48,64),"run")
    rng=Random(a["seed"])
    draws=[2**52+rng.getrandbits(52) for _ in range(a["span"]*a["requests"])]
    expected=sha256(json.dumps(draws,separators=(",",":")).encode()).hexdigest()
    require(a["draws"]==expected and a["held"]==a["reference"]["digest"]
            and a["test_count"]==1863,"test identity")
    require(set(a["runs"])=={"main","alt","shuffle"},"arms")
    for k,v in a["runs"].items():
        ns=v.pop("elapsed_ns")
        require(type(ns) is int and ns>0 and v["mode"]==int(k=="alt"),"clock and mode")
        require(0<=v["extra"]<=len(draws)<=v["visits"]<=10*len(draws),"history")
        w=v["stats"]
        require(0<=w["controls"]<=w["codepoints"]<=len(draws) and
                all(0<=w[f]<=64 for f in ("printable","repeated","distinct","with_letters")),
                "characters")
        require(len(w["windows"])==4,"window counts")
        for width in (2,4,8,12):
            x=w["windows"][str(width)]
            # Each sample contains at least 12 scalars in exactly 48 bytes.
            require(x["total"]==w["codepoints"]-64*(width-1)
                    and 0<=x["copied"]<=x["total"]-x["held_only"]<=x["total"]
                    and 0<=x["unique"]<=x["total"],"windows")
    return a


def verify(*reports):
    require(len(scorer())==2,"paired scorer")
    pinned={k:load(k,pin) for k,pin in PINS.items()}
    require(WORK==43460800 and sha256(source().encode()).hexdigest()==
            "9fff471857a955e55266d75cad40c43b89d459898e777dddefd20f163bdb2812","trie")
    require(len(reports) in (0,2),"both reports required")
    original=json.loads(Path(__file__).with_name("utf8_fused_trial.json").read_bytes())
    trials=[]
    for j,name in enumerate(("sample","alphabet")):
        stem="utf8_"+name
        build=pinned[stem+"_build.json"]["native"]
        tests=pinned[stem+"_check.json"]
        img=build["artifact_sha256"]
        require(img==tests["image"] and build["fallback_used"] is False
                and build["python_emitter_used"] is False,"build")
        require(tests["base" if j else "old"]==original["image"],"reference")
        require([sum(t[k] for t in tests["tests"]) for k in ("draws","branches","events")]
                ==([144,2208,15530] if j else [64,6758,42418]),"counterfactuals")
        require((tests["errors"]==[3,1,2,3] if j else tests["rejected"]=={"1":6,"2":9}),"refusals")
        t=inspect(pinned[stem+"_trial.json"],img)
        trials.append(t)
        if not j:
            require(t==inspect(pinned["utf8_sample_repeat.json"],img),"historical reproduction")
        if reports:
            fresh=inspect(json.loads(reports[j].read_bytes()),img)
            require(fresh==t,"fresh run")
    a,b=trials
    require(all(a[k]==b[k] for k in ("draws","held","train","reference")),"inputs")
    for plan in a["runs"]:
        x,y=(d["runs"][plan] for d in trials)
        require(x["source"]==y["source"] and x["frame"]==y["frame"]
                and (x["source"]==original["training"])==(plan!="shuffle"),"paired frame")
    return [[r["runs"][p]["stats"]["printable"] for p in ("main","alt","shuffle")] for r in trials]


if __name__=="__main__":
    print(verify(*map(Path,sys.argv[1:])))
