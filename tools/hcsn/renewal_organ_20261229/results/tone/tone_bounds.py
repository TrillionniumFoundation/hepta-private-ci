"""Exact integer domain checks plus independent HIA and mouth-to-ear fixtures."""
from hashlib import sha256
from itertools import product
from pathlib import Path
import json,sys
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import tone_stem as m
import tone_cases as gen
import numpy as np
Q,S=m.Q,m.S
need=m.need


def exhaustive(w):
    # Check the inverse on every token sequence, in bounded-size blocks.
    # int64 area is safe: the sum of the convex products is <=Q*S=2**62.
    a,b=w.packet[0][2:4]
    u=np.arange(2,250,dtype='<i8')
    def push(x,t):
        return (a*x+b*(t<<16))//S
    first=push(0,u)
    need(np.array_equal(first,65280*u),'one')
    one=u[:,None]
    two=u[None,:]
    second=push(first[:,None],two)
    need(np.array_equal(second,255*(256*two+one)) and not (second%255).any(),'two')
    need(((second//255)%256==one).all() and ((second//255)//256==two).all(),'two inverse')
    checked=0
    maximum=0
    for v in u:
        final=push(second,v)
        need((final%255+1==one).all() and (final//255%256==two).all() and
             (final//255//256==v).all() and final.max()<=Q,'three inverse')
        checked+=final.size
        maximum=max(maximum,int(final.max()))
    n=first.size+second.size+checked
    need(2**23<n<=2**24,'capacity')
    return dict(one=first.size,two=second.size,three=checked,all=n,min_bits=(n-1).bit_length(),
                maximum=maximum,full_domain_inverse_failures=0,mode='batched integer identity')


def probe():
    weights=m.Weights()
    engine=m.h.CarryAssembly()
    report={'weight_sha256':weights.sha256,'checked_code_sha256':sha256(Path(__file__).read_bytes()).hexdigest(),
            'integer_enumeration':exhaustive(weights)}
    for u in range(2,250):
        need(m.unpack(m.put(engine,weights,0,u))==[m.untoken(u)],'one HIA')
    for triple in product(range(8),repeat=3):
        packet=0
        emitted=[]
        for p,d in zip(triple,(1,16,31)):
            packet=m.put(engine,weights,packet,m.token(p,d))
            emitted.append((p,d))
        need(m.unpack(packet)==emitted,'triple events')
        rel=m.relations(engine,weights,packet)
        need(rel==['same' if i==j else 'up' if i<j else 'down'
                   for i,j in zip(triple,triple[1:])],'triples')
    report['hia_sequences']=dict(single=248,all_pitch_triples=512,adjacent_pairs=1024,
                                 calls=engine.calls)
    # Four unguarded pushes erase the first event even with the HIA carry.
    def unguarded(u):
        state=0
        r=m.ZERO
        trace=[]
        for code in (u,11,20,29):
            y,r=m.checked(engine,(state,code<<16),weights.packet,r)
            state=y[0]
            trace.append([state,r[0]])
        return trace
    first=unguarded(2)
    second=unguarded(249)
    need(first[2]!=second[2] and first[3]==second[3]==[255*(256*29+20)+11,(255-11)*(S//256)],
         'fourth transition collision')
    try:
        m.put(engine,weights,first[2][0],29)
    except m.Reject as e:
        need(str(e)=='more_than_three_events','fourth rejection')
    else:
        raise AssertionError('capacity')
    report['fourth_event']=dict(first_tokens=[2,249],tail=[11,20,29],
        before_fourth=[first[2],second[2]],both_after_fourth=first[3],guard_rejects=True)
    # The finite vote bound is uniform over all eight lanes; the worst sequence
    # is the same active pitch repeated. Test one step beyond the admitted limit.
    c=0
    r=weights.vote_initial
    for n in range(1,4098):
        x=(c,)+(0,)*7+(Q,)+(0,)*9
        y,r=m.checked(engine,x,weights.votes,r)
        c=y[0]
        if n<=4096:
            need(c==n and r[0]==S//2-(S//Q)*n*(n-1)//2,'counter induction')
    need(c==4096,'sharp vote limit')
    # With no carry at all, the count stalls after one occurrence.
    a,_=m.checked(engine,(0,)*8+(Q,),weights.votes,m.ZERO)
    b,_=m.checked(engine,(a[0],)+(0,)*7+(Q,),weights.votes,m.ZERO)
    need(a[0]==b[0]==1,'counter no-carry control')
    report['counter']=dict(last_exact=4096,at_4097=c,without_carry_at_2=b[0])
    # Same waveform can be intended as one note or two adjacent unmarked notes.
    cycle=.32*np.sin(2*np.pi*13*np.arange(512)/512)
    one=gen.pcm(np.tile(cycle,8))
    two=gen.pcm(np.concatenate([np.tile(cycle,4),np.tile(cycle,4)]))
    need(one==two,'unmarked boundary')
    observed=m.analyze(one,weights,engine)
    need(observed['events']==[(3,8)],'single unmarked note')
    # An interior one-frame erasure leaves one event but removes one count.
    gap=gen.pcm(np.concatenate((np.tile(cycle,4),np.zeros(512),np.tile(cycle,4))))
    gap2=gen.pcm(np.concatenate((np.tile(cycle,4),np.zeros(1024),np.tile(cycle,4))))
    a=m.analyze(gap,weights,engine)
    b=m.analyze(gap2,weights,engine)
    need(a['events']==[(3,8)] and b['events']==[(3,4),(3,4)],'two-frame gate')
    report['unmarked']=dict(identical_pcm_and_header=one==two,one_interpretation=[[3,8]],
        alternative=[[3,4],[3,4]],one_erasure=a['events'],two_erasures=b['events'])
    for bad in (1,255,256,Q):
        try:
            m.unpack(bad)
        except ValueError:
            continue
        raise AssertionError('invalid packet')
    neg=[(gen.pcm(np.zeros(512*4)),'no_event'),(gen.pcm(np.tile(cycle,32)),'more_than_31_detected_frames'),
         (gen.pcm(np.tile(np.concatenate((cycle,np.zeros(1024))),4)),'more_than_three_events')]
    for body,reason in neg:
        output=m.analyze(body,weights,engine)
        need(not output['accepted'] and output['reason']==reason,'out of domain')
    report['negative_controls']=dict(invalid_packets=4,rejected_audio=len(neg))
    report.update(total_hia_calls=engine.calls,backend=engine.backend)
    return report


if __name__=='__main__':
    print(json.dumps(probe(),sort_keys=True,indent=1))
