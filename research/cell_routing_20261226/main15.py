"""Re-run the two finite artificial qualification tools. Verify the alias example separately."""
from fractions import Fraction as F
from hashlib import sha1,sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from main14 import V6
from prefix import HERE,require

REV = "9401953172233b11358783d826fc36e927664786"
PIN = "f35233bdddbde5052c19bc0de94f079cdf6677bfbf434dbbef65829e80201f37"


def bind(root):
    raw = (HERE/"main_files15.json").read_bytes()
    require(sha256(raw).hexdigest()==PIN,"delta")
    entries = json.loads(raw)
    n = 0
    for path,oid in entries.items():
        data = (root/path).read_bytes()
        require(sha1(b"blob %d\0"%len(data)+data).hexdigest()==oid,"blob")
        n += len(data)
    return dict(objects=len(entries),size=n,revision=REV)


def rerun(base,stem):
    expected = json.loads((base/(stem.upper()+"_QUALIFICATION.json")).read_bytes())
    program = "qualify_"+stem+".py"
    with TemporaryDirectory() as t:
        for f,h in expected["source_sha256"].items():
            src = (base/f).read_bytes()
            require(sha256(src).hexdigest()==h,"source")
            (Path(t)/f).write_bytes(src)
        actual = json.loads(subprocess.check_output([sys.executable,"-B",program],cwd=t,timeout=18))
    for key in ("CPU_seconds","wall_seconds","maxrss_KiB"):
        actual.pop(key)
        expected.pop(key)
    require(actual==expected and actual["artificial_only"],"qualification")
    return actual


def upper(m,eta):
    # Total mass sent along matching actions is bounded by m*(z0+z1).
    require(F(1,2)<=m<=1 and -1<=eta<=0,"fixture")
    return m-F(1,100)-eta/4+5*(1-m)*eta


def verifies(row,kind):
    eta = F(row["eta"])
    group = lambda key:row[kind+"_"+key]
    m = list(map(F,group("M")))
    v = list(map(F,group("dual_V")))
    u = F(group("dual_u"))
    multipliers = [list(map(F,p)) for p in group("dual_lambda")]
    mass = [list(map(F,p)) for p in group("primal_x")]
    z = list(map(F,row["z"]))
    require(sum(z)==1 and min(z)>=0 and min(m)==max(m),"common policy")
    primal = -eta/4
    for i in (0,1):
        require(sum(mass[i])==F(1,2),"mass")
        require(u>=sum(m[j]*multipliers[j][i] for j in (0,1)),"class cost")
        for a in (0,1):
            r = int(i==a)
            c = r-F(1,100)-5*max(0,-r-eta)
            require(c==F(row["costs"][i][a]),"objective")
            require(0<=mass[i][a]<=m[i]*z[a],"capacity")
            require(multipliers[i][a]>=0 and v[i]+multipliers[i][a]>=c,"dual")
            primal += c*mass[i][a]
    dual = sum(v)/2+u-eta/4
    require(primal==dual==F(group("dual"))==F(group("primal"))==upper(m[0],eta),"exact")
    return primal


def alias(path):
    doc = json.loads((path/"run_once/RESULT.json").read_bytes())
    toy = doc["toy"]
    require(doc["status"]=="PASS" and doc["counts"]["real_Actor_calls"]==0,"scope")
    tight,loose = [],[]
    for row in toy["fixed_eta_certificates"]:
        tight.append(verifies(row,"tight"))
        loose.append(verifies(row,"loose"))
    require(max(tight)==F(toy["alias_optimal_J"]) and max(loose)==F(toy["full_state_optimal_J"])
            and max(loose)-max(tight)==F(toy["gap"]),"endpoints")
    controls = []
    for k in range(50,101):
        m = F(k,100)
        # Equal z and symmetric feasible x with total correct mass m.
        for a in (m/2,(1-m)/2):
            require(0<=a<=m/2,"attainment")
        expected = m-F(1,100)+max(0,(20*m-19)/4)
        require(max(upper(m,F(i,64)) for i in range(-64,1))==expected, "continuum")
        if k in (50,75,95,96,100):
            controls.append([str(m),str(expected)])
    return dict(certificates=len(tight)+len(loose),alias=str(max(tight)),full=str(max(loose)),
                masses=51,examples=controls)


def main(root):
    result = bind(root)
    base = root/V6
    for k in ("eta_upper_envelope","paired_ndu_bounds"):
        row = rerun(base/"root_theory",k)
        result[k] = {a:b for a,b in row.items() if type(b) in (int,bool,str)}
    result["alias"] = alias(base/"literature/fixed_representation_bound")
    print(json.dumps(result,sort_keys=True,indent=2))


if __name__=="__main__":
    main(Path(sys.argv[1]))
