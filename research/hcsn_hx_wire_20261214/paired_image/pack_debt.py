"""Run the original blinded-by-seed protocol with one of the paired debt contracts."""
from pathlib import Path
import sys,subprocess
here=Path(__file__).resolve().parent
panel=sys.argv[1]
assert panel in ("A","B")
script=subprocess.check_output([sys.executable,"-B",str(here/"pack.py")],text=True)
source=(here.parent/"debt_put/solution.py").read_text().replace("sys.path.insert(0,str(Path(__file__).resolve().parents[1]))","")
start,end=script.split('if __name__ == "__main__":\n    out = {}')
print(start)
print(f"_install('solution',{source!r})")
print(f"panel={panel!r}")
print("""
from solution import contract,pair,PANELS
h,q=contract(**PANELS[panel])
flow.exact=lambda x: pair(h,q,x)
flow._CALL,flow._PANIC=flow._compile()
flow.C0,flow.P0,flow.DC0,flow.DP0=map(float,flow.forces(.32))
if __name__ == "__main__":
    out = dict(panel=panel,contract=[float(h.B),float(h.C),float(q)])"""+end)
