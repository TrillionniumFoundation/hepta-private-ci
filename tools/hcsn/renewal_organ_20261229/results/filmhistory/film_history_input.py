"""Read the projected template event stream only. Never open answer sources."""
from pathlib import Path
from hashlib import sha256
import json,sys
from film_history_state import *
PINS={'film_adapt.py':'3ec5562542d66e4ecd3d468d6d64f619b3bb6f3eac9b0ac80b89c7de6226de3a',
      'film_fold.py':'a0159c0f6cefbbc42964a8f574dc5dc793c4e189b1ba641f76e927a273669dfc',
      'film_roles.py':'fe33f21e8459e615669a5d93b26521025bebbdc08357e56cf91f73c87a830eee',
      'film_routes.txt':'4c0a870b2239aac6156fb657871d4b09ac1b27c4edc99dff5d9ee7604abfd0f2',
      'weights/mq_synapse.json':'e9cbc81fd3b4a6f0643d4648ee56c716a738dad7efe70474b72e13fb85c8028d'}
TRAIN='41643e0114149558471051a779642554143ad2d6e2280b48e18e415c33b95642'
PAIRS='1eaa757b1606030b1d9fb5e5f6ae642292c3e75fff83a5a397373b0c292bfee1'
def read(folder,train,pairs):
    for name,pin in PINS.items():check(sha256((folder/name).read_bytes()).hexdigest()==pin,'code identity')
    check(sha256(train.read_bytes()).hexdigest()==TRAIN and
          sha256(pairs.read_bytes()).hexdigest()==PAIRS,'training projections')
    sys.path.insert(0,str(folder.resolve()))
    import film_adapt as ad
    from film_fold import fold
    forms=ad.base.read(train.parent,train.name)
    model=ad.base.Roles(forms,(folder/'film_routes.txt').read_text(),folder/'weights'/'mq_synapse.json')
    paths=sorted(set(model.exact.values()))
    check(len(paths)==49,'alphabet')
    codes={k:paths.index(v)+1 for k,v in model.exact.items()}
    seen={};events=[];folds=[];disabled=set();disabled_reads=0
    check(ad.keys('')==((0,()),(1,()),(2,())),'empty key test')
    with pairs.open('rb') as src:
        for line in src:
            a,t=json.loads(line)
            check(a.count('[]')==t.count('[]')==1,'projection')
            k=ad.keys(t)
            check(len(k)==3 and all(x[1] for x in k),'empty projected key')
            u,v,z=(seen.setdefault(q,len(seen)) for q in k)
            if not any(r in 'ADWGYLTRV' for r in k[2][1]):
                disabled.add(z);disabled_reads+=1
            events.append((u,v,z,codes[a]));folds.append(fold(t))
    check(len(events)==329282 and set(folds)==set(range(5)),'input size')
    return events,folds,dict(empty_real_keys=0,empty_synthetic_tested=True,
       disabled_roles=len(disabled),disabled_role_events=disabled_reads,
       total_keys=len(seen),disabled_role_ids=disabled)
