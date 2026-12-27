"""Build the stand-alone T4 input with just the two experimental scripts."""
from pathlib import Path
import sys

base = Path(__file__).resolve().parent
source = (base/"splitrisk_offer.py").read_text(encoding="utf-8").split('if __name__=="__main__":')[0]
extension = (base/"lowerflow_offer.py").read_text(encoding="utf-8")
omit = "from splitrisk_offer import G, GRID, N, S, U, ZERO, check, get, inputs, packed, panel"
if extension.count(omit)!=1:
    raise ValueError("unexpected import")
with Path(sys.argv[1]).open("x",encoding="utf-8") as f:
    f.write(source+extension.replace(omit,""))
