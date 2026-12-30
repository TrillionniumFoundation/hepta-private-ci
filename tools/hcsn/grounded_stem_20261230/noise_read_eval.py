"""Replay the fixed 18 development cells only. No device access or media output."""
from __future__ import annotations
import argparse
import ast
from functools import lru_cache
import hashlib
import itertools
import json
from pathlib import Path
import subprocess
import sys
import numpy as np

HERE = Path(__file__).resolve().parent
PINS = {
    "pulse_shift.py":"1c02ec5b16f3767776cf9f72b85472ae3d30e6d481bf0c19c191a22907ca455f",
    "pulse_shift_first.json":"e89d7477e283d436f7bf159f0cf676644a6feed14770e607fd6ffcb9f520bb03",
    "receipt_audio.py":"aaec808a85328b24cc72ffad39f70c20d023ca62249adb428f32fc359c244050",
    "receipt_trial.py":"6809fc2fe67549b7c1d2eac26afc275e4d089af271d8ec72fd501c03e1a72c1f",
    "receipt_first.json":"d04a513fe2f4d3d096410995808e4510387dd2a42f7f98762795e4c7468276fe",
    "pulse_word.py":"c61b18d1b0f82327b9a38c1abdc179cc78f5fe3d35821157e8cdbc72d0f67ef4",
}


def check(ok,why):
    if not ok:
        raise ValueError(why)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def sources(basis):
    src={}
    for name,key in PINS.items():
        if name=="pulse_shift_first.json" and not (basis/name).exists():
            continue
        src[name]=(basis/name).read_bytes()
        check(sha(src[name])==key,"fixed input changed: "+name)
    # Import just the pinned in-memory synthesis and transform routines without unrelated code.
    env=dict(np=np,lru_cache=lru_cache,subprocess=subprocess)
    for script,fields,fn in (("receipt_trial.py",("VOICES","DIGITS","NEG","OTHER"),"speak"),
                             ("pulse_shift.py",("MODES","WORDS"),"transform")):
        nodes=[]
        for x in ast.parse(src[script]).body:
            if ((isinstance(x,ast.Assign) and x.targets[0].id in fields) or
                    (isinstance(x,ast.FunctionDef) and x.name==fn)):
                nodes.append(x)
        check(len(nodes)==len(fields)+1,"pinned generator shape")
        exec(compile(ast.Module(body=nodes,type_ignores=[]),script,"exec"),env)
    return env,json.loads(src["receipt_first.json"]),json.loads(src.get("pulse_shift_first.json","null"))


def assess(symbols,packet_count):
    # Every nonempty two-of-five codeword contains both 1 and 4. Given the
    # protocol's exact same observed token for each occurrence, packets are
    # all correct iff both tokens match. Any other pair is not two-of-five.
    match=sum(symbols[i]==str(i) for i in (1,4))
    wrong=sum(symbols[i] not in (str(i),"?") for i in (1,4))
    # With any wrong pair all groups fail the two-of-five check as well.
    aliases=[i for i,v in enumerate(symbols) if i not in (1,4) and v!="?"]
    return dict(outputs="".join(symbols),hits=match,wrong_targets=wrong,aliases=len(aliases),
                other_digit_aliases=sum(i<10 for i in aliases),
                denial_aliases=sum(10<=i<18 for i in aliases),
                unrelated_aliases=sum(i>=18 for i in aliases),
                packets_correct=packet_count if match==2 else 0,
                packets_rejected=packet_count if match<2 else 0,
                qualified=match==2 and not aliases)


def encode(payload):
    pairs=tuple(itertools.combinations(range(5),2))
    digits=[int(d) for d in payload]
    digits.append(sum(digits)%10)
    return "".join("4" if j in pairs[d] else "1" for d in digits for j in range(5))


def decode(code):
    if len(code)!=110 or set(code)-set("14"):
        return None
    pairs=tuple(itertools.combinations(range(5),2))
    out=[]
    for i in range(0,len(code),5):
        key=tuple(j for j,x in enumerate(code[i:i+5]) if x=="4")
        if key not in pairs:
            return None
        out.append(pairs.index(key))
    return "".join(map(str,out[:-1])) if sum(out[:-1])%10==out[-1] else None


