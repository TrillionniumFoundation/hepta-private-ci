"""Inspect the fixed receipt without starting an Android host. A replay is still required for execution claims."""
import json
from run import HERE,ARMS,CONDITIONS,oracle,pack,digest,check,locked
from policy import decode

def verify():
    raw=(HERE/"LOCK.json").read_bytes()
    for path,h in json.loads(raw).items():
        check(digest((HERE/path).read_bytes())==h,"lock mismatch")
    first=json.loads((HERE/"FIRST_FAILURE.json").read_bytes())
    old=json.dumps(first["first_lock"],sort_keys=True,indent=2)+"\n"
    check(digest(old.encode())==first["first_lock_sha256"],"old ID")
    change=[k for k,v in json.loads(raw).items() if first["first_lock"][k]!=v]
    check(change==["ReadTest.java"],"unexpected change")
    replaced=(HERE/change[0]).read_text().replace(first["new"],first["old"])
    check(digest(replaced.encode())==first["first_lock"][change[0]],"more than limit changed")
    r=json.loads((HERE/"RESULTS.json").read_bytes())
    check(r["head"]==locked() and r["lock"]==digest(raw),"receipt")
    check(r["records"]==532 and not r["same_input_differences"],"paired scope")
    n=0
    for name in (*CONDITIONS,"outside"):
        d=r["suite"][name]
        for a in ARMS:
            s=d[a]
            check(s["n"]==s["back_to_home"]==(4 if name=="outside" else 8),"terminal")
            check(sum(s.get(k,0) for k in ("correct","wrong","refused"))==s["n"],"missing trial")
            n+=s["n"]
        check(all(d["hia"][k]==d["direct"][k] for k in d["hia"] if k!="hia_calls"),"method mismatch")
        ex=r["first_examples"][name]
        check(decode(ex["views"][0])[0].titles==("Time tools",),"initial")
        check(decode(ex["views"][-1])[0].titles==("Time tools",),"final")
        if ex["result"] is not None:
            expected="Seconds "+str(ex["result"])
            check(any(any(v.titles[0]==expected for v in decode(t)) for t in ex["views"]),"unobserved output")
    check(n==r["records"],"count")
    check(r["first_examples"]["stable"]["result"]==oracle()[0],"first task")
    print("verified")

if __name__=="__main__":verify()
