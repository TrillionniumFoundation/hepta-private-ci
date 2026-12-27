"""Separate sorting (host) from a six-word positive-support allocation (HIA)."""
from pathlib import Path
import json
from hia_source import ROOT, assembly, workload


def arguments(z,rank):
    if len(z)!=5 or not all(type(x) is int and 0<=x<=0xffffffff for x in [*z,rank]):
        raise ValueError("five unsigned losses and one unsigned rank")
    i,j,k = sorted(range(5),key=z.__getitem__)[:3]
    return [z[j]-z[i],z[k]-z[j],i,j,k,rank]


def source():
    head = """hia-asm.v1 hepta.hia.program.v6 ndu_sorted
fn sample(left:u32,right:u32,best:u32,next:u32,third:u32,rank:u32) -> (u32) effects() entry(entry)
block entry(left:u32,right:u32,best:u32,next:u32,third:u32,rank:u32)
  n4:u32 = const() {"value":4}
"""
    tail = assembly().split("  a_wins:bool",1)[1]
    for i,word in enumerate(("best","next","third")):
        tail = tail.replace(f"lip{i}i{i}",word)
    return head+"  a_wins:bool"+tail


def sorted_workload():
    data = workload()
    for c in data["cases"]:
        c["function"] = "sample"
        c["arguments"] = arguments(c["arguments"][:5],c["arguments"][5])
    return data


if __name__ == "__main__":
    (ROOT/"sample.hia").write_text(source())
    (ROOT/"sorted_workload.json").write_text(json.dumps(sorted_workload(),separators=(",",":"))+"\n")
