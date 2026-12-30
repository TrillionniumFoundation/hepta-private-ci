"""Synthetic controls only. No external datasets, network, accounts or device actions."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

if __package__:
    from .run import build,consume
    from .verify import Q,digest,packet,validate
else:
    from run import build,consume
    from verify import Q,digest,packet,validate

A=digest(b'closed-consumer-synthetic-parent')
B=digest(b'closed-consumer-synthetic-child')
C=digest(b'closed-consumer-synthetic-second-child')


def pulse(k,level=Q):
    return [level*int(j==k) for j in range(1,8)]


def cases():
    entries=[(k,pulse(k)) for k in range(8)]
    entries.extend([(0,pulse(1)),(1,pulse(4)),(2,[Q]*7),(3,[0]*7),(4,[-8*Q]*7),
                    (5,[0,0,0,0,1,-8*Q,-1]),(6,pulse(6,8*Q)),(7,pulse(7,1))])
    return entries


def long_rows():
    # All possible proposals and winning slots. Four score magnitudes.
    # Half the blocks force a tie or a nonpositive maximum.
    for i in range(16384):
        route=i%8
        predicted=(i//8)%8
        level=(1,Q,8*Q,17)[(i//64)%4]
        phase=(i//256)%4
        x=pulse(predicted,level)
        if phase==1:
            x=[level]*7
        if phase==3:
            x=[-level]*7
        yield route,x


def damaged(packet_bytes,pos,value):
    # Recomputed trailer isolates a contract violation from transport corruption.
    data=bytearray(packet_bytes[:-32])
    data[pos:pos+len(value)]=value
    return bytes(data)+digest(data)


def negative(context,data):
    call=context[0]
    counts=Counter()
    def reject(blob,reason,*mode):
        validate(call(blob,*mode)==b'REJECT '+reason.encode()+b' DENY_ALL\n')
        counts[reason]+=1
    for bad in (b'',data[:-1],data+b'\x00',damaged(data,0,b'W'),
                damaged(data,4,bytes(4)),damaged(data,4,(100001).to_bytes(4,'big'))):
        reject(bad,'Frame')
    for pos,raw in ((8,bytes(8)),(16,bytes(32)),(48,bytes(32)),(48,A)):
        reject(damaged(data,pos,raw),'Identity')
    for n in (0,1,3,2**64-1):
        reject(damaged(data,120,n.to_bytes(8,'big')),'Order')
    for mask in range(1,256):
        reject(damaged(data,89,bytes([mask])),'Authority')
    for pos in (90,91):
        reject(damaged(data,pos,b'\x01'),'Authority')
    reject(damaged(data,88,b'\x08'),'Features')
    for z in (-8*Q-1,8*Q+1):
        reject(damaged(data,92,z.to_bytes(4,'big',signed=True)),'Features')
    reject(data[:-1]+bytes([data[-1]^1]),'Integrity')
    reject(data[:80+40*4+1],'Frame','pause','4')
    reject(data[:80+40*4-1],'Frame','pause','4')
    reject(data,'Frame','pause','17')
    token=call(data[:80+40*4],'pause','4')
    anchor=sha256(token).digest()
    validate(len(token)==492)
    for j in (0,4,36,40,72,76,108,172,428,460,491):
        bad=bytearray(token)
        bad[j]^=1
        reject(anchor+bad+data,'Recovery','resume')
    reject(bytes(32)+token+data,'Recovery','resume')
    for other in (damaged(data,8,(2).to_bytes(8,'big')),damaged(data,16,C),damaged(data,48,C),
                  damaged(data,88,b'\x01'),damaged(data,92,(7).to_bytes(4,'big'))):
        reject(anchor+token+other,'Recovery','resume')
    # A malformed counter, inconsistent cursor, or impossible last index still rejects if
    # its transport digest was replaced too. A separately retained anchor remains necessary.
    for index in (72,76,108,428):
        bad=bytearray(token)
        bad[index]^=128
        reject(digest(bad)+bad+data,'Recovery','resume')
    return dict(counts)


def check(root):
    with build(root) as ctx:
        small=packet(1,A,B,cases())
        summaries=[consume(ctx,small,k) for k in range(len(cases())+1)]
        validate(len(set(s['index_sha256'] for s in summaries))==1)
        validate(len(set(s['checkpoint_sha256'] for s in summaries))==len(summaries))
        validate(summaries[0]['observed']==[6,1,1,1,1,2,2,2])
        validate(summaries[0]['forced_rejections']==4)
        rejected=negative(ctx,small)
        # A legitimate new suffix must create a new aggregate, never overwrite the retained seal.
        alternative=packet(1,A,B,cases()[:4]+[(7,pulse(7))]*12)
        fork=consume(ctx,alternative,4)
        validate(fork['checkpoint_sha256']==summaries[4]['checkpoint_sha256'])
        validate(fork['index_sha256']!=summaries[4]['index_sha256'])
        only=consume(ctx,packet(2**64-1,A,B,[(0,pulse(2))]),0)
        validate(only['observed']==[1]+[0]*7)
        big=packet(41,A,B,list(long_rows()))
        result=consume(ctx,big,7319)
        validate(result['observed']==[15488]+[128]*7)
        validate(result['proposed']==[2048]*8)
        validate(result['typed_receipts']==81920 and result['suffix_forwards']==9065)
        return dict(schema='hepta.closed-consumer.synthetic.v1',authority='DENY_ALL',
                    external_actions=0,executed=False,synthetic_only=True,
                    input_sha256=sha256(small).hexdigest(), small_index=summaries[0]['index_sha256'],
                    split_points_verified=len(summaries), longest_generation_boundary=True,
                    valid_suffix_fork=True, negative_cases=rejected,
                    negative_total=sum(rejected.values()), long_stream=result,
                    source_sha256={name:sha256((Path(__file__).resolve().parent/name).read_bytes()).hexdigest()
                                   for name in ['main.rs','cells.rs','verify.py','run.py','test.py']})


if __name__=='__main__':
    print(json.dumps(check(sys.argv[1]),indent=2,sort_keys=True))
