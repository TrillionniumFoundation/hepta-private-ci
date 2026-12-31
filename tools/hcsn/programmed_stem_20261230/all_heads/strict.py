"""Audit the three frozen count ranges in a completed branch scan without re-reading private files."""
from pathlib import Path
from hashlib import sha256
from collections import Counter
import sys,json,re
def digest(data):return sha256(data).hexdigest()
def chunk(name,offset,files,keys):
    totals=Counter()
    topics=Counter()
    roll=sha256()
    ids=[]
    joint=Counter()
    for path in files:
        raw=path.read_bytes()
        roll.update(raw)
        for record in raw.decode('ascii').splitlines():
            oid,n,sha,utf,hits=record.split('\t')
            assert re.fullmatch('[a-f0-9]{40}',oid) and re.fullmatch('[a-f0-9]{64}',sha)
            ids.append(oid)
            totals['objects']+=1
            totals['bytes']+=int(n)
            assert utf in ['0','1'] and (utf=='1' or not hits)
            if utf=='1':
                totals['text']+=1
                totals['textBytes']+=int(n)
            if hits:
                totals['any']+=1
                hit=hits.split(',')
                topics.update(hit)
                for combo in ('hcsn direct','hcsn hia','hcsn transfer','hcsn rsi','hcsn owner','hcsn theta',
                    'hcsn field','direct gradient','direct zero_shot','direct rsi transfer','field theta','theta direct','owner direct',
                    'hcsn direct transfer','hcsn direct rsi','hcsn direct owner','hcsn field theta','hcsn multimodal user_effect'):
                    if all(x in hit for x in combo.split()):joint[combo]+=1
    assert ids==keys and len(ids)==len(set(ids))
    return dict(group=name,offset=offset,totals=totals,topics=topics,cooccurrence=joint,records=roll.hexdigest(),
                keys=digest(bytes.fromhex(''.join(ids))))
def summarize(rows):
    return {k:dict(sum((Counter(r[k]) for r in rows),Counter())) for k in ['totals','topics','cooccurrence']}
def slice_data(folder,k,offset,count,keys):
    files=([folder/'new.records'] if k=='new' else
           [folder/('records_'+k)/f'{i:07d}.tsv' for i in range(offset,offset+count,2500)])
    return chunk(k,offset,files,keys)
def full_scan(folder):
    earlier=(folder/'old.txt').read_text().splitlines()
    recent=(folder/'new.txt').read_text().splitlines()
    current=(folder/'strict.txt').read_text().splitlines()
    assert len(earlier)==46476 and len(current)==67074 and len(recent)==20909
    assert set(current)-set(earlier)==set(recent) and len(set(earlier)-set(current))==311
    prior=sorted(earlier)
    groups=[slice_data(folder,'earlier',0,22500,prior[:22500]),
            slice_data(folder,'earlier',22500,23976,prior[22500:]),
            slice_data(folder,'new',0,len(recent),recent)]
    return dict(parts=groups,summary=summarize(groups))
if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    print(json.dumps(full_scan(Path(sys.argv[1])/'scan-graph'),sort_keys=True,indent=1))