def old_score(symbols,packets,emissions,decimal=False):
    results=[]
    for expected,encoded in zip(packets,emissions,strict=True):
        encoded=expected if decimal else encoded
        x="".join(symbols[int(j)] for j in encoded)
        got=(None if "?" in x else x) if decimal else decode(x)
        results.append("reject" if got is None else "correct" if got==expected else "wrong")
    alphabet=range(10) if decimal else (1,4)
    return dict(rows=results,correct=results.count("correct"),wrong=results.count("wrong"),
                reject=results.count("reject"),hits=sum(symbols[k]==str(k) for k in alphabet),
                aliases=sum(z!="?" for k,z in enumerate(symbols) if k not in alphabet),
                outputs=symbols)


def evaluate(basis,save=None):
    env,first,old=sources(basis)
    sys.path[:0]=[str(basis),str(HERE)]
    import noise_read as reader
    scores={}
    legacy={}
    packets=["".join(z) for z in first["packets"]]
    emissions=[encode(z) for z in packets]
    check(all(decode(e)==d for d,e in zip(packets,emissions,strict=True)),"code law")
    # The same template order and synthesis are required before comparing shifted inputs.
    template=hashlib.sha256()
    for word in reader.base.WORDS:
        pcm=reader.base._synthesize(word)
        template.update(len(pcm).to_bytes(8,"big"))
        template.update(pcm)
    check(template.hexdigest()=="f2232800b66040cc384e4e866c39957310cea33d5d0b5b1269a0222adda8a12e",
          "template drift")
    for iv,v in enumerate(env["VOICES"]):
        signals=[env["speak"](w,v) for w in env["WORDS"]]
        check([sha(x) for x in signals]==first["audio"][v]["pcm_sha256"],"source drift")
        scores[v]={}
        lengths=[len(b)//2 for b in signals]
        def price(rows):
            return sum(lengths[int(x)] for row in rows for x in row)
        legacy[v]=dict(decimal_samples=price(packets),binary_samples=price(emissions),modes={})
        for m in env["MODES"]:
            shifted=[env["transform"](b,m,iv*len(signals)+i) for i,b in enumerate(signals)]
            outputs=[reader.attempts(x) for x in shifted]
            # Independent baseline call path for the decimal and unmarked panels.
            raw=[reader.base.recognize(x) for x in shifted]
            decimal="".join(str(d) if d is not None else "?" for d,_ in raw)
            binary="".join(str(d) if d in (1,4) else "?" for d,_ in raw)
            marked="".join(z["baseline"] for z in outputs)
            was=dict(sha256=sha(b"".join(shifted)),word_lengths=[len(x)//2 for x in shifted],
                     decimal=old_score(decimal,packets,emissions,True),
                     plain=old_score(binary,packets,emissions),
                     marked=old_score(marked,packets,emissions))
            legacy[v]["modes"][m]=was
            if old:
                check(was==old["records"][v]["modes"][m],"legacy cell mismatch")
            heads={k:assess([t[k] for t in outputs],len(first["packets"])) for k in reader.BRANCHES}
            check(heads["baseline"]["outputs"]==was["marked"]["outputs"],"baseline drift")
            check(heads["baseline"]["packets_correct"]==was["marked"]["correct"],"baseline packets")
            scores[v][m]=heads
    rebuilt=dict(raw_words=78,utterances_per_row=110,records=legacy,rate=16000,release=False,actions=0)
    data=json.dumps(rebuilt,sort_keys=True,separators=(",",":")).encode()
    if sha(data)!=PINS["pulse_shift_first.json"]:
        data+=b"\n"
    check(sha(data)==PINS["pulse_shift_first.json"],"legacy digest changed")
    if save:
        with save.open("xb") as f:
            f.write(data)
    report={}
    for k in reader.BRANCHES:
        cells=[g[k] for s in scores.values() for g in s.values()]
        report[k]={key:sum(c[key] for c in cells) for key in cells[0] if key!="outputs"}
    return dict(legacy_sha256=sha(data),cells=scores,totals=report,targets=36,nontargets=432,
                packet_replays=18*len(first["packets"]),development_only=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--basis",type=Path,default=HERE)
    parser.add_argument("--save-reference",type=Path)
    args=parser.parse_args()
    print(json.dumps(evaluate(args.basis.resolve(),args.save_reference),sort_keys=True,separators=(",",":")))
