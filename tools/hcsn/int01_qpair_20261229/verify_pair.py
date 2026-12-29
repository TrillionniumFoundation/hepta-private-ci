"""Pure standard-library reconstruction of the Q48 transaction and encoded read transcript."""
from collections import Counter,deque
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
from random import Random
import struct

HERE=Path(__file__).resolve().parent
OUT=HERE.parents[2]/'research/hcsn_int01_qpair_20261229'
Q=2**48
BIAS=2**64
STEP=2**42


def require(ok,field):
    if not ok:
        raise ValueError(field)


def project(values):
    precise=list(map(Fraction,values))
    total=sum(precise)
    amounts=[v*(Q-12)/total for v in precise]
    out=[int(a)+1 for a in amounts]
    order=sorted(range(12),key=lambda i:amounts[i] % 1,reverse=True)
    for i in order[:Q-sum(out)]:
        out[i]+=1
    return out


def limbs(value,count):
    for _ in range(count-1):
        value,part=divmod(value,2**24)
        yield part
    yield value


class Reference:
    def __init__(self):
        self.messages=sha256()
        self.counts=Counter()
        self.status=Counter()

    def move(self,source,target):
        current=list(source)
        plus=deque(k for k,(x,y) in enumerate(zip(source,target,strict=True)) if x<y)
        minus=deque(k for k,(x,y) in enumerate(zip(source,target,strict=True)) if x>y)
        while minus:
            a,b=minus[0],plus[0]
            amount=min(STEP,current[a]-target[a],target[b]-current[b])
            for i,delta in ((a,-amount),(b,amount)):
                old=current[i]
                current[i]+=delta
                self.messages.update(b'w'+struct.pack('>3Q',old,STEP+delta,current[i]))
                self.counts['write_ticks']+=5
                self.counts['writes']+=1
            require(sum(current)==Q and min(current)>0,'movement')
            if current[a]==target[a]:
                minus.popleft()
            if current[b]==target[b]:
                plus.popleft()
        require(current==list(target) and not plus,'final weights')

    def read(self,w,h):
        bad=next((i for i,(wi,hi) in enumerate(zip(w,h)) if not (1<=wi<=Q and -BIAS<=hi<=BIAS)),None)
        code=0
        out=bytes([172])*48
        # The scalar host includes two initialization operations for each 64-bit argument.
        steps=111-2*(12-len(w))-4*(12-len(h))+14
        if len(w)!=12 or len(h)!=12:
            code=1
            steps+=2
        elif bad is not None:
            code=2
            steps+=48*bad+20+2
        elif sum(w)!=Q:
            code=3
            steps+=48*12+3+2
        else:
            steps+=48*12+3+41
            total=sum(a*b for a,b in zip(w,h,strict=True))
            rounded=round(Fraction(total,Q))
            out=struct.pack('<6Q',*limbs(total+BIAS*Q,4),*limbs(rounded+BIAS,2))
        raw=b''.join(x.to_bytes(8,'little') for x in w)+b''.join((v+BIAS).to_bytes(16,'little') for v in h)
        self.messages.update(b'r'+bytes([len(w),len(h),code])+raw+out)
        self.counts['read_ticks']+=steps
        self.counts['reads']+=1
        self.status[str(code)]+=1

    def compare(self,reported):
        require(reported['counts']==dict(self.counts) and reported['status']==dict(self.status),'counts')
        require(reported['transcript']==self.messages.hexdigest(),'all events')


def verify(data):
    ref=Reference()
    flat=project([1]*12)
    left=[Q-11]+[1]*11
    right=left[::-1]
    for x,y in [(flat,left),(left,right),(right,flat)]:
        ref.move(x,y)
    tie=[Q//2,Q//2-10]+[1]*10
    for k in [-BIAS,*range(-4,4),BIAS-1]:
        ref.read(tie,[k+1]+[k]*11)
    generator=Random(66948)
    for _ in range(1024):
        w=project([2**generator.uniform(-55,0) for _ in range(12)])
        ref.read(w,[generator.randint(-BIAS,BIAS) for _ in range(12)])
    for w,h in [(flat[:11],[0]*12),(flat,[0]*11),([0]+flat[1:],[0]*12),
                (flat,[BIAS+1]+[0]*11),([1]*12,[0]*12)]:
        ref.read(w,h)
    trial=data['trial']
    ref.compare(trial)
    for level in [-BIAS,0,BIAS]:
        ref.read(tie,[level]*12)
    for k in range(12):
        ref.read([Q-11 if i==k else 1 for i in range(12)],[-BIAS,BIAS]*6)
    for k in range(-11,12):
        for d in range(-1,2):
            ref.read([Q//2+d,Q//2-10-d]+[1]*10,[k+1]+[k]*11)
    for k in range(12):
        for x in [0,Q+1]:
            ref.read(tie[:k]+[x]+tie[k+1:],[0]*12)
        ref.read(tie,[BIAS+1 if i==k else 0 for i in range(12)])
    for w in ([1]*12,[Q]*12):
        ref.read(w,[0]*12)
    final=data['combined']
    ref.compare(final)
    require(trial.keys()==final.keys() and all(trial[k]==final[k] for k in
            ('writer','reader','hosts','native_read','native_write')),'same programs')
    require(final['native_write']['core_sha256']==final['writer']
            and final['native_read']['core_sha256']==final['reader']
            and final['native_read']['artifact_sha256']=='df3a5105c2ecd9f2050736fddeef1982f8308f073ac5b2ca9bedf5f8437bef26'
            and final['native_write']['artifact_sha256']=='5043e8e4e3d840c78aff96828614f79a9c5078fc5b0062b35d421b075ec2c77a',
            'native reference')
    stops=[(r['reason'],r['tick'],r['live_at_stop']) for r in data['vm_only']]
    require(stops==[('steps',745,0),('heap',83,288),('calls',89,336),('allocation',3,0),
                    ('allocation',31,96),('allocation',83,288),('overflow',4,0),('overflow',3,0)],'VM stops')
    require(data['diagnostic']==dict(random=1024,ties=10,rejections=5) and
            all(data[k] is False for k in ['training','external_data','production']),'scope')
    return dict(writes=ref.counts['writes'],reads=ref.counts['reads'],status=dict(ref.status),
                ticks=ref.counts['read_ticks']+ref.counts['write_ticks'],vm_only=len(stops),
                digest=ref.messages.hexdigest())


if __name__=='__main__':
    print(json.dumps(verify(json.loads((OUT/'RUN.json').read_text())),sort_keys=True,indent=2))
