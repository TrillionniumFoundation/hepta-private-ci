"""Offline accounting, canonical digest examples and numerical comparisons."""
from argparse import ArgumentParser
from fractions import Fraction
from hashlib import sha1, sha256
from itertools import product
from pathlib import Path
from struct import pack
import json
import re

P = Path(__file__).resolve().parent
HEAD = "3d15d49fd56e5d20957f05c3a8882fa4881605c2"
INDEX = "43803ca8ba56ed710ea536ecc8b59105df5c612708cc14679e26dfe61c14fc4e"
PAIR = "b3ad45de13ca41265c31c8d01c89191dc30bc5865585cb99a74f5f00815614c2"
PINS = {
    "exp370/temporal_trace_v2.rs": "193278fd1984edc1bfbc0a5577671e9a06748f92a5c6abe397d6b198638aafe8",
    "exp385/temporal_trace_anchored.rs": "5fad5731611366823a1406c27543a63f71237747d7d30aee506ad24f26aeae5b",
    "exp381/relaxation.rs": "689e9392f7453bda51fa0a21ae8c5fd8fcb4f1e16cf37a6c5752fef471696dbd",
}
EXPECTED = [
    "009938c4b4347722e5ea5a331613ec777bd890a3d4caf8fa60f6533a8d107a4c",
    "e95e52bc7491fb97cbc6b4a455c9e642c65d1af9062e3f7eb94df5ae7ea5a164",
    "6992058a4bd27fafc2aade21c8b64ac8afde9af0179ca5965a6bcd3c534031c6",
    "b58b0e64fae13d0675110d82d9f749ef24abb5508dc4f3f09e97b20bfd295513",
]
Q, H, U, S, F, MAX_TAU = 2**24, 2**27, 2**48, 2**102, 2**37, 86_400_000_000


def require(ok, name):
    if not ok:
        raise ValueError(name)


def digest(data):
    return sha256(data).digest()


def verify_sources(root):
    # Optional read-only check in the authorized workspace.
    local = root / "local388"
    index = (local/"index.json").read_bytes()
    require(digest(index).hex() == INDEX, "projected file index")
    files = [e for e in json.loads(index) if e["path"].startswith("codex-rs/")]
    require(len(files)==10 and sum(v["size"] for v in files)==107488, "source count")
    for f in files:
        b = (local/f["path"]).read_bytes()
        key = sha1(b"blob "+str(len(b)).encode()+bytes(1)+b).hexdigest()
        require(len(b) == f["size"] and key == f["sha"], "Git object")
    source = local/"codex-rs/hepta-neuron/src"
    tests = (source/"temporal_trace_v2_tests.rs").read_text()
    require(all(pin in tests for pin in EXPECTED), "upstream constants")
    for path,pin in PINS.items():
        require(digest((root/path).read_bytes()).hex()==pin, path)
    table = (source/"lib.rs").read_text()
    require("mod temporal_trace_v2;" in table and
            "pub use temporal_trace_v2::TemporalTraceConfigV2;" in table, "existing API")


def canonical():
    tag = b"hepta.cell.temporal-trace.config.v2"
    model = digest(b"head")+digest(b"normalizer")
    ids = pack(">3Q",1,1,MAX_TAU)
    config = digest(tag+model+ids+pack(">Q",37))
    htr2 = digest(tag+bytes([37])+model+ids)
    require(htr2 != config, "same number of fractional bits, independent identities")
    def state(parent,n,d):
        hidden = int(Fraction(d*F, MAX_TAU+1))
        binding = digest(digest(b"ndu")+digest(b"input")+pack(">qq",d,0))
        data = b"hepta.cell.temporal-trace.checkpoint.v2"+config
        data += digest(b"scope")+digest(b"objective")+digest(b"body")+parent+binding
        data += pack(">3Q",n,n,1)+hidden.to_bytes(16,"big",signed=True)
        return digest(data)
    first = state(bytes(32),1,0)
    pinned = [v.hex() for v in (config,first,state(first,2,Q),state(first,2,-Q))]
    require(pinned == EXPECTED, "independent V2 byte layout")
    return dict(upstream=pinned, htr2_truncate37_config=htr2.hex())


def compare():
    samples = 0
    corrections = 0
    edge = H*F
    for tau,dt,old,d in product(
        (1, 10, 65537, MAX_TAU), (1, 2, 3, 10, 1001, 2**32, 2**64-2),
        (-edge, -edge+1, -F-1, -1, 0, 1, F+1, edge-1, edge), (-H,-Q,-1,0,1,Q,H)
    ):
        y = d*F
        exact = int(Fraction(old*tau+y*dt,tau+dt))
        num = tau*(old-y)
        den = tau+dt
        q = int(Fraction(num,den))
        r = num-q*den
        base = y+q
        adjusted = base - (base>0 and r<0) + (base<0 and r>0)
        require(adjusted == exact and -edge <= exact <= edge, "signed complete quotient")
        samples += 1
        corrections += base != adjusted
    return dict(toward_zero_cases=samples, complete_value_corrections=corrections)


def keep(dt):
    v = Fraction((S//10)*dt,S)
    shifts = 0
    while v>Fraction(1,4):
        v /= 2
        shifts += 1
    z = Fraction(round(v*S),S)
    a = S
    for k in range(20,0,-1):
        a = round(S-z*a/k)
    for _ in range(shifts):
        a = round(Fraction(a*a,S))
    return a


def fixture():
    rows=[]
    for d in (Q,-Q,1,-1):
        coarse=int(Fraction(2*d*F,3))
        old=d*F//2
        split=int(Fraction(old+d*F,2))
        at = [round(Fraction(d*U*(S-keep(n)),S)) for n in (10,20)]
        rows.append(dict(drive=d, upstream_at_20us=[coarse,split],
                         upstream_q24=[int(Fraction(v,F)) for v in (coarse,split)],
                         anchored_at_10_and_20us=at, anchored_q24=[round(Fraction(x,U)) for x in at]))
    require([x["upstream_q24"][1] for x in rows] == [12582912,-12582912,0,0], "split V2")
    require([x["anchored_q24"][1] for x in rows] == [14506667,-14506667,1,-1], "split HTE5")
    return rows


def main():
    parser=ArgumentParser()
    parser.add_argument("--workspace",type=Path)
    args=parser.parse_args()
    test=(P/"temporal_trace_coexist.rs").read_bytes()
    require(digest(test).hex()==PAIR, "pair test")
    keys = re.findall(r"#\[test\]\s*fn (\w+)",test.decode())
    require(len(keys)==2, "two tests")
    if args.workspace:
        verify_sources(args.workspace)
    sizes = {w:dict(upstream_v2_bound=248+16*w, htr2_encoded=285+32*w,
                    hte5_encoded=317+26*w, hte5_external_rates=16*w) for w in (1,151,247,248,256)}
    report = dict(upstream=HEAD, index_sha256=INDEX, sources=PINS, test_sha256=PAIR, keys=keys,
                  checks=compare(), canonical=canonical(), lengths=sizes, fixture=fixture(),
                  scope="reference only; native outcomes require a separate execution receipt")
    print(json.dumps(report,sort_keys=True,indent=2))


if __name__ == "__main__":
    main()
