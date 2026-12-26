"""Reconstruct threshold witnesses, exact bias anchors and the evaluation binding."""
from pathlib import Path
from hashlib import sha256
from fractions import Fraction as F
import argparse,sys,json,math,struct
from concurrent.futures import ProcessPoolExecutor

EXPECTED = "1ce4b1e72ea9fc54b4e60b681078cb2f4b86ab6d899843de9486376f32f882da"


def main():
    parser=argparse.ArgumentParser()
    for n in ("native","evidence","study"):
        parser.add_argument("--"+n,type=Path,required=True)
    a=parser.parse_args()
    sys.path.insert(0,str(a.study.resolve()))
    import study as s
    import envelope as env
    s.load(a.native,a.evidence)
    raw=(a.study/"separate.json").read_bytes()
    assert sha256(raw).hexdigest()==EXPECTED
    report=json.loads(raw)
    train=s.g.worlds.sample(*s.FIT,"ray-fit")
    with ProcessPoolExecutor(3) as pool:
        rows=[r for group in pool.map(env.inventory,train,chunksize=16) for r in group]
    expected=json.loads((a.study/"envelope.json").read_bytes())
    assert env.graph(rows)==expected["plan"]
    assert [[k,safe] for k,safe,a,gaps in rows]==json.loads((a.study/"thresholds.json").read_bytes())
    anchors=[]
    for b in s.g.BASE.network["b2"][:3]:
        q=F(float(b))*(1<<40)
        if q.denominator!=1 or abs(q)>(1<<40):
            raise ValueError("not a supported exact Q40 anchor")
        anchors.append(int(q))
    d=[report["metrics"][law]["selected"]["delta"] for law in s.g.ex.LAWS]
    gate=[math.floor(F(float(x["J"]))*10**12) for x in d]
    gate.extend(math.ceil(F(float(x["pooled_CVaR95"]))*10**12) for x in d)
    # Evidence bits: source identity and previous restore verified. This is
    # disclosed data, without all groups, priced costs or intact protection.
    gate.append(33)
    recorded=s.np.zeros((3,49))
    recorded[:,48]=-s.np.array(report["selected"])/s.SCALE
    body,receipt=s.g.codec.apply(s.g.E6,recorded,s.F(5,8))
    assert receipt==report["receipt"] and s.g.codec.restore(body,s.g.E6,receipt)==s.g.E6
    words=[struct.unpack("<q",struct.pack("<d",x))[0]
           for x in s.g.codec.decode(body)["network"]["b2"][:3]]
    print(json.dumps(dict(rows=rows,anchors=anchors,gate=gate,assessment=EXPECTED,
          expected_evaluated_words=words,
          candidate=report["receipt"]["edited"]["sha256"]),
          sort_keys=True,separators=(",",":")))


if __name__=="__main__":
    main()
