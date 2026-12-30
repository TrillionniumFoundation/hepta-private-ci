"""Post-lock exact finite-domain audit. Does not open a display or represent real app tasks."""
from pathlib import Path
import itertools,json,sys,tempfile
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parent/"action_live")]
from score import validate
from controller import OPS,Cell,Unavailable
from isolate import check


def check_all():
    native=Cell("hia")
    direct=Cell("direct")
    arithmetic=ties=0
    for a,b in itertools.product(range(-127,128),range(128)):
        want=[a+b,a-b,a*b]
        check(native.signature(a,b)==direct.signature(a,b)==want,"arithmetic disagreement")
        arithmetic+=1
        ties+=int(len(set(want))!=3)
    calls=native.calls
    worlds=routes=missing=changes=0
    for world in itertools.product(OPS+"_",repeat=3):
        # Synthetic members of the declared family. For '_' no operand delimiter appears.
        trace=[]
        for k,op in zip(OPS,world):
            value={"+":7,"-":1,"*":12,"_":43}[op]
            trace.extend([("AC",0),("4",4),(k,4),("3",43 if op=="_" else 3),("=",value),("AC",0)])
        for cell in (native,direct):
            cell.edits=[]
            cell.probes=[]
            cell.weight=[[1,0,0],[0,1,0],[0,0,1]]
            cell.direct={k:k for k in OPS}
            replay=iter(trace)
            def read(k):
                key,val=next(replay)
                check(key==k,"probe action mismatch")
                return val
            cell.learn(read)
            check(not list(replay),"incomplete probe")
        check(native.edits==direct.edits,"Mismatched edit")
        changes=max(changes,native.edits[0][2])
        worlds+=1
        for requested in OPS:
            chosen=[]
            for cell in (native,direct):
                try:
                    actual=cell.route(requested)
                except Unavailable:
                    actual=None
                chosen.append(actual)
            check(chosen[0]==chosen[1],"arm disagreement")
            role=chosen[0]
            if role is None:
                check(requested not in world,"avoidable rejection")
                missing+=1
            else:
                check(world[OPS.index(role)]==requested,"wrong role")
            routes+=1
    return dict(arithmetic_pairs=arithmetic,indistinct_signatures=ties,signature_hia_calls=calls,
                static_worlds=worlds,roles=routes,unreachable=missing,max_changed_bits=changes,
                total_hia_calls=native.calls,scope="integer check and synthetic bindings only")


if __name__=="__main__":
    validate()
    with tempfile.TemporaryDirectory(dir=HERE) as tmp:
        tempfile.tempdir=tmp
        print(json.dumps(check_all(),sort_keys=True,indent=2))
