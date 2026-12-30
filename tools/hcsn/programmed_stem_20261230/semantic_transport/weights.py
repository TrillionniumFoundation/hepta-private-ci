"""Analytic role incidence, recurrence and readback. No natural-language data."""
from hashlib import sha256
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
VERSION = "hepta.intent.semantic.transport.v1"
ROLES = ("alarm", "calendar", "weather", "query", "set", "remove", "other")
PAIRS = ((0,3),(0,4),(0,5),(1,3),(1,4),(1,5),(2,3))
ARMS = ("full", "no_theta", "clock", "write_off", "read_off", "reset_pair", "reset_source",
        "no_inhibition", "no_self", "equal_self", "mismatch", "static", "transformer")


def parameters():
    K, P = [[0.]*7 for _ in range(7)], [[0.]*7 for _ in range(7)]
    O, A = [[0.]*7 for _ in range(7)], [[0.]*7 for _ in range(7)]
    for j,(o,a) in enumerate(PAIRS):
        O[j][o] = A[j][a] = 1.
        P[o][j], P[a][j] = .25, (1.25,1.,1.)[a-3]
        for i,(v,b) in enumerate(PAIRS):
            K[j][i] = ([.25,.5,.375][o] if j==i else
                       -1/16 if o==v else -1/32 if a==b else 0.)
    return {"version":VERSION, "roles":ROLES, "legal_pairs":PAIRS, "controls":ARMS,
            "clock":[.35,.90], "initial":[.5,.5], "input":.8, "return":.65,
            "slope":16., "threshold":.5, "product_gain":2., "object":O, "action":A,
            "K":K, "P":P, "current":.81, "theta":.19, "peak":.72, "total":.28, "early":.08,
            "equal_self":.375, "mismatch":"read edge j from (j+1) mod 7",
            "inputs":{
                "bilingual/WEIGHTS.json":"7a5d7ff05a61651a626dde4a2ba3589ddb9e90cf43972a922dd6edacb6b94d99",
                "bilingual/lex.py":"adbc9d21c015fc1290cf5b77d181aa58568ff3ff6efd2efecdb2564f1a8b7c87",
                "bilingual/cell.py":"b865c59baf8924b34247c575e193babc31fa366619788104c7a23f65144e1935",
                "bilingual/evaluate.py":"39720e07a440782c26681ac25e31dd6ea6d6e9ee6c1b3a30c66f41f956b6fa47",
                "bilingual/SOURCE.json":"22612a14dbb0f1b7f2b01786815e645bbac4070ba4157c38e51e8667537f8dbb",
                "depth_transport/batch.py":"1673f8ba317e3db86007aadcca0099f15718947d42ebf8d856fb8d9db44c8d85",
                "intent_control/transformer.py":"517977736fc17a999d437a7dfe6301178b155af8c291c67e5e84657b2311c99f"}}


def encoded():
    return (json.dumps(parameters(), indent=2, allow_nan=False, sort_keys=True)+"\n").encode()


def load():
    raw = (HERE/"WEIGHTS.json").read_bytes()
    if raw != encoded():
        raise ValueError("weight mismatch")
    p = json.loads(raw)
    for name, key in p["inputs"].items():
        if sha256((HERE.parent/name).read_bytes()).hexdigest()!=key:
            raise ValueError(name)
    return p


if __name__ == "__main__":
    with (HERE/"WEIGHTS.json").open("xb") as f:
        f.write(encoded())
