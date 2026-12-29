"""Opt-in isolated libtest for the four coordinate trace positives. Requires a reviewed module pin."""
from pathlib import Path
import json,re,runpy,sys
P=Path(__file__).resolve().parent
MODE="--coordinates"
KEY="temporal_trace_coordinates"
NAMES=["uniform_matches_scalar_kernel","mixed_scales_roundtrip_and_continue","owner_reopens_and_consumes","spectrum_151_step"]
def configure(d):
    pin=(P/"coordinates.sha256").read_text().strip()
    d["require"](re.fullmatch("[a-f0-9]{64}",pin),"certificate format")
    d["EXT"][KEY]=(pin,NAMES)
    d["MODES"][MODE]=[d["V2"],KEY]
    return pin
def execute():
    e=runpy.run_path(str(P/"extend.py"))
    d=e["d"]
    pin=configure(d)
    files=["coordinates.py","coordinates.sha256",d["V2"]+".rs",KEY+".rs"]
    if sys.argv[1:]==["inner"]:
        state={"complete":False}
        try:d["inner"](state,dict(json.load(sys.stdin),mode=MODE))
        except Exception as error:e["failed"](state,error)
    else:
        d["require"](len(sys.argv)==4 and sys.argv[3]==MODE,"append --coordinates")
        d["require"](d["sha"]((P/(KEY+".rs")).read_bytes())==pin,"approved coordinate source")
        state=e["outer"](Path(sys.argv[1]).resolve(strict=True),Path(sys.argv[2]).resolve(strict=True),"coordinates.py",files)
        if state["complete"]:d["require"](state["extra"][KEY]==pin,"in-sandbox extension digest")
    print(json.dumps(state,sort_keys=True))
def verify(f):
    verifier=runpy.run_path(str(P/"verify.py"))
    d=verifier["d"]
    configure(d)
    state=json.loads(f.read_bytes())
    d["require"](state["mode"]==MODE and state["launcher"]==d["sha"]((P/"coordinates.py").read_bytes()),"coordinate mode")
    print(json.dumps(verifier["calculate"]([f]),indent=2,sort_keys=True))
if __name__=="__main__":
    if sys.argv[1:2]==["--verify"]:verify(Path(sys.argv[2]))
    else:execute()
