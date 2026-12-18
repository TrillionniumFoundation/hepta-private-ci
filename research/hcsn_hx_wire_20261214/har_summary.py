"""Cluster bootstrap by held-out person, averaged over training seeds first."""
import json
from pathlib import Path
import numpy as np


def main(study="har"):
    r = json.loads(Path("colab_"+study+".json").read_text())
    n = np.array(r["group_sizes"])
    assert n.sum()==2947 and len(n)==9
    rng = np.random.default_rng(7292)
    selections = rng.integers(len(n),size=(50000,len(n)))
    rows = r["trained"]+r["ridge"]
    def person(g):
        return np.mean([np.array(e[7])/n for e in g],axis=0)
    base = person([e for e in rows if e[0]=="hx"])
    out = {}
    for key in dict.fromkeys(e[0] for e in rows):
        g = [e for e in rows if e[0]==key]
        assert all(sum(e[7])==e[5] for e in g)
        assert sorted(e[1] for e in g)==[13,41,97]
        delta = base-person(g)
        obs = delta[selections].mean(1)
        out[key] = dict(parameters=g[0][2],median_s=float(np.median([e[3] for e in g])),
                        memory_MiB=float(np.median([e[4] for e in g])/2**20),
                        accuracy=float(np.mean([e[5] for e in g])/n.sum()),
                        person_avg=float(person(g).mean()),hx_minus_person=float(delta.mean()),
                        interval=np.quantile(obs,[.025,.975]).tolist(),ce=float(np.mean([e[6] for e in g])))
        if study=="har" and len(g[0])>8 and g[0][8] is not None:
            out[key].update(no_acc=float(np.mean([e[8] for e in g])/n.sum()),
                            no_gyro=float(np.mean([e[9] for e in g])/n.sum()))
        if study=="moments" and len(g[0])>10:
            out[key]["down"]=float(np.mean([e[10] for e in g])/(2947*128*16))
            assert all(0.05*7352<=q<=.95*7352 for e in g for q in e[9])
        if study=="har" and len(g[0])>10 and g[0][10] is not None:
            out[key]["down"]=float(np.mean([e[10] for e in g]))
    return out


if __name__=="__main__":
    import sys
    print(json.dumps(main(*sys.argv[1:]),indent=2,allow_nan=False))
