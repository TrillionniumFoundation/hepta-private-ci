"""Independent single-machine numerical replay. Does not manufacture device runs."""
import json
import lzma
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import numpy as np

from federated_peer import compile_worker,compute,merge
from federated_verify import check_case,digest
from prefix import HERE,require


def repeat(folder):
    info = json.loads((HERE/"pfed.json").read_text())
    ref = json.loads((HERE/"fedref.json").read_text())
    packets = {}
    with TemporaryDirectory() as local:
        home = Path(local)
        exe = home/"stats"
        compile_worker(HERE/"federated_stats.cc",exe)
        def materialize(stem,entry,path):
            buf = (folder/(stem+".xz")).read_bytes()
            require(len(buf)==entry["xz"] and digest(buf)==entry["archive"],"compressed input")
            raw = lzma.decompress(buf)
            require(digest(raw)==entry["raw"] and len(raw)==entry["size"],"input")
            path.write_bytes(raw)
        materialize("table",info["table"],home/"table")
        for i in range(4):
            materialize(f"part{i}",info["part"][i],home/"part")
            packets[i],note = compute(exe,home,info,i)
            require(note["stats"]==ref["parts"][i] and packets[i]==(folder/"ref"/f"stats{i}").read_bytes(),
                    "statistics")
    cards,rec = merge(packets,info,ref["parts"])
    report = {}
    with np.load(folder/"ref"/"words.npz",allow_pickle=False) as p:
        for k,z in cards.items():
            group,d = k.split("_")
            data = sum(np.frombuffer(x,"<i8") for j,x in packets.items() if group!=f"drop{j}")
            x = p[k]
            m = rec["models"][k]
            require(m["digest"]==ref["models"][k]["digest"]==digest(x.astype("<i8").tobytes()),"model")
            check_case(data,k,int(d),x,m,z,x.tolist())
            report[k] = m["digest"]
    print(json.dumps(report,sort_keys=True))


if __name__=="__main__":
    repeat(Path(sys.argv[1]))
