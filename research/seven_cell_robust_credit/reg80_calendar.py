"""Fix the order and partitions before reading any response."""
import sys
from lineage_source import check,digest,wire
from reg80_lock import make,read

SALT="hepta-value-80-multilingual-multimodal-v1"


def calendar():
    lock=make()
    check(digest(lock)=="201fdbcbf1237eb5a38327b08219529196a04e758a94224b833d998f5b5ea1d1")
    frozen=read("reg80_frame")
    report={}
    for name,cell in lock["populations"].items():
        sub=frozen[name]
        check(cell["old"]==0 and not cell["unused"])
        order=sorted(sub["ids"],key=lambda k:(digest([SALT,name,k]),k))
        check(len(order)%4==0 and digest(sorted(order))==cell["issues"])
        chains=[order[j:j+4] for j in range(0,len(order),4)]
        stages=[chains[(i*len(chains))//4:((i+1)*len(chains))//4] for i in range(4)]
        check([q for s in stages for r in s for q in r]==order)
        report[name]=dict(sizes=[len(s) for s in stages],stages=stages)
    return report


if __name__=="__main__":
    sys.stdout.buffer.write(wire(calendar()))
