"""Prepare a fixed integer-only paired-Q30 feasibility program and workload."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import random

Q = 1 << 30
K = 10
I64_MIN, I64_MAX = -(1 << 63), (1 << 63)-1
EXPORT = "accept_paired_q30_20"


def valid_wire(values):
    return (
        isinstance(values, (list, tuple)) and len(values) == 1+6*K
        and all(type(v) is int and I64_MIN <= v <= I64_MAX for v in values)
    )


def reference(values):
    """Independent arithmetic oracle: reconstruct all 20 probability counts."""
    if not valid_wire(values) or values[0] != Q:
        return 0
    probabilities = []
    for j in range(K):
        a, d, la, ua, ld, ud = values[1+6*j:7+6*j]
        if not (la <= ua and ld <= ud and la <= a <= ua and ld <= d <= ud):
            return 0
        if (a+d) % 2 or (a-d) % 2:
            return 0
        plus, minus = (a+d)//2, (a-d)//2
        if not (0 <= plus <= Q and 0 <= minus <= Q):
            return 0
        probabilities.extend((plus, minus))
    return int(sum(probabilities) == Q)


def program():
    """Construct explicit primitive Core plus its compact assembly spelling."""
    params = [dict(name="mass", type="i64")]
    for j in range(K):
        params += [dict(name=f"{name}{j}", type="i64")
                   for name in ("a", "d", "la", "ua", "ld", "ud")]
    blocks = []
    entry = dict(id="entry", params=params, ops=[])
    blocks.append(entry)

    def emit(block, name, typ, opcode, args=(), attrs=None):
        block["ops"].append(dict(op=opcode, args=list(args), attrs=attrs or {},
                                out=[dict(name=name, type=typ)]))
        return name

    zero = emit(entry, "zero", "i64", "const", attrs={"value":0})
    scale = emit(entry, "scale", "i64", "const", attrs={"value":Q})
    negative = emit(entry, "negative_scale", "i64", "const", attrs={"value":-Q})
    flag = emit(entry, "mass_ok", "bool", "compare.eq", ("mass", scale))
    for j in range(K):
        a, d, la, ua, ld, ud = [f"{name}{j}" for name in ("a","d","la","ua","ld","ud")]
        conditions = [
            ("compare.ge",a,zero), ("compare.le",a,scale),
            ("compare.ge",d,negative), ("compare.le",d,scale),
            ("compare.le",la,ua), ("compare.le",ld,ud),
            ("compare.ge",a,la), ("compare.le",a,ua),
            ("compare.ge",d,ld), ("compare.le",d,ud),
        ]
        for i, (op, left, right) in enumerate(conditions):
            condition = emit(entry, f"guard_{j}_{i}", "bool", op, (left,right))
            flag = emit(entry, f"valid_{j}_{i}", "bool", "bool.and", (flag,condition))
    forwarded = [f"{name}{j}" for j in range(K) for name in ("a","d")]
    entry["term"] = dict(op="branch", cond=flag,
                        then=dict(target="pairs", args=forwarded),
                        **{"else":dict(target="reject", args=[])})
    pairs = dict(id="pairs", params=[dict(name="c_"+n,type="i64") for n in forwarded], ops=[])
    blocks.append(pairs)
    zero = emit(pairs, "pair_zero", "i64", "const", attrs={"value":0})
    one = emit(pairs, "pair_one", "i64", "const", attrs={"value":1})
    scale = emit(pairs, "pair_scale", "i64", "const", attrs={"value":Q})
    flag = emit(pairs, "initial_valid", "bool", "const", attrs={"value":True})
    total = zero
    for j in range(K):
        plus = emit(pairs, f"plus{j}", "i64", "int.add.checked", (f"c_a{j}",f"c_d{j}"))
        minus = emit(pairs, f"minus{j}", "i64", "int.sub.checked", (f"c_a{j}",f"c_d{j}"))
        for name, value in (("positive_plus",plus),("positive_minus",minus)):
            ok = emit(pairs, f"{name}{j}", "bool", "compare.ge", (value,zero))
            flag = emit(pairs, f"after_{name}{j}", "bool", "bool.and", (flag,ok))
        parity = emit(pairs, f"parity{j}", "i64", "bit.and", (plus,one))
        even = emit(pairs, f"even{j}", "bool", "compare.eq", (parity,zero))
        flag = emit(pairs, f"after_even{j}", "bool", "bool.and", (flag,even))
        total = emit(pairs, f"sum{j}", "i64", "int.add.checked", (total,f"c_a{j}"))
    normalized = emit(pairs, "normalized", "bool", "compare.eq", (total,scale))
    flag = emit(pairs, "accepted", "bool", "bool.and", (flag,normalized))
    pairs["term"] = dict(op="branch", cond=flag, then=dict(target="accept",args=[]),
                        **{"else":dict(target="reject",args=[])})
    for name, answer in (("accept",1),("reject",0)):
        block = dict(id=name, params=[], ops=[])
        emit(block, name+"_answer", "u64", "const", attrs={"value":answer})
        block["term"] = dict(op="ret", values=[name+"_answer"])
        blocks.append(block)
    fn = dict(name=EXPORT, params=params, returns=["u64"], effects=["trap"], entry="entry", blocks=blocks)
    core = dict(schema="hepta.hia.program.v6", module="paired_probability_q30_20261225",
                exports=[EXPORT], functions=[fn])
    declarations = lambda pp: ",".join(p["name"]+":"+p["type"] for p in pp)
    lines = ["hia-asm.v1 "+core["schema"]+" "+core["module"], "exports("+EXPORT+")",
             "fn "+EXPORT+"("+declarations(params)+") -> (u64) effects(trap) entry(entry)"]
    for block in blocks:
        lines.append("block "+block["id"]+"("+declarations(block["params"])+")")
        for op in block["ops"]:
            line = "  "+declarations(op["out"])+" = "+op["op"]+"("+",".join(op["args"])+")"
            if op["attrs"]:
                line += " "+json.dumps(op["attrs"],separators=(",",":"))
            lines.append(line)
        term = block["term"]
        if term["op"] == "ret":
            lines.append("  ret("+",".join(term["values"])+")")
        else:
            edge = lambda e:e["target"]+"("+",".join(e["args"])+")"
            lines.append("  branch "+term["cond"]+" "+edge(term["then"])+" "+edge(term["else"]))
    lines.append("end")
    return core, "\n".join(lines)+"\n"


def pack(probability, rng=None):
    wire = [Q]
    for j in range(K):
        a, d = probability[j]+probability[K+j], probability[j]-probability[K+j]
        bounds = (0,Q,-Q,Q) if rng is None else (
            a-rng.randrange(Q+1),a+rng.randrange(Q+1),
            d-rng.randrange(Q+1),d+rng.randrange(Q+1))
        wire.extend((a,d,*bounds))
    return wire


def workload():
    rng = random.Random(2026122510)
    rows = []

    def add(category, values, expected=None):
        result = reference(values)
        if expected is not None and result != expected:
            raise AssertionError("fixture contradicts integer specification")
        rows.append(dict(category=category, arguments=values, expected=result))

    for j in range(2*K):
        p = [0]*(2*K); p[j] = Q
        add("simplex_vertex",pack(p),1)
    uniform = [Q//(2*K)]*(2*K)
    for j in range(Q % (2*K)): uniform[j] += 1
    base = pack(uniform)
    add("balanced_counts",base,1)
    full_bounds = base[:]
    for j in range(K):
        full_bounds[3+6*j:7+6*j] = [I64_MIN,I64_MAX,I64_MIN,I64_MAX]
    add("valid_int64_bound_extrema",full_bounds,1)
    for value in (0,Q-1,Q+1,I64_MIN,I64_MAX):
        bad = base[:]; bad[0] = value; add("invalid_mass",bad,0)
    for j in range(K):
        for offset, extremes in ((1,(-1,Q+1,I64_MIN,I64_MAX)),(2,(-Q-1,Q+1,I64_MIN,I64_MAX))):
            for value in extremes:
                bad=full_bounds[:];bad[offset+6*j]=value;add("invalid_coordinate_extreme",bad,0)
        for offset in (3,5):
            bad=base[:];bad[offset+6*j:offset+6*j+2]=[1,0];add("reversed_interval",bad,0)
    pair = [0]*(2*K); pair[0]=pair[K]=Q//4; pair[1]=pair[K+1]=Q//4
    b = pack(pair)
    for d in (Q//2+2,-Q//2-2):
        bad=b[:];bad[2]=d;add("negative_reconstructed_probability",bad,0)
    bad=b[:];bad[2]=1;add("odd_pair_parity",bad,0)
    for delta in (-2,2):
        bad=b[:];bad[1]+=delta;add("wrong_total_mass",bad,0)
    for _ in range(256):
        cuts=[0]+sorted(rng.randrange(Q+1) for _ in range(2*K-1))+[Q]
        p=[cuts[i+1]-cuts[i] for i in range(2*K)]
        values=pack(p,rng)
        add("random_valid",values,1)
        for _ in range(6):
            bad=values[:];index=rng.randrange(1,len(bad))
            bad[index]=rng.choice([I64_MIN,I64_MAX,-Q-1,-1,0,1,Q,Q+1])
            add("random_parameter_mutation",bad)
    codecs = [base[:-1],base+[0],base[:],base[:],base[:],base[:]]
    codecs[2][1]=I64_MAX+1;codecs[3][2]=I64_MIN-1
    codecs[4][1]=True;codecs[5][1]=None
    assert all(not valid_wire(x) and reference(x)==0 for x in codecs)
    return rows, codecs


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--out",type=Path,required=True)
    args=parser.parse_args()
    args.out.mkdir(parents=True,exist_ok=False)
    core, assembly = program()
    rows, codecs = workload()
    (args.out/"kernel.hiaasm").write_text(assembly)
    (args.out/"candidate_program.json").write_text(json.dumps(core,sort_keys=True,separators=(",",":"))+"\n")
    raw=json.dumps(dict(cases=rows,codec_cases=codecs),sort_keys=True,separators=(",",":")).encode()
    (args.out/"WORKLOAD.json.gz").write_bytes(gzip.compress(raw,mtime=0))
    report=dict(schema="hepta.hcsn.paired-probability-q30.preparation.v1",pairs=K,classes=2*K,
                q30_mass=Q,abi=dict(export=EXPORT,parameters=["i64"]*(1+6*K),returns=["u64"]),
                source_operations=sum(len(b["ops"]) for b in core["functions"][0]["blocks"]),
                typed_cases=len(rows),accepted=sum(r["expected"] for r in rows),
                rejected=sum(1-r["expected"] for r in rows),codec_rejections=len(codecs),
                core_admitted=False,source_semantics_executed=False,native_executed=False,
                workload_uncompressed_sha256=hashlib.sha256(raw).hexdigest(),
                files={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in args.out.iterdir()})
    (args.out/"PREPARATION.json").write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps(report))


if __name__=="__main__":
    main()
