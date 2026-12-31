"""Check transferred judgments. Data slicing and labels are confined to this audit."""
from hashlib import sha256
from pathlib import Path
import json
import numpy as np
import sys
from zipfile import ZipFile
from codec import HERE,NBITS,OFFSET,PIN,encode,open_reader,open_layer,recover,require

PRIOR=HERE.parent/'joint_external'
ARMS=('signed','plain','alone','raw8')


def batch(tag):
    # Replay the locked split without importing the original key generator or sign table.
    require(tag in ('dev','held'))
    src=PRIOR/'.scratch'/'multiple+features.zip'
    pin=json.loads((PRIOR/'PIN.json').read_bytes())['data']
    require(sha256(src.read_bytes()).hexdigest()==pin['archive'])
    with ZipFile(src) as z:
        info,=[t for t in z.infolist() if t.filename in ('mfeat-pix','mfeat/mfeat-pix')]
        raw=z.read(info)
    require(sha256(raw).hexdigest()==pin['pixel'])
    rows=raw.splitlines()
    require(len(rows)==2000)
    def key(tag):
        return lambda i:sha256(b'joint_external-v1/'+tag+i.to_bytes(2,'big')).digest()
    idx=[]
    for k in range(10):
        group=sorted(range(200*k,200*(k+1)),key=key(b'split/'))
        idx.extend(group[:50] if tag=='dev' else group[50:])
    idx.sort(key=key(b'order/'))
    return [np.asarray(rows[i].split(),'u1').reshape(16,15) for i in idx],np.asarray(idx)//200


def feed(head,images):
    votes={k:[] for k in ARMS}
    for i in range(0,len(images),64):
        result=head.predict(images[i:i+64])
        for name in votes:
            votes[name].extend(result[name])
    return votes


def signature(votes,decide):
    # Hash the actual best classes, maxima, margins and rejection outcomes.
    return {k:sha256(np.array([[int(t.name) if t.name else -1,t.score,t.lead,decide(t)]
                              for t in votes[k]],'<f8').tobytes()).hexdigest() for k in ARMS}


def measure(head,tag):
    images,y=batch(tag)
    votes=feed(head,images)
    original=json.loads((PRIOR/('REVISED_'+tag.upper()+'.json')).read_bytes())
    require(all(original['sha256'][k]==v for k,v in head.digest().items()))
    def tally(v):
        return [int((v==y).sum()),int(((v>=0)&(v!=y)).sum()),int((v<0).sum())]
    counts={}
    for k,hits in votes.items():
        a=tally(np.array([int(t.name) if t.name else -1 for t in hits]))
        b=tally(np.array([head.decision(t) for t in hits]))
        require(a==original['scores'][k]['first'] and b==original['scores'][k]['gated'])
        counts[k]=dict(first=a,gated=b)
    return dict(counts=counts,cases=len(y),score_hash=signature(votes,head.decision))


def compare_after(tag,result):
    # Audit-only independent recomputation. All compact predictions were frozen first.
    sys.path.insert(0,str(PRIOR))
    from signs import Layer
    from front import Front,decision
    from split import subset
    head=Layer(Front())
    images,y=subset(tag)
    require(signature(feed(head,images),decision)==result['score_hash'])


def guard(bits):
    count=0
    for j in range(NBITS):
        change=bits.copy()
        change[j]^=1
        try:
            recover(change)
        except ValueError:
            count+=1
    require(count==NBITS)
    for case in (bits[:-1],np.r_[bits,np.uint8(0)],bits.astype('i4'),
                 bits.reshape(-1,8),bits+np.uint8(2)):
        try:
            recover(case)
        except ValueError:
            continue
        raise AssertionError('malformed stream accepted')
    return count


def run():
    require(not {'author','front','strokes','patch','signs'}.intersection(sys.modules))
    bits=encode()
    shell=np.zeros((2560,28),'u1')
    shell.reshape(-1)[OFFSET:OFFSET+NBITS]=bits
    head=open_layer(shell)
    signatures={k:measure(head,k) for k in ('held','dev')}
    require(not {'author','front','strokes','patch','signs'}.intersection(sys.modules))
    require(head.read(None)==-1 and head.read(np.zeros((16,15),'u1'))==-1)
    checks=guard(bits)
    from author import build
    require(build()==recover(bits))
    # Causal counterfactual on the same pixels. Re-routing keys is limited to this local test.
    images,y=batch('held')
    ids=head.ids
    head.ids=(head.ids+1)%10
    wrong=feed(head,images)['signed']
    wrong=np.asarray([head.decision(h) for h in wrong])
    head.ids=ids
    require(signature(feed(head,images),head.decision)==signatures['held']['score_hash'])
    for tag,record in signatures.items():
        compare_after(tag,record)
    return dict(nbits=NBITS,offset=OFFSET,end=OFFSET+NBITS,remaining=2560*28-OFFSET-NBITS,
                packed=PIN,unpacked=sha256(bits.tobytes()).hexdigest(),weights=head.digest(),
                isolated_before_reference=True,matched_old_scores=True,splits=signatures,
                single_bit_fail_closed=checks,malformed_refused=5,
                rotated=[int((wrong==y).sum()),int(((wrong>=0)&(wrong!=y)).sum()),int((wrong<0).sum())],
                rolled_back=True)


if __name__=='__main__':
    print(json.dumps(run(),indent=1,sort_keys=True))
