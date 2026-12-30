"""Synthetic scoring tests. Does not open evaluation labels."""
import json, tempfile, itertools
from pathlib import Path
from collections import Counter
from babi_judge import contrast
from babi_stat import sign_tail
from babi_judge import (arm_eval,compare,EXPECTED_TEST,verify,sha,jsonb,
                        validate_input,check)

def required_error(f):
    try:
        f()
    except (ValueError,TypeError,KeyError):
        return
    raise AssertionError("accepted invalid input")

def main():
    n=0
    for size in range(9):
        for weights in itertools.combinations_with_replacement(range(1,5),size):
            counts=Counter(abs(sum(v*w for v,w in zip(signs,weights)))
                for signs in itertools.product((-1,1),repeat=size))
            for obs in counts:
                tail,m=sign_tail(Counter(weights),obs)
                check(2**m==sum(counts.values()),"denominator")
                check(tail==sum(v for j,v in counts.items() if j>=obs),"tail")
                n+=1
    c=contrast({0:1999,1:-1999})
    check(c["p_two_sided"]==1,"zero delta")
    c=contrast(dict.fromkeys(range(20000),1))
    check(c["p_two_sided"] is None and c["log10_p_two_sided"]<-6000,"subnormal")
    g={"x":[0,1,2,3]}
    g.update({"qa%02d"%k:[0] for k in range(1,21)})
    truth=["u,v","a,b","v","w"]
    kinds=[8,19,4,7]
    left=["v,u","b,a","v",""]
    right=["u,v","","x","w"]
    l,z=arm_eval(left,truth,kinds,g)
    r,_=arm_eval(right,truth,kinds,g)
    check(z["x"]["correct"]==1 and z["x"]["qa8_unordered_only_correct"]==2,"typed score")
    d=compare(l,r,left,right,[0,1,0,2],g)["x"]
    check((d["gain"],d["loss"],d["cluster"]["nonzero"])==(1,2,1),"pairing")
    with tempfile.TemporaryDirectory() as path:
        p=Path(path)
        values=jsonb("x")*20000
        s={"input":EXPECTED_TEST,"program":"0"*64,"outputs":{"a":sha(values)}}
        (p/"a.jsonl").write_bytes(values)
        (p/"seal.json").write_bytes(jsonb(s))
        def go():return verify(p,sha((p/"seal.json").read_bytes()),"0"*64)
        check(len(go()[1]["a"])==20000,"positive fixture")
        required_error(lambda:verify(p,"1"*64,"0"*64))
        required_error(lambda:verify(p,sha(jsonb(s)),"1"*64))
        (p/"a.jsonl").write_bytes(values+b"\n")
        required_error(go)
        for bad in [values+b"\n",values[:-1],values[4:],b"null\n"*20000,b"[]\n"*20000]:
            s["outputs"]["a"]=sha(bad)
            (p/"a.jsonl").write_bytes(bad)
            (p/"seal.json").write_bytes(jsonb(s))
            required_error(go)
        (p/"seal.json").write_bytes(b'{"input":0,"input":1}')
        required_error(go)
    return {"exact_cluster_cases":n,"typed_pairing_fixture":True,
            "strict_prediction_shape":True,"seal_digest_test":True,"underflow_handled":True}

if __name__=="__main__":
    print(json.dumps(main(),sort_keys=True))
