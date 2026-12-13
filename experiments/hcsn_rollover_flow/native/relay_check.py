"""Exact arithmetic for a two-window, two-input hard receiver using only comparisons."""
import hashlib
import itertools
import json
from fractions import Fraction as F
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def relay(a,b,c,d,lo,hi):
    # The two halves reduce separately. Composing their two truth tables
    # avoids the need to test 64**4 quadruples by sampling.
    first = lo>a or a>hi or lo>b or b>hi
    second = lo>c or c>hi or lo>d or d>hi
    return (first or second) and not(first and second)


def workload():
    values=[0,28,29,30,31,32,33,63]
    cases=[]
    for a,b,c in itertools.product(values,values,[28,29,32,33]):
        args=[a,b,c,31,29,32]
        cases.append(dict(arguments=args,expected=dict(status="returned",values=[relay(*args)]),
                          function="relay"))
    return json.dumps(dict(cases=cases,repetitions=1,schema="hepta.hia.agent.workload.v1",
                           warmup_iterations=0),separators=(",",":"))


def verify():
    rows=[json.loads(line) for line in (ROOT.parent/"moving/transport.jsonl").read_text().splitlines()]
    def get(k):
        return [F(i,10**15) for i in next(r[k] for r in rows if k in r)]
    q,Q=get("rest_quote")
    b,B=get("quoted_scale")
    assert get("quiet_time")[1]<959
    assert get("gap")[0]<16<get("gap")[1]
    assert get("decoded_quiet_upper")[1]<F(".005516")
    assert get("decoded_firing_lower")[0]>F(".0293743")
    small=(Q-b)*F(".005516")
    large=(q-B)*F(".0293743")
    # Envelope includes both analog measurement and any delivery error before rounding.
    for e,zero,step,lo,hi,width in [
        (F(".0005"),F("62.625"),F(1,32),29,32,6),
        (F(".00072"),F("63.5848")-7*F(".138"),F(".138"),7,7,4)]:
        left=zero+(lo-F(1,2))*step
        right=zero+(hi+F(1,2))*step
        assert (Q-large)*(1+e)<left<(q-small)*(1-e)
        assert (Q+small)*(1+e)<right<(q+large)*(1-e)
        # Full unstopped range, by the exponential enclosures in depth.certificate.
        from depth.certificate import certify
        cert=certify()
        assert F(str(cert["quote_min"]))>=F("62.785")
        assert F(str(cert["quote_max"]))<=F("64.297")
        assert zero-step/2<F("62.785")*(1-e)
        assert F("64.297")*(1+e)<zero+(2**width-F(1,2))*step
        counts=[0,0]
        for x,y in itertools.product(range(1<<width),repeat=2):
            outside=not(lo<=x<=hi and lo<=y<=hi)
            assert relay(x,y,lo,hi,lo,hi)==outside
            assert relay(lo,hi,x,y,lo,hi)==outside
            assert relay(x,y,x,y,lo,hi)==False
            counts[outside]+=1
        assert counts[0]==(hi+1-lo)**2
        print(width, "bits, pairs in / out", counts)
    sha=lambda data:hashlib.sha256(data).hexdigest()
    return {"source":sha((ROOT/"relay.hia").read_bytes()), "workload":sha(workload().encode())}


def check_source():
    import re
    ops={"compare.gt":lambda a,b:a>b, "bool.or":lambda a,b:a or b,
         "bool.and":lambda a,b:a and b, "bool.not":lambda a:not a}
    lines=(ROOT/"relay.hia").read_text().splitlines()
    assert lines[1]=="exports(relay)" and lines[-2:]==["  ret(output)","end"]
    functions=[]
    for line in lines[4:-2]:
        match=re.fullmatch(r"  (\w+):bool = ([a-z.]+)\(([a-z,]+)\)",line)
        out,kind,args=match.groups()
        functions.append((out,ops[kind],args.split(",")))
    def interpret(args):
        env=dict(zip(("a","b","c","d","lo","hi"),args))
        for key,op,names in functions:
            assert key not in env
            env[key]=op(*(env[k] for k in names))
        return env["output"]
    for case in json.loads(workload())["cases"]:
        assert [interpret(case["arguments"])]==case["expected"]["values"]
    for lo,hi in ((29,32),(7,7)):
        # Only comparisons against the inclusive quiet band can distinguish inputs.
        for a,b,c,d in itertools.product([lo-1,lo,hi+1],repeat=4):
            x=not (lo<=a<=hi and lo<=b<=hi)
            y=not (lo<=c<=hi and lo<=d<=hi)
            assert interpret((a,b,c,d,lo,hi))==(x!=y)
    print("Matched 256 retained cases and 162 comparison-region representatives.")
    return interpret


if __name__=="__main__":
    report=json.loads((ROOT/"relay_verification.json").read_text())
    assert all(report[k]==v for k,v in verify().items())
    assert [r["claim"] for r in report["checks"] if r["status"]=="proved"]==[
        "core_admission","encoding_check","lowering_refinement"]
    assert not report["native_execution"] and not report["adopted"]
    check_source()
