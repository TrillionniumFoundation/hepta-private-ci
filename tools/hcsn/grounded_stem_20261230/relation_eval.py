"""Evaluate one decision per record. Output labels are never passed into propose."""
import json
from collections import Counter
from hashlib import sha256
from pathlib import Path
import sys
from policy import Policy,ThetaMemory
from language_child import LanguageChild
from spatial import SpatialChild
from relation import RelationChild
from propose_probe import observation, result


def evaluate(path):
    raw=Path(path).read_bytes()
    data=[json.loads(x) for x in raw.splitlines()]
    if len(data)!=100 or len(set(c['id'] for c in data))!=100:
        raise ValueError('need exactly 100 unique diagnostics')
    out={'cases_sha256':sha256(raw).hexdigest()}
    kernel=ThetaMemory(backend='hia')
    for model in [Policy,LanguageChild,SpatialChild,RelationChild]:
        entries=[]
        for case in data:
            action=model('full',kernel).propose(observation(case))
            entries.append(dict(id=case['id'],kind=case['kind'],**result(case,action)))
        out[model.__name__]=dict(counts=Counter(e['outcome'] for e in entries),entries=entries)
    return out


if __name__=='__main__':
    print(json.dumps(evaluate(sys.argv[1]),ensure_ascii=False,separators=(',',':')))
