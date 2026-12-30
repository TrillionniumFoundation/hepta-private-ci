"""Independent reconstruction of coded membership and source bindings.
The only public result is aggregate. No question or qtype access.
"""
from pathlib import Path
from collections import Counter
import os,sys,json,hashlib,io,zlib,zipfile
HERE=Path(__file__).resolve().parent
for key in ('METAPILOT_HOME','META_THIRD_HOME','META_FOURTH_HOME','META_FIFTH_HOME'):
    if key in os.environ:sys.path.insert(0,os.environ[key])
import pilot_source as data
import fourth_sample
import fifth_frame
from observer_audit import reproduce,pin,sha,need
PANEL_PLAN='346c7d38088f2ea130cf8c1e96c41d4776d2a54dc4dc8b66e35076e132855f2e'
PROJECTION_RECEIPT='5861ef04136f01e4bbb619e175f332e8d1e61da5423ac829abfd4a5488de1cdb'
CAT='6fd600685dd931382791b970ee4ac0f4b3182008461899b613d0542cdc5eaed2'
def commitment(x):return sha((json.dumps(x,separators=(',',':'))+'\n').encode())
def verify(meta,previous,third,four,five,owner,public):
    commitments=json.loads(pin(owner/'receipt_sixth.json',PROJECTION_RECEIPT))
    plan=json.loads(pin(HERE/'sixth_protocol.json',PANEL_PLAN))
    need(commitments['rule']==PANEL_PLAN)
    cat=json.loads(pin(meta,CAT))
    prior=set()
    for earlier in reproduce(meta,previous,third/'owner',third/'third_blind')[0]:prior.update(earlier)
    need(len(prior)==1056)
    prior.update(fourth_sample.table(meta,previous,third,four/'owner')[1])
    need(len(prior)==1824)
    banks=fifth_frame.banks(meta,previous,third,four)[0]
    choices=json.loads((five/'owner/physical_rank.json').read_bytes())['tape']
    fifth=fifth_frame.arrange(banks,choices)[0]
    need(commitment(fifth)=='bbc1ed40b43b2f4791989d5d8d30ca6b9e905b70e0fe28b93194ae6ec40cbcd8')
    prior.update(fifth)
    need(len(prior)==3360)
    seed=(owner/'salt.bin').read_bytes()
    need(sha(b'MetaQA-6-panel-v1\0'+seed)==plan['seed_commitment'])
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
                    u=sha(b'MetaQA-6-select-v1\0'+seed+b'%u:%u:%u'%(h,b,j))
                    options.append((u,j))
                _,start=min(options)
                for k in range(start,start+16):
                    row=sequence[k]
                    digest=sha(b'MetaQA-6-order-v1\0'+seed+b'%u:%u'%(h,row))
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
           distinct_author_indices=4128,previous_overlap_indices=0,source=sha(Path(__file__).read_bytes()),
           receipt=PROJECTION_RECEIPT,reconstructed_sampling=True,reconstructed_shuffle=True)
if __name__=='__main__':
    os.umask(0o077);need(len(sys.argv)==8)
    print(json.dumps(verify(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
