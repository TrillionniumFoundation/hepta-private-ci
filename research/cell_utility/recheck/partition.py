"""Validate whole-module batch reports against the original discovery and the supplemental runs."""
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

from .suite import parse
from .verify import require


def verify(out,subset):
    groups = json.loads((out/"index.json").read_bytes())
    seen,covered = set(),set()
    main_skips = set()
    report = {}
    timings = []
    modules = set()
    for i,batch in enumerate(groups):
        names = sum(batch.values(),[])
        need = set(names)
        require(len(names)==len(need) and not seen&need and not modules&set(batch),"collision")
        baseline = out/(str(i)+".log")
        cases,skips = parse(baseline)
        require(cases==need,"different cases in batch "+str(i))
        seen.update(cases)
        modules.update(batch)
        main_skips.update(skips)
        seconds, = re.findall(r"^Ran \d+ tests in ([0-9.]+)s$",baseline.read_text(),re.M)
        timings.append(dict(rows=len(cases),skips=len(skips),seconds=seconds,
                       names=sha256("\n".join(sorted(cases)).encode()).hexdigest()))
    require(seen and len(subset)==4,"missing discovery or supplementary input")
    for k,f in zip(("sdk","torch","hia","pinned"),subset,strict=True):
        names,skips = parse(f)
        require(not skips,"skipped replacement")
        report[k] = dict(count=len(names),matched=sorted(names&main_skips),
                         names=sha256("\n".join(sorted(names)).encode()).hexdigest())
        covered.update(names)
    require(not main_skips-covered,"unresolved "+str(sorted(main_skips-covered)))
    return dict(original_count=len(seen),separately_covered=len(main_skips),missing=0,
                names=sha256("\n".join(sorted(seen)).encode()).hexdigest(),modules=len(modules),
                batches=timings,supplements=report)


if __name__=="__main__":
    print(json.dumps(verify(Path(sys.argv[1]),list(map(Path,sys.argv[2:]))),sort_keys=True,indent=2))
