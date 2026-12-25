"""Produce isolated single-file pocket jobs in a chosen output directory."""
from pathlib import Path
import sys
d=Path(__file__).resolve().parent
out=Path(sys.argv[1]);out.mkdir(exist_ok=True,parents=True)
src=(d/'intervene.py').read_text()
for name,cut in [('refine','radii=['),('bound','clock=time.perf_counter'),('timing','radii=['),('siblings','radii=[')]:
 path=d/(name+'.py')
 if path.exists():
  buf=src.split(cut)[0]+path.read_text()
  compile(buf,name,'exec')
  (out/(name+'.py')).write_text(buf)
