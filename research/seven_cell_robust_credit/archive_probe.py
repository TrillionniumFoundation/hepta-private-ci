"""Create archives out-of-process or record the high-water mark of one fresh reader."""
from pathlib import Path
import sys

from lineage_source import check,wire


def prepare(folder,sea,ny,native):
    from archive_timer import make
    dirs,roots,expected=make(folder,sea,ny,native)
    check(set(dirs)=={"M","W","D"})
    return roots,expected


def read(method,folder,native,expected):
    from archive_cold import run
    result=run(method,folder,native,expected)
    check(("numpy" in sys.modules)==(method=="M"))
    header=Path("/proc/self/status").read_text().splitlines()
    usage={k:int(v) for line in header if line.startswith(("VmHWM:","VmRSS:"))
           for k,v,u in [line.split()] if u=="kB"}
    check(usage["VmHWM:"]>=usage["VmRSS:"]>0)
    result["image"]=usage["VmHWM:"]
    return result


if __name__=="__main__":
    if sys.argv[1]=="prepare":
        data=prepare(*map(Path,sys.argv[2:]))
    else:
        data=read(sys.argv[1],Path(sys.argv[2]),Path(sys.argv[3]),sys.argv[4])
    sys.stdout.buffer.write(wire(data))
