"""Aggregate audit of the hidden-loss bounds, immutable reference and paid dictionary controls."""
from verify_spoken import read, sources, require
from verify_tower import close

Q = 1 << 24


def verify():
    for phase in ("training","evaluation"):
        d = read("sure-edit-"+phase+".json")
        sources(d)
        require(d["n"] == 8 and d["phase"] == phase and d["off_mask_errors"] == [0]*3)
        require(d["checks"] == dict(words=152, feedback=64, states=72, leaves=584, orders=1224))
        require(d["against_signal"]["requested"] == 24 and d["against_signal"]["changed"] == 0 and
                0 <= d["against_signal"]["units"] < 24*Q)
        n = 0
        for heads in d["counts"].values():
            for r in heads:
                require(r["offers"] == 136 and 0 <= r["moved"] <= r["nontrivial"] <= 136 and
                        0 <= r["zero"] <= r["partial"] <= 136 and
                        Q*(136-r["partial"]) <= r["units"] <= Q*(136-r["zero"])-(r["partial"]-r["zero"]))
                n += r["offers"]
        require(n == d["checks"]["orders"])
        earlier = read("terminal-edit-"+phase+".json")["summaries"]["base"]
        raw = read("ticks-"+phase+".json")["scores"]
        for k,v in d["summaries"].items():
            for metric in ("fee", "stop"):
                close(v[metric], earlier[metric])
            a = d["pairs"][k]
            for obj, s in a["contrast"].items():
                close(v[obj]["ce"]-earlier[obj]["ce"], s["change"])
                close(v[obj]["mean"]-earlier[obj]["mean"], s["mean"])
                if k in d["minimum"]:
                    price = d["minimum"][k]["direct" if obj=="hard_direct" else "tree"]
                    require(price >= 0. and s["worst"]+2.e-12 >= price and s["losses"] == 0)
            for task,head in (("tree","quality"),("direct","initial")):
                z = a[task]
                close(v[head][0],earlier[head][0])
                for x,y,w in zip(v[head],earlier[head],z["quality_change"],strict=True):
                    close(x-y,w)
                    if k in d["minimum"]:
                        require(w >= -2.e-12)
            rec = d["with_dictionary"][k]
            close(rec["ce"]-raw["signal_fixed"]["ce"],rec["vs_signal"]["change"])
        close(d["with_dictionary"]["input_full"]["ce"], raw["copy_fixed"]["ce"])
        close(d["with_dictionary"]["signal_full"]["ce"], raw["signal_fixed"]["ce"])
        print(phase,n,"blind orders",d["minimum"]["edit_sure"])


if __name__ == "__main__":
    verify()
