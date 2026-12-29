#!/usr/bin/env python3
"""Offline verification of the public Chain source mapping and two-tensor receipt."""
import argparse
import hashlib
import json
from pathlib import Path
D=Path(__file__).resolve().parent
BASE="538f5baf08762f5d5a1ca34b44334ee6a2001b1b"
PREFIX="trillionnium/crates/trnm-data-availability/"


def need(ok, why):
    if not ok:
        raise ValueError(why)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def git(kind, body):
    return hashlib.sha1(kind + b" " + str(len(body)).encode() + b"\0" + body).hexdigest()


def doc(name):
    return json.loads((D / name).read_bytes())


def rebuild(entries):
    result = {}
    for name in sorted(entries, key=lambda x: (x.count("/"), len(x)), reverse=True):
        data = []
        for leaf, (mode, obj) in entries[name].items():
            raw = leaf.encode()
            key = raw + (b"/" if mode == "40000" else b"")
            child = name + leaf + "/"
            if child in entries:
                need(mode == "40000", "directory mode")
                obj = result[child]
            data.append((key, mode.encode() + b" " + raw + b"\0" + bytes.fromhex(obj)))
        result[name] = git(b"tree", b"".join(x[1] for x in sorted(data)))
    return result[""]



def validate():
    proof=doc("siblings.json")
    record=doc("sources.json")
    need(rebuild(proof)==record["tree"]==record["build"]["tree"]==BASE,"public tree")
    need(record["build"]["commit"]=="0992ec708fa08ade6a2128e21262f88a0f714e35","revision")
    for path,obj in record["files"].items():
        folder,name=path.rsplit("/",1)
        need(proof[folder+"/"][name][1]==obj,"witness path")
        if path.startswith(PREFIX+"tests/"):
            sample=(D/"reference"/path[len(PREFIX):]).read_bytes()
            need(git(b"blob",sample)==obj,"official test")
    pins=doc("pins.json")
    need(sha((D/"reader.rs").read_bytes())==pins["source"]=="57df90448c1dc254d383bc46ea373320dfadccf3466364703ba43200041f7eff","reader")
    need(pins["binary"]=="40b54a25b0c7c3746ddc79162fd0c24ce628c8067a9f866e3461bea8cfe869d8","program receipt")
    need(sha((D/"pipes.py").read_bytes())=="cbbf9abb96575433f640a0cbb319b7913db858433acce4ed04dfc2c858a7f799","pipe control")
    need(sha((D/"fixture.py").read_bytes())=="f76c62e59cdffb08ef6567cd21d2d9bd79f9f58931e663246cf7d682aea1ed56","fixture")
    statuses=doc("commands.json")
    need([statuses[k]["rc"] for k in ("lib91","read01","read02","read03")]==[0,1,1,0],"build history")
    need("--release" in statuses["lib91"]["argv"] and "--locked" in statuses["lib91"]["argv"]
         and "--offline" in statuses["lib91"]["argv"] and "-Cstrip=symbols" in statuses["read03"]["argv"],
         "build mode")
    need("Finished" in (D/"cargo.log").read_text(),"cargo output")
    sample=bytes.fromhex((D/"reference/tests/fixtures/safetensors_080/tensors.hex").read_text())
    need(len(sample)==172 and sha(sample)=="fda498db4b4a3683ff5df5116f1302b863bf8d8c6a6a1afd3b3b52c002a3ffc2","sample")
    need(sha((D/"public.json").read_bytes())=="f1eb8a71ae5418c310cf31d1adf8616e27f7b46195ef4224ef28f6ce7ec64002","receipt")
    return sample

def run_fixture(folder,original=True):
    sample=validate()
    if original:
        need(doc("pins.json")==json.loads((folder/"pins.json").read_bytes()),"original pins")
    environment={}
    for name in ["pipes.py","fixture.py"]:
        exec(compile((D/name).read_bytes(),name,"exec"),environment)
    checked=environment["check_public"](folder,sample)
    need(checked==doc("public.json"),"two-tensor receiver")
    return checked

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--original",type=Path,help="directory with original stripped reader and pins.json")
    options=ap.parse_args()
    validate()
    if options.original:
        print("OK public native receiver",run_fixture(options.original.resolve()))
    else:
        print("OK public source and archived receipt only")

if __name__=="__main__":
    main()
