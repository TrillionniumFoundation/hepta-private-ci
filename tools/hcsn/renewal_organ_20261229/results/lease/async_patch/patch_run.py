"""Proof and native tests of a persistent two-bit suffix patch with an optional undo bit."""
import os,sys,tempfile,json,math,random
from pathlib import Path
from hashlib import sha256
os.environ.update(OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',CUDA_VISIBLE_DEVICES='')
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from patch_api import Port,pack,unpack
from patch_limit import collision,barriers
from async_native import coordinates
from async_run import capture
from async_bound import need,certify,ETA
def pin(path):return sha256(Path(path).read_bytes()).hexdigest()
def after(m,h,state,i,t):
    return h.pulse(m,state,i,t)[1]
def explore(m,h,arm):
    tests=dict(nodes=0,tri_covered=0,tri_early_wrong=0,all_payload_pairs=0,rollback=0,forks=0)
    def visit(s,y,r,count,depth):
        if not depth:return
        for digit in [None,0,1]:
            post=after(m,h,s,digit,.5+depth/8)
            q,log=arm.after(post,y)
            need(arm.reverse(post,q,log)==y,'rollback')
            tests['rollback']+=1
            x=coordinates(post)
            rn,ans=arm.tri(x,r)
            auth=y if digit is None else 2*(y%2)+digit
            n=count+int(digit is not None)
            need(q==auth,'online target')
            tests['nodes']+=1
            if n>=2:
                need(ans==auth,'warm ternary')
                tests['tri_covered']+=1
            elif ans!=auth:tests['tri_early_wrong']+=1
            for prev in range(4):
                code,token=arm.step(x,prev)
                need(code==(prev if digit is None else (prev*2+digit)%4),'payload transition')
                need(token==(0 if digit is None else prev//2) and arm.undo(x,code,token)==prev,'undo token')
                if digit is not None:
                    need(arm.undo(x,code^1,token)==-1,'incompatible low bit')
                else:need(arm.undo(x,code,1)==-1,'idle undo')
                tests['all_payload_pairs']+=1
            visit(post,q,rn,n,depth-1)
            need(arm.after(post,y)==(q,log),'nondestructive fork')
            tests['forks']+=1
    visit(m.initial(),0,2,0,7)
    need(tests['nodes']==sum(3**t for t in range(1,8)),'enumeration')
    for wrong in [-1,4,2**63-1]:
        need(arm.step([.6]*5,wrong)==(-1,-1),'bad code')
    for dst in [0.,-1.,math.inf,math.nan,1.]:
        for i in range(5):
            raw=[.7]*5;raw[i]=dst
            need(arm.step(raw,1)==(-1,-1),'ABI guard')
    need(arm.step(coordinates(m.initial()),0)==(-1,-1),'no pre-update callback')
    return tests

def five(m,h,arm,tmp):
    heads=['0','01','10','11']
    current=[];read=[];posts=[]
    for w in heads:
        s=m.initial();a=0
        for c in w+'2'*(90-len(w)):
            s=after(m,h,s,None if c=='2' else int(c),1.5)
            a,_=arm.after(s,a)
        current.append(a);read.append(tuple(coordinates(s)));posts.append(s)
    need(current==list(range(4))and len(set(read))==1,'five-slot lower bound')
    # Checkpoint is process-independent, not a copy of a feature or input stream.
    path=Path(tmp)/'bundle.bin'
    payload=pack(current);need(path.write_bytes(payload)==1,'checkpoint')
    recovered=unpack(path.read_bytes(),4)
    need(recovered==current and all(arm.after(s,q)==(q,0)for s,q in zip(posts,recovered)),'restore')
    # This is a distinct subsequent idle, unlike the offline comparison above.
    for code,s in zip(recovered,posts):
        post=after(m,h,s,None,1.5)
        need(arm.after(post,code)==(code,0),'restart')
    return dict(heads=heads,total_ticks=90,common=[x.hex() for x in read[0]],
       targets=current,packed_hex=payload.hex(),reopened=recovered,continuation_verified=True)

def adverse(m,h,arm):
    # These cases explicitly violate the exactly-once or aligned snapshot contract.
    s=after(m,h,m.initial(),1,1.)
    q,l=arm.after(s,0)
    double,_=arm.after(s,q)
    old=arm.reverse(s,q,l^1)
    need((q,double,old)==(1,3,2),'negative control')
    first,early=arm.tri(coordinates(s),2)
    t=after(m,h,m.initial(),0,1.)
    need(arm.tri(coordinates(t),2)==(2,2),'padded failure')
    # A spatially one-ULP loss of resolution can corrupt the 3-state update at a pulse.
    x=m.initial();z=0;r=2
    for d in [0,0]+[None]*80:
        x=after(m,h,x,d,1.5)
        z,_=arm.after(x,z);r,w=arm.tri(coordinates(x),r)
    need(z==w==0 and r==1,'high basin')
    x=after(m,h,x,1,1.5)
    v=coordinates(x)
    y=arm.tri(v,r)[1];y4=arm.step(v,z)[0]
    v[-1]=math.nextafter(v[-1],0.)
    wrong=arm.tri(v,r)[1];repeat4=arm.step(v,z)[0]
    need(y==y4==repeat4==1 and wrong==3,'one ULP')
    return dict(pulse_once=q,duplicated=double,wrong_undo=old,tri_first_zero_reply=2,
                last_symbol_ulp=dict(normal=y,ternary=wrong,binary_register=repeat4))

def run(src,deps,lease,loop,slot):
    sys.path.insert(0,str(Path(slot).resolve()))
    from slot_trace import bootstrap
    out=dict(protocol='hepta-hcsn-patch-v1',files={p:pin(HERE/p)for p in (
        'patch_api.py','patch_hia.py','patch_run.py','patch_limit.py')})
    with tempfile.TemporaryDirectory(dir=HERE)as tmp:
        m,h0,out['identity']=bootstrap(src,deps,lease,loop,tmp)
        h=capture(m,h0,tmp)
        report=json.loads((HERE.parent/'async_memory'/'async_report.json').read_text())
        need(m.identity==report['V2'] and report['proof']==json.loads(json.dumps(certify(h.rows))),
             'same classifier and bounds')
        need(report['dyadic_rows']==[[[x.hex()for x in row]for row in cs]for cs in h.rows],'coefficients')
        out.update(V2=m.identity,classifier=report['proof']['classifier'],margin=report['proof']['margin'],
                   classifier_error=str(ETA),proof_source=pin(HERE.parent/'async_memory'/'async_bound.py'))
        arm=Port(tmp)
        out['native']=arm.receipts
        out['barriers']=barriers(h)
        out['short']=explore(m,h,arm)
        out['five_only']=five(m,h,arm,tmp)
        out['counterexamples']=adverse(m,h,arm)
        out['four_full']=collision(m,h,(arm.step,arm.undo,arm.tri),['20','001','010','00011'],False)
        out['three_full']=collision(m,h,(arm.step,arm.undo,arm.tri),['101','110','011'],True)
        out['full_forward_v8_scalars']=h.calls+h0.calls
        out['full_forward_ticks']=out['full_forward_v8_scalars']//376
        out['extra_v8_scalars']=out['barriers']['calls']+sum(
              out[k]['extra_v8_mode_calls']for k in ['four_full','three_full'])
        need(all(x['compiler']==out['identity']['compiler']for x in arm.receipts.values()),'compiler')
    return out
if __name__=='__main__':print(json.dumps(run(*sys.argv[1:]),ensure_ascii=False,indent=2))
