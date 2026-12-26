"""Rebuild four pinned mathematical programs' two public qualification receipts."""
from hashlib import sha256
import json
from pathlib import Path
from subprocess import check_output
import sys

FIXED = {"eta_upper_envelope.py":"9714664ebd2a60875281c948c01b7695a5448d6d6e6c818ed33c7cb5092cd198",
         "paired_ndu_bounds.py":"82003bf018ff7f642ade536f0bf6cc1991bf528842dfcb244b96f3a1aa85bae4",
         "qualify_eta_upper_envelope.py":"0a687edf3d5152e1f24d73539b06ca93a48d892e367ffb0e72890e48987bdae6",
         "qualify_paired_ndu_bounds.py":"3aa49610b400a5b43551f3b845e5ddf0ed57952a5e0af4eb2146ac0a7dae31e2"}


def replay(root):
    for f,h in FIXED.items():
        if sha256((root/f).read_bytes()).hexdigest()!=h:
            raise ValueError("source mismatch")
    fields = {}
    for name in ("eta_upper_envelope","paired_ndu_bounds"):
        expected = json.loads((root/(name.upper()+"_QUALIFICATION.json")).read_bytes())
        # Use an isolated Python entry and expose just this pinned program directory.
        code = ("import sys,runpy;sys.path.insert(0,'.');"
                "runpy.run_path('qualify_"+name+".py',run_name='__main__')")
        got = json.loads(check_output([sys.executable,"-I","-S","-B","-c",code],cwd=root,timeout=22))
        for d in (expected,got):
            for k in ("CPU_seconds","wall_seconds","maxrss_KiB"):
                d.pop(k)
        if got!=expected:
            raise ValueError([k for k in got if got[k]!=expected.get(k)])
        fields[name] = dict(keys=len(got),identity=sha256(json.dumps(got,sort_keys=True).encode()).hexdigest(),
                            tests={k:v for k,v in got.items() if type(v) is int})
    return fields


if __name__=="__main__":
    print(json.dumps(replay(Path(sys.argv[1])),sort_keys=True,indent=2))
