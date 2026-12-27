"""Synthetic transport test, never accepted as a Rust execution."""
from hashlib import sha256
import os
import sys

k,a=os.environ["HEPTA_PUBLISHED_TEST_SAMPLE"].split()
s=1<<32
q=s//3


def h(suffix):
    return sha256((k+suffix).encode()).hexdigest()


def query(tag,name,p,kept):
    print("SAMPLE",k,tag,name,h(tag),p,q,str(kept).lower(),flush=True)
    label=sys.stdin.readline().strip().split()
    if label[:4]!=["VALUE",k,tag,h(tag)]:
        raise ValueError("unexpected response")
    return label[4]


b=query("B","forecast."+h("forecast"),int(a)*s,False)
decision=a!=b
p=q if decision else int(a)*s
run="use."+h("use")
y=query("C",run,p,decision)
print("FROZEN","sample."+k,int(a)*s,run,h("C"),p,q,int(y)*s,str(decision).lower())
print("RECOVERED",k,h("receipt"),"kept" if decision else "used")
print("ECHO-END")
