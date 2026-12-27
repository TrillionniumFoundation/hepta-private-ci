"""Disclose aggregate reasons for failed targets, without action contents."""
from collections import Counter
from copy import deepcopy
import sys
from prefix import DOMAINS,encoded
from .run import check,env
from .replay import histories


def audit(archive):
    out = {}
    for d in DOMAINS:
        engine = env(archive,d)
        parts,specs,data = histories(archive,d,False)
        for label,keys in zip(("train","held"),parts,strict=True):
            counter = Counter()
            for key in keys:
                plan = specs[key][1]
                check(not plan.problems,"unsupported")
                tool = engine.start()
                bad = False
                for a in plan.writes:
                    check(a.name in engine.allow,"write")
                    try:
                        getattr(tool,a.name)(**deepcopy(a.arguments))
                    except ValueError as exc:
                        bad = True
                        trace = exc.__traceback__
                        while trace.tb_next:
                            trace = trace.tb_next
                        counter[f"target_line/{trace.tb_lineno}"] += 1
                if bad:
                    counter["excluded"] += 1
                else:
                    counter["candidate_writes"] += sum(len(path.writes) for i in range(4)
                                                       for _,path in data[key,i].values())
            out[d+"/"+label] = counter
    return out


if __name__=="__main__":
    print(encoded(audit(sys.argv[1])).decode())
