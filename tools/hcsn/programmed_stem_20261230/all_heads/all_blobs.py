"""Aggregate checked public object partitions and subtract historical-only files."""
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

def partition(folder):
    def lines(name):
        return (folder/name).read_text().splitlines()
    broad=set(lines('broad_surface.list'))
    old=sorted(lines('old.txt'))
    parts={'earlier':old,'new':lines('new.txt'),'related_names':sorted(broad)}
    for suffix in ('docs','code','text','rest'):
        table='other_'+('sources' if suffix=='code' else suffix)
        parts[table]=sorted(set(lines('outside_'+suffix+'.list'))-broad)
    all_keys=[v for group in parts.values() for v in group]
    assert len(all_keys)==len(set(all_keys))==435718
    paths=(folder/'paths.hex').read_bytes()
    assert digest(paths)=='975e51ee08e882ebf871d41d4500192d8f1e982ab75d868f59f20dc4cc6d0b33'
    current={line[:40].decode() for line in paths.splitlines()}
    assert len(current)==435697 and current<=set(all_keys)
    extra=sorted(set(all_keys)-current)
    assert len(extra)==21 and set(extra)<=set(old)
    return parts,current,extra
def historical(folder,extra,start,end):
    rows=[]
    for file in sorted((folder/'records_earlier').glob('*.tsv')):
        if not start<=int(file.stem)<end:continue
        for row in file.read_bytes().splitlines(keepends=True):
            if row[:40].decode('ascii') in extra:rows.append(row)
    return b''.join(rows)
def history(rows,extra):
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        file=Path(tmp)/'old.tsv';file.write_bytes(rows)
        return chunk('only_in_history',0,[file],extra)
def finish(groups,added,current,extra):
    ids=digest(bytes.fromhex(''.join(sorted(current))))
    overall=summarize(groups)
    now={key:dict(Counter(data)-Counter(added[key])) for key,data in overall.items()}
    assert now['totals']['objects']==len(current)
    return dict(slices=groups,history=added,union=overall,current=now,current_ids=ids)
def report(folder):
    parts,current,extra=partition(folder)
    groups=[]
    for name,keys in parts.items():
        cut={'earlier':22500,'other_sources':32500}.get(name)
        for start,end in ([(0,cut),(cut,len(keys))] if cut else [(0,len(keys))]):
            groups.append(slice_data(folder,name,start,end-start,keys[start:end]))
    added=history(historical(folder,extra,0,len(parts['earlier'])),extra)
    return finish(groups,added,current,extra)
if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    print(json.dumps(report(Path(sys.argv[1])/'scan-graph'),sort_keys=True,indent=1))
