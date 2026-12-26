"""Union recorded semantic hashes without payoffs, models or new RNG."""
from pathlib import Path
import hashlib,json
import io_tools as c
HERE=Path(__file__).resolve().parent

def main():
    material=HERE.parent/'root/transfer/qp_originals/materials';closure=material/'source_closure'
    adapter=c.module(closure/'selected/event/source/pinned_proposal_adapter.py','history_adapter')
    _,signature,source=adapter.original_single_proposal(c.read(closure/'selected/event/inputs/original_sources/run_kaggle_holdout.py'))
    raw=c.read(HERE.parent/'root/history/NEXT_KNOWN6032.sha256.bin')
    assert c.pin(raw)==dict(bytes=193024,sha256='13e28124af53a131e0235fe385d08e8230e3eb6dd0a742cb1552986037694b09')
    known={raw[i:i+32] for i in range(0,len(raw),32)}
    receipt=dict(schema='hepta-wsp-known-semantic-union-v1',base=c.pin(raw),base_nominal=6032,
        base_unique=len(known),base_duplicates=6032-len(known),sources=[],signature_source=source,
        new_worlds=0,entropy_calls=0,model_forward_calls=0,old_payoffs_read=False,
        scope='known6032 + prior7b12 dev64/confirm128 + fixedQP177 + known4496 audit',
        digest_semantics='SHA256 of exact original schedule_signature UTF8 excluding metadata ids and packet names')
    for name,count in (('previous_dev64_worlds.private.json',64),('previous_confirm128_worlds.private.json',128)):
        path=HERE.parent/'root/history'/name;rows=c.load(path);assert len(rows)==count
        hashes=[]
        for row in rows:
            digest=hashlib.sha256(signature(row['public']).encode()).digest()
            assert digest.hex()==row['signature_sha256'];hashes.append(digest)
        receipt['sources'].append(dict(file=name,identity=c.pin(c.read(path)),rows=len(rows),unique=len(set(hashes)),
            already_known=len(set(hashes)&known),new_unique=len(set(hashes)-known),recorded_digests_verified=True))
        known.update(hashes)
    path=HERE/'development_inputs_v1/DATASET.json';d=c.load(path)
    hashes=[hashlib.sha256(signature(row['public']).encode()).digest() for row in d['cases']]
    receipt['sources'].append(dict(file='fixedQP177',identity=c.pin(c.read(path)),rows=len(hashes),unique=len(set(hashes)),
        already_known=len(set(hashes)&known),new_unique=len(set(hashes)-known)))
    known.update(hashes)
    old=[hashlib.sha256(json.loads(line).encode()).digest() for line in c.read(material/'KNOWN4496.private.jsonl').decode().splitlines()]
    assert len(old)==4496 and set(old)<=known;receipt['known4496_subset_verified']=True
    root=HERE/'history';root.mkdir(exist_ok=False)
    receipt['union']=c.save(root,'KNOWN_UNION.sha256.bin',b''.join(sorted(known)),binary=True);receipt['union_unique']=len(known)
    c.save(root,'HISTORY_UNION_RECEIPT.json',receipt);print(json.dumps(receipt,indent=2))

if __name__=='__main__':main()
