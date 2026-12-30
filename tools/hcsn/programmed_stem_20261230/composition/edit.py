"""Post hoc. One direct embedding edit, cache-staleness control, uncached HIA pass."""
from collections import deque
from hashlib import sha256
import json

import numpy as np

from check import HERE,SOURCE,CACHE,require,decode,fingerprint
from model import Program


class Capture(list):
    """Append each numeric result once. No reads by key, including for duplicates."""
    def __setitem__(self,key,result):
        self.append(result)


def occurrence_replay(commands,gold):
    program=Program('hia48')
    grouped=[program._groups(s) for s in commands]
    records=[(i,j,k) for i,row in enumerate(grouped) for j,k in enumerate(row)]
    emitted=[[None]*len(row) for row in grouped]
    for t in range(1,5):
        jobs=[item for item in records if len(item[2])==t]
        for start in range(0,len(jobs),160):
            batch=jobs[start:start+160]
            program.cache=Capture()
            program._compile([k for i,j,k in batch])
            for (i,j,_),result in zip(batch,program.cache,strict=True):
                emitted[i][j]=result
    predictions=[]
    for row in emitted:
        q=deque([row[0]])
        for sign,clause in zip(row[1::2],row[2::2]):
            (q.append if sign==1 else q.appendleft)(clause)
        predictions.append(tuple(x for group in q for x in group))
    require(program.evaluations==len(records))
    return dict(rows=len(commands),tokens=sum(len(s.split()) for s in commands),
        emitted_groups=len(records),correct=sum(p==y for p,y in zip(predictions,gold)),
        evidence_sha256=fingerprint(predictions),audit=program.audit())


def write_token(program,source,destination,flush):
    matrix=program.w['token'].copy()
    before=matrix.copy()
    matrix[program.words[source]]=matrix[program.words[destination]]
    matrix.flags.writeable=False
    program.w={**program.w,'token':matrix}
    if flush:
        program.cache.clear()
    return int(np.count_nonzero(matrix!=before))


def run():
    prior=(HERE/'RESULTS.json').read_bytes()
    require(sha256(prior).hexdigest()=='6488c10721bb5eee59c5fe8ba8d1da5d30e77144e65109f6974c379fc131c6b7')
    for file,pin in json.loads((HERE/'FREEZE.json').read_bytes()).items():
        require(sha256((HERE/file).read_bytes()).hexdigest()==pin)
    union={}
    uncached=None
    for name,meta in SOURCE['files'].items():
        commands,gold,_=decode(CACHE/name,meta)
        if name.startswith('length_split/'):
            uncached=occurrence_replay(commands,gold)
            require(uncached['evidence_sha256']==json.loads(prior)['official'][name]['target_sha256'])
        for x,y in zip(commands,gold):
            require(union.setdefault(x,y)==y)
    commands=list(union)
    answers=list(union.values())
    parent=Program('hia48')
    parent_digest=parent.audit()['weight_sha256']
    original=parent.predict(commands)
    require(original==answers)
    branch=Program('hia48')
    saved=branch.w
    require(branch.predict(commands)==original)
    changed=write_token(branch,'jump','look',flush=False)
    require(changed==2)
    branch_digest=branch.audit()['weight_sha256']
    stale=branch.predict(commands)
    branch.cache.clear()
    new=branch.predict(commands)
    branch.w=saved
    branch.cache.clear()
    restored=branch.predict(commands)
    require(parent.predict(commands)==restored==original)
    require(parent.audit()['weight_sha256']==branch.audit()['weight_sha256']==parent_digest!=branch_digest)
    # Evaluation only. No reference is supplied to the neural readout.
    oracle=[tuple('I_LOOK' if unit=='I_JUMP' else unit for unit in expected) for expected in answers]
    affected=[a!=b for a,b in zip(oracle,answers)]
    return dict(schema='hepta.composition.local-edit.v1',authority='DENY_ALL',post_hoc=True,
        source_sha256=sha256((HERE/'edit.py').read_bytes()).hexdigest(),baseline_sha256=sha256(prior).hexdigest(),
        uncached_length=uncached,changed_scalar_entries=changed,rows=len(commands),affected=sum(affected),
        untouched=affected.count(False),stale_intended_changes=sum(x!=y for x,y in zip(original,stale)),
        corrected=sum(flag and p==y for p,y,flag in zip(new,oracle,affected)),
        collateral_changes=sum(not flag and p!=y for p,y,flag in zip(new,answers,affected)),
        stale_misses=sum(p!=y for p,y in zip(stale,oracle)),
        parent_weights=parent_digest,edited_weights=branch_digest,restored_weights=branch.audit()['weight_sha256'],
        restored_rows=sum(p==y for p,y in zip(restored,answers)),original_sha256=fingerprint(original),
        edited_sha256=fingerprint(new),restored_sha256=fingerprint(restored))


if __name__=='__main__':
    print(json.dumps(run(),indent=2,sort_keys=True))
