"""Read only the retained role metadata. No training or parameter access."""
from pathlib import Path
import hashlib
import base64
import zlib
import json

P=Path(__file__).resolve().parent
def sha(b): return hashlib.sha256(b).hexdigest()
def ck(ok):
    if not ok: raise ValueError('layout provenance')
def main():
    data=(P.parent/'work488/hot488.b64').read_bytes()
    ck(sha(data)=='803a011ca02d3477fad371d8fd9f392c0b7360587b0976d69ea0d601f50b4ec6')
    r=json.loads(zlib.decompress(base64.b64decode(data.strip(),validate=True)))
    ck(r['schema']=='P488-v1' and r['complete'] and r['removed'])
    ck(r['program']=='3f08c678fb8f0ef7380418f8dd1359d5feea292bf750fcd44c3607c25a98ced2')
    stores=[[] for _ in range(3)]
    roles=[(i%3,(i+1)%3) for i in range(25)]
    previous=None
    all_pieces=set()
    for v,entry in enumerate(r['versions'],1):
        man=entry['manifest']
        raw=json.dumps(man,sort_keys=True,separators=(',',':')).encode()
        ck(sha(raw)==entry['pin'] and len(raw)==entry['bytes'])
        ck(man['previous']==previous and man['version']==v and len(man['chunks'])==25)
        size,unit=man['size'],man['unit']
        ck((size,unit)==(100352,4096))
        previous=entry['pin']
        for i,h in enumerate(man['chunks']):
            all_pieces.add(h)
            for j in roles[i]:
                stores[j].append(bytes.fromhex(h))
    ck(len(r['versions'])==2 and len(all_pieces)==50)
    parts=[min(unit,size-off) for off in range(0,size,unit)]
    columns=('role','put','get','stored_B','fetched_B','sent_to_store_B','reply_B','status')
    providers=[]
    for j,s in enumerate(r['stores']):
        ck(s['role']==j and s['status']==0 and sha(b''.join(stores[j]))==s['inventory'])
        providers.append({k:s[k] for k in columns})
    ck(len(providers)==3)
    reads=[]
    for n,x in enumerate(r['reads']):
        ck(x['route']==[next(k for k in pair if not n or k!=0) for pair in roles])
        ck(x['version']==[1,2,1][n] and x['read_bytes']==size)
        reads.append(dict(version=x['version'],route=x['route']))
    ck(len(reads)==3)
    out=dict(receipt=sha(data),source=r['program'],unit=unit,sizes=parts,
             masks=[sum(1<<j for j in pair) for pair in roles],reply_overhead_B=37,
             request_B=5,exit=0,exit_before_read=2,versions=2,unique_piece_ids=len(all_pieces),
             reads=reads,providers=providers)
    print(json.dumps(out,indent=2,sort_keys=True))
if __name__=='__main__':
    main()
