"""Build the independent continuum replay, with a compact output receipt."""
from pathlib import Path
import sys


def source():
    files=[]
    for key in ("belief","sharing","game","continuum"):
        s=Path(__file__).with_name(key+".py").read_text().split('if __name__')[0]
        files.extend(line for line in s.splitlines() if not line.startswith(("from belief ","from sharing ","from game ")))
    files.extend(["with open('result.json','w') as f:",
                  "    json.dump([r['bracket'] for r in continuum()],f,allow_nan=False)", ""])
    return "\n".join(files)


if __name__=="__main__":
    sys.stdout.write(source())
