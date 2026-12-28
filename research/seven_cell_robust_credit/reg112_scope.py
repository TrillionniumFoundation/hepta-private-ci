from reg112_match import MODELS,table
from collections import Counter
from lineage_source import wire
import sys

if __name__=="__main__":
    candidates=[]
    for role in ["Gemini 3 Pro","Claude Opus 4.5 (Inspect)"]:
        MODELS[-1]=role
        x=table()
        for v in ("strict","agent_bundle"):
            keep=[q for q,(g,diff) in x.items() if min(map(len,g))>=4 and
                  (not diff or v=="agent_bundle" and diff==["scaffold"])]
            count=Counter(x[q][0][0][0]["task_family"] for q in keep)
            source=Counter(x[q][0][0][0]["task_source"] for q in keep)
            candidates.append([role,v,len(keep),len(count),max(count.values(),default=0),source])
    sys.stdout.buffer.write(wire(candidates))
