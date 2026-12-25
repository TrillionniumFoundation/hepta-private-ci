"""No evaluator or targets. Apply a selected action to a four-head panel and seal it."""
import os
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from owner_protocol import Case,check,frozen,sha256
from request_book import (Book,numbers,Output,native,sense,ABSENT,PENDING,DEN,MUTE,SEND)


def run(folder,name,act,cold=False):
    case=Case(folder,name,act)
    source=case.inputs/"orders79.xz"
    check(sha256(source.read_bytes()).hexdigest()==case.manifest["book"],"frozen weights")
    book=Book(source)
    lib=native(case.inputs/"sense-order79.so",case.manifest["lib"])
    state=lib(DEN,case.fee,case.action,ABSENT)
    check(state==sense(DEN,case.fee,case.action,ABSENT)==
          (PENDING+DEN-case.fee if case.action else MUTE+DEN),"fee")
    results=[]
    with_data=None
    if case.action:
        with_data=(case.inputs/"measure.bin").open("rb",buffering=0)
    try:
        for i,x in enumerate(case.public()):
            y=Output(book,x[4:])
            y.add(x[0])
            y.add(x[1])
            b=ABSENT
            passed=0
            observed=ABSENT
            if case.action:
                measured=os.pread(with_data.fileno(),1,case.start+i)
                check(len(measured)==1 and measured[0]<4,"signal")
                observed=measured[0]
                passed=book.forward(0,32*y.u+x[2],observed)
                decision=lib(state,0,passed,observed)
                check(decision==sense(state,0,passed,observed)==(SEND if passed else MUTE)+DEN-case.fee,
                      "delivery")
                if passed:
                    b=observed
            y.add(x[2],b)
            y.add(x[3],b)
            results.append([observed,passed,y.rows])
    finally:
        if with_data is not None:
            with_data.close()
    raw=numbers([case.meta,results])
    if cold:
        check(case.prediction.read_bytes()==raw,"restored output differs")
        frozen(case.out/(name+".cold"),sha256(raw).digest())
    else:
        frozen(case.prediction,raw)
    return sha256(raw).hexdigest()


if __name__=="__main__":
    os.umask(0o077)
    check(sys.argv[4] in ("run","cold"),"operation")
    print(run(*sys.argv[1:4],sys.argv[4]=="cold"))
