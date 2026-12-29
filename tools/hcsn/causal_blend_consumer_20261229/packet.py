"""Public, anonymous replay fixture. Pin paired HIA words and the distinct next requests."""
import argparse
import json
import struct
from pathlib import Path
import numpy as np
from frames import HERE, BLEND, STEM, WIDTH, c, need, sha, sources, index

KERNEL = "d9edc82d006eec77103d185ec55a47e0c3152e86e99d4fdbbd481c905163d866"
METHODS = ("four","jeffreys")


def wire(directory):
    rec, panels, _ = c.sources()
    next_rows, chosen = sources()
    scores = json.loads((BLEND/"RESULTS.json").read_bytes())["results"]
    native = json.loads((BLEND/"NATIVE.json").read_bytes())
    need(native["compiler"]["source_sha256"] == KERNEL,"native code")
    buf = bytearray(b"HCSNBM01"+bytes.fromhex(sha(index))+bytes.fromhex(KERNEL))
    prefixes = []
    for i in chosen:
        events=next_rows[i]["events"][:9]
        identities=sha(json.dumps([item[1] for item in events]).encode())
        buf.extend(bytes.fromhex(identities))
        buf.extend(bytes(item[2] for item in events))
        prefixes.append(identities)
    for tag in ("short","long"):
        cost, spans, _, _ = rec[tag,"0.1B"]
        buf.extend(bytes((cost,1+max(g for g,n in spans),len(spans))))
        for (group,n),bits in zip(spans,panels[tag],strict=True):
            need(n==len(bits)-(4 if cost==1 else 8), "warmup")
            buf.extend(bytes((group,len(bits))))
            buf.extend(np.packbits(bits,bitorder="little").tobytes())
    rows=[]
    for size,width in WIDTH.items():
        meta=json.loads((directory/(size+".json")).read_bytes())
        frames=bytes.fromhex((directory/(size+".hex")).read_text())
        path=STEM/"results"/size
        manifest=json.loads((path/"manifest.json").read_bytes())
        need(meta["f32_model"] == manifest["sha256"] and meta["selected_workflows"] == chosen
             and meta["frame_sha256"] == sha(frames) and len(frames)==3*9*28*4, "frames")
        actual=np.frombuffer(frames,dtype=">f4").reshape(3,9,28)
        with np.load(path/"panel.npz",allow_pickle=False) as z:
            need(np.array_equal(actual[:,:,8].astype(float),z["model"][chosen,:9]),"next p")
        with np.load(path/"weights.npz",allow_pickle=False) as z:
            pins=[sha(z["book"].tobytes()),manifest["tensors"][0][-1],sha(z["head"].tobytes()),
                  manifest["sha256"]]
        buf.extend(struct.pack(">H",width))
        for pin in pins:buf.extend(bytes.fromhex(pin))
        buf.extend(frames)
        for tag in ("short","long"):
            cost=rec[tag,"0.1B"][0]
            p=rec[tag,size][3] if (tag,size) in rec else c.supplement(size)
            buf.extend(p.astype(">f4").tobytes())
            side=c.experts(panels[tag],tag)
            for method in METHODS:
                key=method+"_half"
                entry=dict(name=size,tag=tag,method=method)
                for kind in ("fp32","q24"):
                    x,e=(c.encode(v,kind) for v in [p,side[method]])
                    raw=c.blend(x,e,kind,False)
                    q=c.project(x,raw,kind,cost)
                    pair=sha(np.column_stack((raw,q)).astype("<f4" if kind=="fp32" else "<i8").tobytes())
                    if kind=="q24":
                        need(pair==native["results"][tag][size][key]["pair_sha256"],"HIA drift")
                    archive=scores[kind][tag]["models"][size]["methods"]
                    base,new=archive["parent"],archive[key]
                    need(new["alarm_flips"]==0, "lost alert")
                    buf.extend(bytes.fromhex(pair))
                    buf.extend(struct.pack(">ddHH",base["brier"],new["brier"],new["fn"],new["fp"]))
                    entry[kind]=dict(pair=pair,brier=[base["brier"],new["brier"]],fn=new["fn"],fp=new["fp"])
                rows.append(entry)
    info=dict(frame_order=chosen,prefix_digests=prefixes,results=rows,packet=sha(buf),bytes=len(buf),
              source=sha(index),native=KERNEL,new_target_labels_used=0)
    return bytes(buf),info


def render(directory):
    binary,info=wire(directory)
    half=(len(binary)+1)//2
    files={"blend_a.hex":binary[:half].hex()+"\n","blend_b.hex":binary[half:].hex()+"\n",
           "PACKET.json":json.dumps(info,indent=2,allow_nan=False)+"\n"}
    return files,info["packet"]


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--create",action="store_true")
    p.add_argument("--frames",type=Path,default=HERE/"frames")
    a=p.parse_args()
    files,pin=render(a.frames)
    for name,data in files.items():
        if a.create:
            with (HERE/name).open("x") as f:f.write(data)
        need((HERE/name).read_text()==data,name)
        print(name,len(data),sha(data.encode()))
    print("binary",pin)
