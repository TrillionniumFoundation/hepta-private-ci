"""Build the portable CPU study with only NumPy and the standard library."""
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parent
V10=ROOT.parents[1]/"v10/choice"

def source(run="study()"):
    a=(V10/"belief.py").read_text().split('if __name__')[0]
    b=(V10/"sharing.py").read_text().split("\n",2)[2].split('def first(')[0]
    c=(ROOT/"reveal.py").read_text().split("# BEGIN")[1].split("# END")[0]
    if run.startswith("quotas"):
        c+=(ROOT/"budget.py").read_text().split("# BEGIN")[1].split("# END")[0]
    return a+b+c+f'\nwith open("result.json","w") as f:\n    json.dump({run},f,separators=(",",":"),allow_nan=False)\n'

if __name__=="__main__":
    sys.stdout.write(source(*sys.argv[1:]))
