"""Six distinct orders. One process and a fresh work directory for each."""
from pathlib import Path
import subprocess
import sys

if __name__=="__main__":
    root, library, out = map(Path, sys.argv[1:4])
    rev = int(sys.argv[4])
    if rev not in (0,1):
        raise ValueError("direction")
    out.mkdir(mode=0o700)
    for i in range(6):
        order = 5-i if rev else i
        answer = subprocess.check_output([sys.executable,"-B","-E","-s",Path(__file__).with_name("dyadic_online.py"),
                                          root,library,out/str(order),str(order)])
        with (out/(str(order)+".json")).open("xb") as f:
            f.write(answer)
        print(answer.decode().strip(),flush=True)
