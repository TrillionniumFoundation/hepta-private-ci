"""Offline identities, counts, wire budget and paired timings for P497."""
from pathlib import Path
import hashlib,json,base64,zlib,statistics,struct,collections
P=Path(__file__).resolve().parent
def sha(b):return hashlib.sha256(b).hexdigest()
def need(x,k):
    if not x:raise ValueError(k)
def read(p):return json.loads(zlib.decompress(base64.b64decode(p.read_bytes().strip(),validate=True)))
a=read(P.parent/'work488/hot488.b64')
s=read(P/'delta497.b64')
need(s['schema']=='P497-v1' and s['complete'] and s['phase']==7 and s['removed'],'completed')
for k,n in [('base','../work488/hot488.py'),('program','run497.py'),('plan','PLAN497.md'),('codec','codec497.py')]:
    need(sha((P/n).read_bytes())==s[k],n)
for k in 'configuration configuration_B controls layout_B observed pre prompt retained same_trajectory same_selected shape tensors'.split():
    need(a[k]==s[k],k)
need(s['same_trajectory'] and s['same_selected'],'fit replay')
for x,y in zip(s['versions'],a['versions'],strict=True):
    for key in ('pin','manifest','bytes'):need(x[key]==y[key],key)
for x,y in zip(s['reads'],a['reads'],strict=True):
    for k in ('loaded','prediction','read_bytes','route','validation','version'):need(x[k]==y[k],k)
    need(x['fetch_ns']+x['strict_load_ns']+x['first_output_ns']==x['from_request_ns']<x['checked_switch_ns'],'sum')
t=s['trial'];lengths=t['lengths'];nbytes=[4096]*24+[2048]
need(len(lengths)==25 and [v[0]for v in lengths]==nbytes and all(len(v)==5 and min(v)>0 for v in lengths),'sizes')
extra=bytes.fromhex(t['side_hex'])
versions=[x['manifest']for x in s['versions']]
need(extra[:4]==b'D497' and len(extra)==943 and extra[4:68]==b''.join(bytes.fromhex(v['tensor_sha'])for v in versions),'state references')
codes=list(struct.iter_unpack('>BH32s',extra[68:]))
need([(k,n) for k,n,h in codes]==[(g.index(min(g)),min(g))for g in lengths],'best')
blocks=[n for k,n,h in codes];stored=[h for k,n,h in codes]
before=[bytes.fromhex(i) for i in versions[0]['chunks']]
need(len(s['stores'])==3 and len(s['reads'])==3,'cardinality')
for j,st in enumerate(s['stores']):
    pieces=[i for i in range(25)if j in (i%3,(i+1)%3)]
    rows=[(r['version'],i)for r in s['reads']for i,p in enumerate(r['route'])if p==j]
    b=sum(blocks[i]+nbytes[i] for i in pieces)
    f=sum((blocks if v==2 else nbytes)[i]for v,i in rows)
    inv=sha(b''.join(vals[i]for vals in (before,stored)for i in pieces))
    put=2*len(pieces);get=len(rows)
    expected=dict(get=get,put=put,stored_B=b,fetched_B=f,role=j,status=0,inventory=inv,
      sent_to_store_B=b+37*put+5*get+5,reply_B=37*put+f+37*get+45)
    need(all(st[k]==v for k,v in expected.items()),'accounting')
raw=sum(nbytes);full=sum(min(x[:3])for x in lengths);patch=sum(blocks)
wire=sum(x['sent_to_store_B']+x['reply_B']for x in s['stores'])
need(wire==raw*4+patch*3+10700,'actual protocol')
m=t['reassemble_ns']
need(len(m)==2 and all(len(x)==11 and min(x)>0 for x in m),'samples')
med=list(map(statistics.median,m))
d=med[1]-med[0]
def costs(n,desc):
    return dict(payload=n,description=desc,reader=n+desc,stored_B_version_B=2*n,
        total_plus_one_description=raw*4+3*n+10700+desc)
result=dict(receipt=sha((P/'delta497.b64').read_bytes()),same_training=len(s['observed']),exact_readers=len(s['reads']),
  old_reader_reuses=len(s['retained']),fully_matched=True,zlib=s['zlib'],individual_bytes=list(map(sum,zip(*lengths))),
  chosen=collections.Counter(k for k,n,h in codes),full=costs(full,943),patch=costs(patch,943),raw=costs(raw,0),
  actual_wire=wire,actual_frame_bytes=10700,actual_data=wire-10700,
  medians_ns=med,delta_ns=d,search_ns=t['search_ns'],threshold_Bps=(full-patch)*10**9/d if d>0 else None,
  reader_saved_vs_raw=raw-patch-943,reader_saved_vs_compressed=full-patch,
  B_read_ms={k:s['reads'][1][k]/1e6 for k in ('fetch_ns','from_request_ns','checked_switch_ns')},
  actual_B_payload_by_supplier=[sum(n for n,j in zip(blocks,s['reads'][1]['route'])if j==i)for i in range(3)])
print(json.dumps(result,indent=2,sort_keys=True))
