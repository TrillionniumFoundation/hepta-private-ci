"""Write sidecars in Python, re-open from a new Node process with external identities."""
import base64,hashlib,json,runpy,subprocess,tempfile
from collections import Counter
from pathlib import Path

root=Path(__file__).resolve().parent
v=runpy.run_path(str(root/'verify.py'))
m,ctx,check=v['m'],v['CTX'],v['check']
def sha(b):return hashlib.sha256(b).hexdigest()
s=base64.b64decode((root/'rates151.b64').read_bytes().strip(),validate=True)
_,r=m['decode'](s,v['PIN'])
unique=tuple(int(sha(b"HRQ1/grid/"+bytes([i]))[:32],16) for i in range(256))
a,b=r[0],r[-1]
tables={"spectrum151":r,"owner256":r+(0,)*105,"uniform256":(b,)*256,
        "alternating256":(a,b)*128,"runs256":(a,)*128+(b,)*128,"distinct256":unique,
        "edge256":(0,1,2**128-1,0)*64,"single":(0,)}
saved=json.loads((root/"results.json").read_bytes())["cases"]
check(set(saved)==set(tables),"fixture names")
# Additional positive cases cover width boundaries, full-range and packed group sizes.
synthetic={f"grid{n}":(0,2**128-1,1,255,0,2**127,1,2**128-2)* (n//8)+
           tuple(unique[:n%8]) for n in (1,2,3,7,8,9,31,32,33,64,127,128,129,151,192,255,256)}
pairs=[]
expected=[]
which=Counter()
sums=Counter()
with tempfile.TemporaryDirectory() as folder:
    for name,rates in (tables|synthetic).items():
        raw,pin=v["canonical"](rates)
        if name in saved:
            check(sha(raw)==saved[name]["raw_sha256"] and pin.hex()==saved[name]["config_sha256"],"external pin")
        for mode,wire in m["alternatives"](ctx,rates,pin).items():
            path=Path(folder)/("part-%04d.hrq"%len(pairs))
            with path.open("xb") as f:f.write(wire)
            pairs.append(dict(file=str(path),pin=pin.hex()))
            expected.append([m["MODES"].index(mode),len(wire),sha(wire),raw.hex()])
            which[mode]+=1
            sums['logical_bytes']+=len(raw)
            sums['encoded_bytes']+=len(wire)
            sums['original_cases' if name in saved else 'extra_cases']+=1
    result=subprocess.run(["node",str(root/'read_rates.mjs')],input=json.dumps(pairs).encode(),
                          stdout=subprocess.PIPE,check=True)
    check(json.loads(result.stdout)==expected,"per-file exact output")
check(len(which)==6 and sums["original_cases"]==42,"reference coverage")
print(json.dumps(dict(all_candidates=len(expected),tables=len(tables)+len(synthetic),
                      counts=which,totals=sums,transcript_sha256=sha(result.stdout),
                      scope="all modes, includes unselected variants; no transfer or hosting claim"),
                 sort_keys=True,indent=2))
