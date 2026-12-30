"""Deterministic equivalence audit. Only a pinned view of two previously seen partitions."""
from collections import Counter
from hashlib import sha256
import argparse
import ctypes
import json
import itertools
from pathlib import Path
import random
import sys
import unicodedata
import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from action_stream import stream as s
from bilingual.evaluate import load
from action_stream.rules import INDEX,select_programs
from bilingual.lex import tokens


def check(ok,label):
    if not ok:
        raise ValueError(label)


def digest(data):
    return sha256(data).hexdigest()


def source():
    return {name:digest((HERE/name).read_bytes()) for name in ("stream.py","rules.py","audit.py")}


def verify_unicode():
    # Also check that Hangul Jamo composition cannot enter the chosen safe boundary set.
    check(all(not s._simple(chr(i)) for i in range(0x1100,0x1200)),"Hangul")
    check(all(not unicodedata.decomposition(chr(i)) and not unicodedata.combining(chr(i))
              for i in itertools.chain(range(128),range(0x3400,0xa000))),"starters")
    check(all(s._simple(chr(a)) and s._simple(b) for a,b in s.SCRIPT.items()),"translation")
    for i in range(0x110000):
        d=unicodedata.decomposition(chr(i))
        if d and d[0]!="<" and len(d.split())==2 and s._simple(chr(int(d.split()[1],16))):
            v="".join(chr(int(x,16)) for x in d.split())
            check(unicodedata.normalize("NFC",v)!=chr(i),"unsafe split")
    probes=["", "wake me at １１:０５","coﬀee","請查詢我的會議","A\u0301Ｂ４３",
            "x\ufe0f🙂\u0301","123"+"4"*10000,"XY"*8192,"tñu ß I\u0307",
            "각雨", "!\u0301\u0328?","z"+"\u0301"*96]
    strict_rejected=0
    for text in probes:
        want=[s.symbol(k) for k in tokens(text.translate(s.SCRIPT))]
        check(list(s.token_source(text))==want,"compatibility")
        try:
            result=list(s.token_fragments(iter(text)))
        except ValueError:
            strict_rejected+=1
            continue
        check(result==want,"fragment normalization")
    check(strict_rejected==1,"strict overflow")
    return dict(version=unicodedata.unidata_version,checked=0x110000,
                synthetic=len(probes),strict_overflow=strict_rejected)


def inspect(text,offset,all_prefixes=True):
    reference=tokens(text.translate(s.SCRIPT))
    blocksize=1+offset%11
    parts=(text[i:i+blocksize] for i in range(0,len(text),blocksize))
    stats={}
    z=list(s.token_fragments(parts,stats=stats))
    check(not stats["fallback"] and z==list(map(s.symbol,reference)),"lexical equivalence")
    core=s.Stream()
    cut=offset%(len(z)+1)
    changed=steps=0
    previous=-1
    for j in range(len(z)+1):
        if j==cut:
            record=core.checkpoint()
            core=s.Stream.restore(record)
            check(record==core.checkpoint(),"checkpoint identity")
        if j==len(z):
            break
        core.push(z[j])
        if all_prefixes:
            prefix=s.f.encode(" ".join(reference[:j+1]))
            target=s.f.choose(prefix,s.f.infer(prefix,"clock"),s.WEIGHTS)
            actual=core.decision()
            check(actual==target,"causal prefix")
            if j and previous!=actual:
                changed+=1
            previous=actual
            steps+=1
    x=s.f.encode(text)
    replay=np.asarray(list(core.replay(s.token_source(text))))
    check(np.array_equal(x,replay),"replayed evidence")
    score=s.f.infer(x,"clock")
    target=s.f.choose(x,score,s.WEIGHTS)
    check(core.decision()==target,"one-pass prediction")
    direct=core.scores_if_unvetoed()
    if direct is not None:
        check(np.array_equal(direct[0],x.max(axis=0)),"role maxima")
        check(direct[1].tobytes()==score.tobytes(),"seven scores")
    else:
        check(target==-1 and x[:,6].max()==16,"veto")
    result,pool=s.replay_result(s.summarize(s.token_source(text)),s.token_source(text))
    check(result==target and pool.tobytes()==score.tobytes(),"two passes")
    return dict(tokens=len(z),checked_prefixes=steps,transitions=changed,decision=target,
        lanes=core.max_lanes,work=core.work,checkpoint=len(core.checkpoint()),
        veto=int(direct is None),raw_calls=len(x)*378)


