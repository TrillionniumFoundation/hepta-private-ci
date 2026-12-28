"""Diagnose replay order using only the pinned pre-outcome information."""
from pathlib import Path
import sys

from disc_data import HERE,NAMES,check,js,load
from disc_fit import design
from disc_rule import Update


def compare(target,lib):
    f=load(HERE/"disc_freeze.json")
    def trace(order):
        api=Update(lib)
        for n in order:
            check(design(api,target,n)[1]==f["panels"][n]["meta"],"design replay")
        return api.report()
    by_key=list(f["panels"])
    original=list(NAMES[3:])
    x=trace(by_key)
    y=trace(original)
    check(y==f["calls"] and x["calls"]==y["calls"] and x!=y,"global order")
    return dict(stored=by_key,frozen=original,encountered=x,reproduced=y)


if __name__=="__main__":
    sys.stdout.buffer.write(js(compare(*map(Path,sys.argv[1:]))))
