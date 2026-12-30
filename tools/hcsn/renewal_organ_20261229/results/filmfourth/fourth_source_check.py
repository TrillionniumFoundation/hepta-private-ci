"""Independent reconstruction of coded membership and source bindings.
The only public result is aggregate. No question or qtype access.
"""
from pathlib import Path
from collections import Counter
import os,sys,json,hashlib,io,zlib,zipfile
HERE=Path(__file__).resolve().parent
for key in ('METAPILOT_HOME','META_THIRD_HOME'):
    if key in os.environ:sys.path.insert(0,os.environ[key])
import pilot_source as data
from observer_audit import reproduce,pin,sha,need
PANEL_PLAN='e9f473ee93e121915be5ceda637a94d2210c1cd8bf9160ee1ea7c3df07be91a6'
PROJECTION_RECEIPT='e3f020ed6f8a82ba6748ea1955dd5ea1e0cb1cbb9809a36db02de2f108af9534'
CAT='6fd600685dd931382791b970ee4ac0f4b3182008461899b613d0542cdc5eaed2'
def commitment(x):return sha((json.dumps(x,separators=(',',':'))+'\n').encode())
def verify(meta,previous,third,owner,public):
    commitments=json.loads(pin(owner/'receipt_fourth.json',PROJECTION_RECEIPT))
    plan=json.loads(pin(HERE/'fourth_protocol.json',PANEL_PLAN))
    need(commitments['rule']==PANEL_PLAN)
    cat=json.loads(pin(meta,CAT))
    prior=set()
    for earlier in reproduce(meta,previous,third/'owner',third/'third_blind')[0]:prior.update(earlier)
    need(len(prior)==1056)
    seed=(owner/'salt.bin').read_bytes()
    need(sha(b'MetaQA-4-panel-v1\0'+seed)==plan['seed_commitment'])
    members={};positions={};fingerprints={}
    saved=data.section
    def deny(*args):raise ValueError('source central directory missing')
    data.section=deny
    try:
        for h,n in enumerate(data.TEST,1):
            obj=cat[f'{h}-hop/audio/qa_test.npz']
            m=data.central(obj,'test',n,[])
            sequence=[k for _,k in sorted((item[0],j)for j,item in m.items())]
            occupancy={i for i,x in enumerate(sequence)if (h,x)in prior}
            for b in range(16):
                lo,hi=b*n//16,(b+1)*n//16
                options=[]
                for j in range(lo,hi):
                    if j+16>hi or any(k in occupancy for k in range(j,j+16)):continue
                    u=sha(b'MetaQA-4-select-v1\0'+seed+b'%u:%u:%u'%(h,b,j))
                    options.append((u,j))
                _,start=min(options)
                for k in range(start,start+16):
                    row=sequence[k]
                    digest=sha(b'MetaQA-4-order-v1\0'+seed+b'%u:%u'%(h,row))
                    need(digest not in members)
                    members[digest]=(h,row)
                    positions[digest]=(h-1)*16+b
                    fingerprints[digest]=(m[row][2],m[row][3])
    finally:data.section=saved
    keys=sorted(members)
    order=[members[k]for k in keys]
    blocks=[positions[k]for k in keys]
    need(len(set(order))==768 and not set(order)&prior)
    need(Counter(blocks)==Counter({j:16 for j in range(48)}))
    need(commitment(order)==commitments['order_commitment'])
    need(commitment(blocks)==commitments['block_commitment'])
    raw=pin(public/'test.npz',commitments['projection'])
    with zipfile.ZipFile(io.BytesIO(raw))as z:
        need(z.namelist()==['row_%06d.npy'%i for i in range(768)])
        for i,key in enumerate(keys):
            b=z.read('row_%06d.npy'%i)
            need((len(b),zlib.crc32(b))==fingerprints[key])
    return dict(n=len(order),blocks=len(set(blocks)),rechecked_length_and_crc=768,
           distinct_author_indices=1824,previous_overlap_indices=0,source=sha(Path(__file__).read_bytes()),
           receipt=PROJECTION_RECEIPT,reconstructed_sampling=True,reconstructed_shuffle=True)
if __name__=='__main__':
    os.umask(0o077);need(len(sys.argv)==6)
    print(json.dumps(verify(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