def known(rows):
    report=Counter()
    guesses=[]
    lanes=Counter()
    largest=0
    for i,(_,text,_) in enumerate(rows):
        metrics=inspect(text,i)
        guesses.append(metrics.pop("decision"))
        largest=max(largest,metrics.pop("checkpoint"))
        lanes[metrics.pop("lanes")]+=1
        report.update(metrics)
    n=len(rows)
    check(len(guesses)==2974,"row count")
    return dict(n=n,max_checkpoint=largest,max_lanes=max(lanes),
        histogram={str(k):v for k,v in lanes.items()},
        direct_score_checks=n-report["veto"],extra_vetoes=report["veto"],
        tokens=report["tokens"],prefixes=report["checked_prefixes"],
        adjacent_decision_changes=report["transitions"],parent_native_calls=report["raw_calls"],
        bank_native_calls=378*report["work"],predictions=digest(np.array(guesses,dtype="i1").tobytes()))


def counterexamples():
    results=[]
    for n in (3,8,32,128,512):
        prefix=["when","alarm"]+["z"]*(n-3)
        a=" ".join([*prefix,"z"])
        b=" ".join([*prefix,"cancel"])
        x,y=s.f.encode(a),s.f.encode(b)
        check(x[0,3]==16 and y[0,3]==8,"past evidence")
        shared=s.Stream().feed(prefix)
        resume=shared.checkpoint()
        qa=s.Stream.restore(resume).push("z")
        qb=s.Stream.restore(resume).push("cancel")
        check(qa.decision()==0 and qb.decision()==2 and shared.decision()==0,"late cue fork")
        check(s.predict_twice(a)==0 and s.predict_twice(b)==2,"fork replay")
        try:
            list(qb.replay(s.token_source(a)))
        except ValueError:
            pass
        else:
            raise ArithmeticError("replay corruption undetected")
        results.append(dict(n=n,prefix=n-1,first_query=[int(x[0,3]),int(y[0,3])],
                            decisions=[qa.decision(),qb.decision()],common_checkpoint=len(resume)))
    trigger=s.f.encode("never z z cancel alarm")
    absent=s.f.encode("never z z z cancel alarm")
    check(trigger[0,6]==16 and absent[0,6]<16,"negative lookahead")
    return dict(future=results,negation_offset_three=int(trigger[0,6]),negation_offset_four=int(absent[0,6]))


def structural():
    # Group presence is global. Check arbitrary masks as well as observed text.
    rng=random.Random(909071)
    keys=tuple(INDEX)
    sweeps=[set(),set(keys)]
    for a in keys:
        sweeps.append({a})
        sweeps.append(set(keys)-{a})
    for _ in range(4096):
        probability=rng.random()
        sweeps.append({k for k in keys if rng.random()<probability})
    for seen in sweeps:
        select_programs(seen)
    item=s.Stream()
    checks=0
    for token in (None,"Mixed","two tokens","明天","",b"a"):
        try:
            item.push(token)
        except ValueError:
            checks+=1
    try:
        s.Stream().feed(["a"]*513)
    except ValueError:
        checks+=1
    raw=item.checkpoint()
    try:
        s.Stream.restore(raw[:-1]+bytes([raw[-1]^1]))
    except ValueError:
        checks+=1
    check(checks==8,"boundary")
    words="when alarm set reminder remove meeting tomorrow dinner plans event invite activity weather how hot is it".split()
    long_cases=[]
    for i,n in enumerate((1,7,16,17,64,128,256,511,512)):
        t=" ".join(itertools.islice(itertools.cycle(words),n))
        long_cases.append(inspect(t,i+1,False))
    return dict(masks=len(sweeps),rejections=checks,synthetic=long_cases,
                max_lanes=len(s.COLUMNS),lane_counts=list(map(len,s.TABLES)),
                longest_address=s.WINDOW,maximum_symbol=s.LENGTH+1,
                native_bytes_per_lane=ctypes.sizeof(item.lanes[0].core._state)+item.lanes[0].core._out.nbytes,
                assignment_bytes=item.ids.nbytes,compiled_table_bytes=s.CANDIDATES.nbytes)


def run(view):
    data=load(view)
    check(set(data)=={"en-US","zh-CN"},"source")
    record=dict(version=s.VERSION,source=source(),unicode=verify_unicode(),logic=structural(),
                cases=counterexamples(),known={},executed=False,authority="DENY_ALL")
    for loc in ("en-US","zh-CN"):
        record["known"][loc]=known(data[loc])
        print(loc,record["known"][loc],flush=True)
    return record


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("view",type=Path)
    parser.add_argument("--save",action="store_true")
    args=parser.parse_args()
    raw=(json.dumps(run(args.view),indent=1,sort_keys=True,allow_nan=False)+"\n").encode()
    output=HERE/"RESULTS.json"
    if args.save:
        with output.open("xb") as f:
            f.write(raw)
    else:
        check(output.read_bytes()==raw,"replay mismatch")
    print(output.name,digest(raw))
