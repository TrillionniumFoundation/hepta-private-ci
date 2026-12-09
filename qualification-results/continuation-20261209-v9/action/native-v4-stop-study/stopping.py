"""Causal replay of original core, physically rendered alternatives, and two frozen stopping predictors."""
import collections,hashlib,json,math,os,random,resource,statistics,subprocess,sys,time
from dataclasses import replace
from fractions import Fraction
from pathlib import Path
import numpy as np
import torch
S=Path(__file__).resolve().parent
ROOT=S.parent
sys.path.insert(0,str(ROOT))
from scripts.joint_generation_v4_codecs import commit_mean,flush_mean
from scripts.joint_generation_v4_io import DeliveryObservation,read_packet
from scripts.joint_generation_v4_model import ACTIONS,JointGeneratorV4
from scripts.joint_generation_v4_ndu import choose

MENU=['stop','shared','image','verify']
TOLL=.0001
def sha(b):return hashlib.sha256(b).hexdigest()
def packed(v):return (json.dumps(v,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
def write(p,v):
    with p.open('xb') as f:f.write(packed(v));f.flush();os.fsync(f.fileno())
    return sha(p.read_bytes())
def read(p,pin=None):
    b=p.read_bytes()
    if pin and sha(b)!=pin:raise ValueError('changed immutable input')
    return json.loads(b)
def create_model():
    s=ROOT/'calibrated-model';receipt=read(s/'RESULT.json');packet=(s/'weights.heptapk').read_bytes()
    assert sha(packet)==receipt['weights']==sys.argv[2]
    _,tensors=read_packet(packet);model=JointGeneratorV4(width=32,depth=1).eval();model.load_state_dict(tensors,strict=True)
    assert sha(model.export_weights())==sys.argv[2]
    return model
def image_bytes(r,i):
    # Each task uses a different public image, with a held-out seed for confirmation.
    a=[r.randrange(256) for _ in range(3)];b=[r.randrange(256) for _ in range(3)];phase=r.randrange(4);kind=i%4
    def pixel(x,y,k):
        if kind==0:return a[k] if (x//3+y//3+phase)%2 else b[k]
        if kind==1:return round((a[k]*(15-x)+b[k]*x)/15)
        if kind==2:return a[k] if x%4==phase or y%5==phase else b[k]
        return (a[k]+x*(k+1)+y*b[k])%256
    return bytes(pixel(x,y,k) for y in range(16) for x in range(16) for k in range(3))
def worlds(model,phase):
    seed=(S/(phase+'-SEED.bin')).read_bytes();assert sha(seed)==read(ROOT/'FROZEN.json')['seeds'][phase]
    r=random.Random(seed);ws=[]
    for i in range(48):
        target=image_bytes(r,i);matrix=np.frombuffer(target,dtype=np.uint8).reshape(16,16,3).copy()
        px=torch.from_numpy(matrix).permute(2,0,1).unsqueeze(0).double()/255
        public={'image':px,'image_mask':torch.ones_like(px),'audio':torch.zeros((1,1024),dtype=torch.float64),
                'video':torch.zeros((1,4,3,16,16),dtype=torch.float64)}
        for key in ('audio','video'):public[key+'_mask']=torch.zeros_like(public[key])
        label=(phase+' '+str(i)+' '+['pattern','ramp','edges','stripes'][i%4]).encode();public['tokens']=torch.tensor([list(label)],dtype=torch.float64)
        state=model.encode(public);total=100000+r.randrange(200000);actions=[];steps=1+(i%5)
        for j in range(steps):
            a=r.choice(['shared','image','verify']);state=model.advance(state,a,public);actions.append(a)
        obs=DeliveryObservation(1,0,total,total-steps*1000,hashlib.sha256(target).digest())
        n=i%4;prefix=b''
        if n:state,obs,prefix=commit_mean(model,state,obs,0,n)
        ws.append((state,obs,public,target,prefix,actions))
    return ws
def root_plan(model,state,obs,public):
    z=choose(model,state,obs,public);score=[float(z.scores[k]) if z.scored[k] else None for k in range(7)]
    legal=model.inspect(state,obs)['policy.legal_mask'].bool().flatten().tolist()
    assert [ACTIONS[k] for k,v in enumerate(legal) if v]==['shared','image','verify','stop']
    return dict(choice=ACTIONS[z.action],scores=score,legal=legal,scored=list(z.scored),forecasts=z.forecasts,trace=z.trace_sha256)
def state_pin(state):
    h=hashlib.sha256()
    for layer in state.core:
        for k,v in sorted(layer.items()):h.update(k.encode());h.update(v.detach().numpy().astype('<f8').tobytes())
    return h.hexdigest()
def inspect(model,ws):
    rows=[]
    for i,(st,o,p,t,pref,actions) in enumerate(ws):
        clean=model.core.initial_state(1,content=st.context);other=ws[(i-1)%len(ws)][0].core
        cases={'full':st,'reset_core':replace(st,core=clean),'foreign_core':replace(st,core=other)}
        plans={k:root_plan(model,v,o,p) for k,v in cases.items()}
        next_state=st
        while next_state.steps<6:next_state=model.advance(next_state,'shared',p)
        force=model.inspect(next_state,o)['policy.legal_mask'].bool().flatten().tolist()
        assert force==[False]*6+[True]
        ts=np.frombuffer(t,np.uint8).astype(float).reshape(256,3)/255;pix=48*o.cursors[0]
        seen=np.frombuffer(o.committed[0][-pix:],np.uint8).astype(float)/255 if pix else []
        error=float(np.mean((seen-ts.flatten()[:pix])**2)) if pix else 0.
        x=[st.steps/6,o.remaining_fraction,o.cursors[0]/16,*ts.mean(0).tolist(),*ts.std(0).tolist(),error]
        margin=[plans['full']['scores'][ACTIONS.index(k)]-plans['full']['scores'][6] for k in MENU[1:]]
        rows.append(dict(index=i,source_core=state_pin(st),reset_core=state_pin(cases['reset_core']),foreign_core=state_pin(cases['foreign_core']),
                         plans=plans,current_steps=st.steps,prior_actions=actions,prefix_sha=sha(pref),public_target=sha(t),observations=list(o.features()),
                         forced_mask=force,public_features=x,augmented_features=x+margin))
    return rows
def render(model,world,name):
    state,obs,public,_,prefix,_=world
    if name!='stop':
        state=model.advance(state,name,public);obs=replace(obs,budget_remaining=obs.budget_remaining-1000)
    state=model.advance(state,'stop',public);state,obs,delta=flush_mean(model,state,obs)
    assert state.stopped and obs.cursors[0]==16
    return prefix+delta
def external_observe(model,ws,policies,path):
    path.mkdir();manifest=[];known=[]
    for i,world in enumerate(ws):
        base=path/str(i);base.mkdir();ref=base/'reference.rgb';ref.write_bytes(world[3])
        for arm,action in policies[i].items():
            f=base/(arm+'.hgc2')
            if action=='direct':
                import struct
                data=b'P6\n16 16\n255\n'+world[3]
                frame=b'HGC2'+struct.pack('<BIII',0,0,16,len(data))+data
            else:frame=render(model,world,action)
            f.write_bytes(frame);manifest.append(dict(file=str(f),target=str(ref)));known.append((i,arm,action))
    started=time.monotonic_ns()
    z=subprocess.run([sys.executable,'-I','-S',str(S/'assess_ppm.py')],input=packed(manifest),capture_output=True,timeout=90,check=True)
    outputs=json.loads(z.stdout);assert len(outputs)==len(known);rows=[{} for _ in ws]
    for (i,arm,a),o in zip(known,outputs,strict=True):rows[i][arm]=dict(action=a,loss=o['mse']+TOLL*(a not in ('direct','stop')),**o)
    write(path/'OBSERVED.json',dict(records=rows,external_wall_ns=time.monotonic_ns()-started,actual_files=len(outputs)))
    return rows
def train(rows,out,fn):
    x=np.array([t[fn] for t in rows]);mu=x.mean(0);sd=x.std(0);sd[sd<1e-12]=1.;x=(x-mu)/sd
    # The intercept is the empirical outcome mean. Other coefficients use unit ridge regularization.
    ys=np.array([[o['stop']['loss']-o[a]['loss'] for a in MENU[1:]] for o in out]);base=ys.mean(0)
    coeff=np.linalg.solve(x.T@x+np.eye(x.shape[1]),x.T@(ys-base))
    return dict(feature=fn,mean=mu.tolist(),scale=sd.tolist(),intercept=base.tolist(),coefficients=coeff.tolist())
def predict(row,head):
    x=(np.array(row[head['feature']])-head['mean'])/head['scale'];v=x@np.array(head['coefficients'])+head['intercept']
    score=[0.,*v.tolist()];return MENU[int(np.argmax(score))]
def signs(x,y):
    w=sum(a<b for a,b in zip(x,y,strict=True));l=sum(a>b for a,b in zip(x,y,strict=True));n=w+l
    return dict(lower=w,higher=l,ties=len(x)-n,p=str(Fraction(sum(math.comb(n,j) for j in range(w,n+1)),2**n)))
def main():
    torch.set_num_threads(1);torch.set_num_interop_threads(1);mode=sys.argv[1];m=create_model()
    with torch.no_grad():
        phase='dev' if mode=='calibrate' else 'confirm';w=worlds(m,phase)
        if mode=='calibrate':
            fold=S/'calibration';fold.mkdir();rows=inspect(m,w);write(fold/'PLANNED-ROOTS.json',rows)
            out=external_observe(m,w,[{k:k for k in MENU} for _ in w],fold/'actual')
            assert all(q['verify']['ppm_sha']==q['stop']['ppm_sha'] for q in out)
            heads={k:train(rows,out,fn) for k,fn in [('public','public_features'),('augmented','augmented_features')]}
            print('HEADS',write(fold/'HEADS.json',heads),flush=True)
        elif mode=='seal':
            fold=S/'confirmation';fold.mkdir();heads=read(S/'calibration/HEADS.json',sys.argv[3]);rows=inspect(m,w);plans=write(fold/'PLANNED-ROOTS.json',rows);opts=[]
            for row in rows:
                choices={k:v['choice'] for k,v in row['plans'].items()};choices.update({k:predict(row,v) for k,v in heads.items()});choices.update(stop='stop',direct='direct');opts.append(choices)
            print('CHOICES',write(fold/'SEALED.json',dict(choices=opts,plans=plans,source_weights=sys.argv[2],heads=sys.argv[3],confirm_observed=0)),flush=True)
        elif mode=='judge':
            fold=S/'confirmation';seal=read(fold/'SEALED.json',sys.argv[3]);assert seal['confirm_observed']==0
            choices=seal['choices'];selected=external_observe(m,w,choices,fold/'selected')
            census=external_observe(m,w,[{k:k for k in MENU} for _ in w],fold/'unselected-census')
            assert all(q['verify']['ppm_sha']==q['stop']['ppm_sha'] for q in census)
            assert all(o[k]['ppm_sha']==c[a]['ppm_sha'] for o,c,opts in zip(selected,census,choices) for k,a in opts.items() if a!='direct')
            keys=list(selected[0]);vals={k:[q[k]['loss'] for q in selected] for k in keys};tests={k:signs(vals['augmented'],vals[k]) for k in ['public','stop','full']}
            means={k:statistics.mean(v) for k,v in vals.items()};rows=read(fold/'PLANNED-ROOTS.json',seal['plans']);rr={}
            for key in ('reset_core','foreign_core'):
                deltas=[abs(t['plans'][key]['scores'][k]-t['plans']['full']['scores'][k]) for t in rows for k in [0,1,5,6]]
                rr[key]=dict(flipped=sum(t['plans'][key]['choice']!=t['plans']['full']['choice'] for t in rows),max_abs=max(deltas),mean_abs=statistics.mean(deltas))
            oracle=statistics.mean(min(v['loss'] for v in q.values()) for q in census);gate=all(means['augmented']<means[k] and Fraction(tests[k]['p'])<=Fraction(1,40) for k in ['public','stop']) and means['augmented']<=means['full']
            result=dict(source_weights=sys.argv[2],choices=sys.argv[3],unique_confirm=48,calibration_rendered=192,confirmation_selected=len(keys)*len(rows),confirmation_census=192,
                        mean_normalized_loss=means,oracle_on_menu=oracle,selected_action_counts={k:dict(collections.Counter(x[k] for x in choices)) for k in keys},
                        admissible_roots=len(rows),forced_at_six=sum(t['forced_mask']==[False]*6+[True] for t in rows),core=rr,
                        verify_stop_identical=sum(q['verify']['ppm_sha']==q['stop']['ppm_sha'] for q in census),tests=tests,gate=gate,
                        peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
            print('RESULT',write(fold/'RESULT.json',result),json.dumps(result),flush=True)
        else:raise ValueError(mode)
if __name__=='__main__':main()
