"""Find the first V2 failure. Verify rescue ports on actual trajectories.
All stimuli generated locally. No labels from any task dataset.
"""
import sys,os,json,tempfile
from pathlib import Path
os.environ.update(OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',CUDA_VISIBLE_DEVICES='')
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from slot_trace import need,digest,bootstrap,labels,full,np
from slot_intervals import intervals,qproof
from slot_native import Read,source
from slot_capacity import Tail

def replay(m,h,arm,decoder,word,mode):
    start=h.calls
    s=None;six=32;wrong=[0,0]
    for i,c in enumerate(word):
        bit=int(c)
        dt,tt={'unit':(1.,1.),'edges':(.5+bit,1.5-bit),'split':(0.,1e6)}[mode]
        _,s,_=h.pulse(m,s,bit,dt)
        y,s,_=h.pulse(m,s,None,tt)
        target=bit+2*(int(word[i-1])if i else 0)
        six,t=arm.six(six,bit)
        need(t==target and arm.answer(s)==target,'native digit')
        for j in [0,1]:
            wrong[j]+=int((1 if target&(1<<j)else -1)*y[4+j]<=0)
    a=float(s.ready[0,63])
    decoded=decoder.decode(a)
    need(decoded==word[-22:].zfill(22) and decoder.run(word,proof=True)==a,'tail decoder')
    return dict(word=word if len(word)<=24 else None,length=len(word),mode=mode,
              final_slot=a.hex(),floor7=int(128*a),last22=decoded,
              last_logits=y[4:6].tolist(),original_wrong_prefixes=wrong,repaired_wrong_prefixes=[0,0],
              calls=h.calls-start)

def cases(m,h,arm,decoder,capacity):
    x,y=capacity['witness']['words']
    a=replay(m,h,arm,decoder,x,'unit');b=replay(m,h,arm,decoder,y,'unit')
    need(a['final_slot']==b['final_slot']==capacity['witness']['common_hex'],'physical collision')
    c,d=[replay(m,h,arm,decoder,w,'unit')for w in ['01','000011']]
    need(c['floor7']==d['floor7']==80 and c['last22'][-2:]!=d['last22'][-2:],'precision collision')
    bad=[replay(m,h,arm,decoder,w,k)for w in ['0110001100','1110001100']for k in ['unit','edges','split']]
    need(all(v['last_logits'][1]>0 for v in bad),'original failure')
    # A long nonperiodic stream with long runs, no state resets.
    stream='0'*40+'1'*42+'01'*25+''.join(str(i.bit_count()%2)for i in range(256))
    heavy=[replay(m,h,arm,decoder,stream,k) for k in ['unit','edges']]
    need(heavy[0]['final_slot']==heavy[1]['final_slot'],'clock')
    # Outside-domain control. Same logical length but an omitted idle followed by an extra one.
    bad_phase=None
    for word in ('01','00','10','11'):
        s=None
        for bit in (int(word[0]),int(word[1]),None,None):
            _,s,_=h.pulse(m,s,bit,1.)
        if arm.answer(s)!=labels(word):
            bad_phase=dict(word=word,phase='pulse pulse idle idle',wrong=arm.answer(s),target=labels(word))
            break
    need(bad_phase is not None,'phase exception')
    return dict(collision=[a,b],floor7=[c,d],original_failures=bad,uninterrupted=heavy,
                stream_definition='40 zeros,42 ones,25 pairs of 01,parity(0..255)',phase_violation=bad_phase)

def run(src,deps,lease,loop):
    scripts=['slot_trace','slot_native','slot_intervals','slot_capacity','slot_run']
    output=dict(protocol='hepta-ready63-v2-physical-and-fixed-v1',
                scripts={k+'.py':digest(HERE/(k+'.py'))for k in scripts})
    with tempfile.TemporaryDirectory(dir=HERE)as tmp:
        m,h,output['identity']=bootstrap(src,deps,lease,loop,tmp)
        output['historical_model']=m.identity
        arm=Read(tmp)
        output['slots']=dict(coefficients=h.fixed,coefficients_hex=[[z.hex()for z in v]for v in h.fixed])
        output['intervals']=intervals(h.fixed)
        output['q6']=qproof(h.fixed,arm)
        th=Tail(h)
        history=th.proof();output['capacity']=history
        output['levels']=full(m,h,arm)
        output['examples']=cases(m,h,arm,th,history)
        for k in ['readslot','fixedslot']:
            need(digest(HERE/(k+'.hepta'))==arm.stats[k]['source'],'readout source')
            need(arm.stats[k]['compiler']==output['identity']['compiler'],'compiler')
        output['v9']=arm.stats
        output['operations']=dict(model_steps=h.calls//376,model_v8_affine_scalars=h.calls,
                 additional_ready_calls=th.calls,ready_rational_parity=th.verified)
    return output
if __name__=='__main__':
    if len(sys.argv) not in (3,5):raise SystemExit('python3 -IB slot_run.py SOURCE_TREE HEPTA_ROOT [LEASE_ROOT CAUSAL_DIR]')
    rest=sys.argv[3:] if len(sys.argv)==5 else [HERE.parent,HERE.parent/'causal_edit']
    print(json.dumps(run(*sys.argv[1:3],*rest),indent=2,sort_keys=True,allow_nan=False))
