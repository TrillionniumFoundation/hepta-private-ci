"""Offline source, compiler, pinned result and differential replay check."""
from hashlib import sha256
import json
from pathlib import Path
import sys


def require(flag,name):
    if not flag:
        raise ValueError(name)


def load(name,pin):
    data=Path(__file__).resolve().with_name(name).read_bytes()
    require(sha256(data).hexdigest()==pin,name)
    if name.endswith(".json"):
        return json.loads(data)


def verify(replay=None):
    load("utf8_switch.hepta","e69631f0049edd060332abfa554dddd23d51562b32f14d720671fee6270c23b6")
    for name,pin in (
        ("utf8_native_switch.py","06d5b3ec4826a8bfeb4a2a8dcf08657dbe9d92735e3fb8ae843be27946d80590"),
        ("utf8_native_switch_trial.py","23457157e67fb23bf863627a1f25ec24389815975911043a07bafa6d971b4c61"),
        ("utf8_native_switch_tests.py","68a0433752226bb2e3b0a0dd54d037c656135d29723c609a41f28a7c9f63b39e")):
        load(name,pin)
    ctl=load("utf8_switch_control.json","3a88b0763218faf1911154dfab515c04a9f416c04cf6974c601599e5ca8aba75")
    built=load("utf8_native_switch_build.json","1370b7acaa5a10875a25d17d6235f2ae2465f04a616748ab661f28753e2dcc1b")
    sample=load("utf8_native_switch_tests.json","a383e704f30e990453d00b89e2128b0d784dfb929323dae2ed52b775c1aa54e1")
    results=load("utf8_native_switch_trial.json","149c2f6623f716b6034c6a04fa18c2a32d7e8a4c9489dac81b0b62bfdd0844c1")
    n=built["native"]
    require(n["artifact_sha256"]==results["image"]==sample["image"] and
            n["fallback_used"] is False and n["python_emitter_used"] is False,"native")
    require(len(sample["valid"])==14 and sample["rejected"]=={"1":6,"2":137,"3":1},"cases")
    def check(r):
        for i,mode in enumerate(("main","alt")):
            q=r["plans"][mode]
            old=ctl[mode]["metrics"]["frozen_vs_full_switch"]
            require(q["phrases"]==6940 and q["mode"]==i and q["visits"]==old["visits"]
                    and old["failures"]==(6,0)[i],"operating point")
            require(q["events"]==sum(q["gate_histogram"])==277154 and
                    len(q["gate_histogram"])==11 and 0<=q["extra"]<=sum(q["gate_histogram"][:10])
                    and q["events"]<=q["visits"]<=10*q["events"],"charges")
            require(all(0<=q[k]<1e-8 for k in ("max_base_error_bits","max_score_error_bits")),"loss")
            times=q.pop("native_ns")
            require(len(times)==11 and all(type(t) is int and t>0 for t in times),"timing")
        return r
    frozen=check(results)
    if replay is not None:
        require(check(json.loads(replay.read_bytes()))==frozen,"changed replay")
    return sum(q["events"] for q in frozen["plans"].values())


if __name__=="__main__":
    print(verify(*map(Path,sys.argv[1:])),"event comparisons")
