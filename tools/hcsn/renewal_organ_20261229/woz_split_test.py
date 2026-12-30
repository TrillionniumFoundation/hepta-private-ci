"""Split before each next turn. Compare all seven frozen predictions, no labels."""
from pathlib import Path
from hashlib import sha256
import json
import woz_split as cp
import woz_predict as old
import woz_checkpoint_bound as bounds
import woz_cell as cell
import hia_q38 as h

need=cp.need
ROOT=Path(__file__).resolve().parent

def rejection(engine,x):
    try:
        cp.unpack(engine,x)
    except ValueError:
        return 1
    return 0

def stage(folder,name,e):
    seal=json.loads((ROOT/"results/woz_seal.json").read_bytes())
    for f,digest in seal['pins'].items():
        need(sha256((ROOT/f).read_bytes()).hexdigest()==digest,"source")
    proof=seal[name]
    expected=proof["arms"]
    arms={k:[] for k in expected}
    ordered=sha256()
    states=sha256()
    initial=cp.pack(cp.fresh(e))
    n=hot=cold=cuts=counter=0
    calls=e.calls
    versions=set()
    for uid,first,line,previous in old.messages(name,folder):
        ordered.update(uid.encode())
        if first:
            n+=1
            parent=cp.fresh(e)
        before=cp.pack(parent)
        child=cp.split(parent)
        t=cp.turn(child,line,previous)
        need(cp.pack(parent)==before,"parent mutated")
        hot+=1
        after=cp.pack(child)
        need(len(after)==44,"width")
        versions.add(after)
        states.update(after)
        for k,v in t.items():
            arms[k].append(v)
        if first:
            x=cp.split(child,cold=True)
            need(cp.pack(x)==initial and x[1].clock["coupled"].overrides==0,"new session")
            need(cp.turn(x,line,"")==t and cp.pack(x)==after,"cold mismatch")
            cold+=1
        # Explicit overwrites are externally audited and are not inputs to the router.
        counter+=child[1].clock['coupled'].overrides-parent[1].clock['coupled'].overrides
        parent=child
    need(ordered.hexdigest()==proof['uids_sha256'] and counter==proof['explicit_overrides'],"order")
    need(n==proof['dialogues'] and hot==proof['users'] and cold==n,"complete")
    for k,group in arms.items():
        need(sha256(old.chars(group)).hexdigest()==expected[k]["hash"],"predictions changed")
    return dict(users=hot,dialogs=n,checks_cold=cold,checks_parent_unchanged=hot,overrides=counter,
                checkpoints=states.hexdigest(),unique_states=len(versions),exact_arm_hashes=len(arms),
                calls=e.calls-calls)

def carry_proof(e):
    tests=0
    for branch,mode,s in bounds.WITNESSES:
        pair=cp.fresh(e)
        seq=s.split()
        for i,event in enumerate(seq):
            line,prompt=bounds.sentence(tuple(map(int,event)),i==len(seq)-1)
            before=cp.pack(pair)
            fresh=cp.unpack(e,before)
            a,b=cp.turn(pair,line,prompt),cp.turn(fresh,line,prompt)
            need(a==b and cp.pack(pair)==cp.pack(fresh),"carry challenge")
        tests+=1
    return tests

def main(folder):
    eng=h.CarryNative()
    bad=[b"",bytes(43),bytes(45),bytes([255])*44,cp.LIMIT.to_bytes(cp.WIDTH,'big')]
    need(sum(rejection(eng,x) for x in bad)==len(bad),"negative")
    r=dict(bits=cp.BITS,bytes=cp.WIDTH,unused_high_bits=8*cp.WIDTH-cp.BITS,bad_rejected=len(bad),
           receipt=sha256((ROOT/"results/woz_seal.json").read_bytes()).hexdigest(),
           engine=eng.backend,actions=0,production_admission=False)
    r['witnesses']=carry_proof(eng)
    for k in ('test','dev'):
        r[k]=stage(folder,k,eng)
    return r

if __name__=="__main__":
    import sys
    print(json.dumps(main(Path(sys.argv[1])),indent=2,sort_keys=True))
