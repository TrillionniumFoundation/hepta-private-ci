"""Scoring only. Reproduce the compact_panel and speech_desk index order.
Never import their UI code or read a WAV body. No labels leave memory."""
from pathlib import Path
from hashlib import sha256
import zipfile
LABELS='0402a96d92fd2663957122ceb108a494c5af83dab82d92729df917d7dec38c34'
ARCHIVE='beaca4fb849cad13103b2cffba913b3d7fdb5f15222da4ddd07187b3c38a757a'
SOURCE={'compact_panel.py':'ac9e71c478cff5b6fdc52a7dfefa5b2959bb082ac80ec96313d89fa4c21e6f67',
        'speech_desk.py':'4ab9a88aa37d5bddf5b27eb04a935901c36a93f0c975fb042e8ff7784144610f'}
def need(valid):
    if not valid:raise ValueError('truth material or order')
def ground_truth(labels,archive):
    need(sha256(archive.read_bytes()).hexdigest()==ARCHIVE)
    b=labels.read_bytes()
    need(len(b)==10008 and sha256(b).hexdigest()==LABELS)
    def pick(prefix):return lambda i:sha256((prefix+str(i)).encode()).digest()
    held=set(sorted(range(10000),key=pick('hepta-fashion-subset-v1:2951:official_test:'))[:256])
    ids=sorted((j for j in range(10000) if j not in held),key=pick('hepta-tuple-a:'))[:120]
    with zipfile.ZipFile(archive)as z:
        files=[n for n in z.namelist() if n.endswith('.wav')]
    rank=lambda s:sha256(('hepta-desk-digit-1:'+Path(s).name).encode()).digest()
    groups={}
    for f in files:groups.setdefault(tuple(Path(f).name.split('_')[:2]),[]).append(f)
    ordered=sorted([n for names in groups.values()for n in sorted(names,key=rank)[:2]],key=rank)
    need(len(ordered)==120 and len(set(ordered))==120 and len(groups)==60)
    return [(b[j+8],int(Path(n).name[0]))for j,n in zip(ids,ordered,strict=True)]

def assess(batches,decisions,truth):
    info=[]
    for k,rows in enumerate(batches):
        flags=decisions[k]
        actual=tuple(map(tuple,rows))
        c=sum(x[0]==y[0]for x,y in zip(actual,truth,strict=True))
        n=sum(x[1]==y[1]for x,y in zip(actual,truth,strict=True))
        pair=sum(x==y for x,y in zip(actual,truth,strict=True))
        need((c,n,pair)==((64,70,37),(66,82,43))[k])
        def matched(field):
            m=[[0,0],[0,0]]
            for target,pred,v in zip(truth,actual,flags,strict=True):
                m[int(pred==target)][int(v[field])]+=1
            return m
        info.append(dict(category=c,quantity=n,both=pair,
            truth_retained={field:matched(field)for field in flags[0]}))
    return info
