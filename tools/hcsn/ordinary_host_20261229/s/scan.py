"""One shared physical backbone per size. Q24 heads read F32 state after causal steps."""
from pathlib import Path
from hashlib import sha256
import os,sys,json,time
for k in ['OMP_NUM_THREADS','MKL_NUM_THREADS','OPENBLAS_NUM_THREADS','NUMEXPR_NUM_THREADS']:
    os.environ[k]='1'
os.environ['CUDA_VISIBLE_DEVICES']=''
from window import HERE,PLAN,sha,canonical,Q,features,unpack
from oracle import bank
sys.path.insert(0,str(HERE.parent/'o'))
from dual import LIB,ASM,here
import numpy as np

def scan(repo,assets,lib,size):
    repo=repo.resolve()
    sys.path.insert(0,str(repo))
    from tools.hcsn.physical_frames_20261229.run import Track,readouts,runtime
    from tools.hcsn.standalone_20261228.hcsn import normalize,renewal,HEADS,require
    from tools.hcsn.forward_panel_20261229.commit import quant,project
    assert sha(lib.read_bytes())==LIB
    assert sha((repo/'tools/hcsn/owner_tick_20261228/edit.hepta').read_bytes())==ASM
    os.environ['HIA_LOCAL_ARTIFACT']=str(lib.resolve())
    space=dict(np=np,require=require,EDIT_LIB=LIB,Path=Path,sha=sha,dig=lambda a:sha(a.tobytes()))
    exec(compile(here('edit.in'),'hia-native-edit','exec'),space)
    edit=space['edit_natively']
    initial,options=bank(repo,size)
    ids=[initial[0]]+[[c['weights_sha256'],c['seven_heads_sha256']] for c in options]
    frozen=json.loads((HERE.parent/'r'/(size+'.json')).read_bytes())['rows']
    replay=[json.loads(s['record']) for s in frozen]
    panel=[features(raw) for raw in unpack()]
    X=[json.loads(s['prompt'][5:])['input_q24'] for s in frozen]+panel[0]+panel[1]
    assert len(X)==259
    m=Track(assets,size)
    m.stream_hash=sha256()
    m.physical={}
    # Input blocks are independent under rowwise affine maps. Recurrences below
    # always receive only the preceding state from their own ordered stream.
    def affine(h,prefix):
        w,b=[m.tensor(prefix+'.'+part) for part in ['weight','bias']]
        return (np.asarray(h,dtype='<f8')@w.astype('<f8').T)+b
    h=affine(np.asarray(X,dtype='<f4')/np.float32(Q),'input_projection')
    probes=np.empty((3,m.layers,2,1,m.width),dtype='<f4')
    state_digest=sha256()
    for layer in range(m.layers):
        name='blocks.'+str(layer)+'.'
        z=normalize(h)
        drive=affine(z,name+'drive')
        clock=affine(z,name+'time')
        gate=affine(z,name+'gate')
        v=np.empty_like(drive)
        for i in range(len(X)):
            if i in (0,3,131):prev=None
            out,last=renewal(drive[None,i:i+1],clock[None,i:i+1],prev)
            v[i]=out[0,0]
            prev=last.astype('<f4')
            if i<3:probes[i,layer]=prev
            else:state_digest.update(prev.data)
        h+=(m.layers**-.5)*affine(v/(1+np.exp(-gate)),name+'out')
    h=h.astype('<f4')
    body=m.stream_hash.copy()
    for name in HEADS:
        for part in ('weight','bias'):m.tensor('heads.'+name+'.'+part)
    assert m.used==set(m.tensors) and m.modified==set(m.edited)
    assert m.stream_hash.hexdigest()==ids[0][0]
    parent=np.r_[m.physical['heads.PRED.weight'][0],m.physical['heads.PRED.bias'][0]]
    candidates=[parent]
    for i,rec in enumerate(options):
        patch=edit(parent[:-1],parent[-1],i)
        assert sha(patch.tobytes())==rec['patch_sha256']
        assert (assets/'pred'/f'{size}.s{i}.f32').read_bytes()==patch.tobytes()
        assert np.count_nonzero(parent.view('<u4')!=patch.view('<u4'))==rec['changed_f32']
        heads=sha256()
        full=body.copy()
        for key,t in m.physical.items():
            if key in ('heads.PRED.weight','heads.PRED.bias'):
                t=t.copy()
                t[0]=patch[:-1] if key.endswith('weight') else patch[-1]
            full.update(t.data)
            heads.update(t.data)
        assert [full.hexdigest(),heads.hexdigest()]==ids[i+1]
        candidates.append(patch)
    predictions=[]
    all_heads=sha256()
    for j,hidden in enumerate(h):
        v=quant(hidden)
        scores,identity=readouts(m,v)
        assert identity==ids[0][1] and len(scores)==28
        row=[project(c,v) for c in candidates]
        assert all(0<=p<=Q for p in row) and row[0]==scores[8]
        if j<3:
            item=replay[j]
            assert sha(hidden.tobytes())==item['hidden'],('probe hidden',j)
            assert sha(probes[j].tobytes())==item['state'],('probe state',j)
            scores[8]=row[2 if j==1 else 0]
            assert scores==item['scores_q24']
            assert row[2 if j==2 else 0]==item['alternate_q24']
        else:
            all_heads.update(np.asarray(scores,dtype='<i8').data)
            predictions.append(row)
    return dict(plan=PLAN,size=size,weights=ids,source=runtime(),head_hash=all_heads.hexdigest(),
        tensors=len(m.used),numel=m.counts['parameter_scalars'],body=body.hexdigest(),hia=LIB,
        state_hash=state_digest.hexdigest(),hidden_hash=sha(h[3:].tobytes()),inputs=sha(canonical(panel)),
        calibration_frames=3,all_scores=predictions)

if __name__=='__main__':
    t=time.perf_counter()
    result=scan(*map(Path,sys.argv[1:4]),sys.argv[4])
    print(json.dumps(result,sort_keys=True,separators=(',',':')))
    peak=next(int(line.split()[1])*1024 for line in Path('/proc/self/status').read_text().splitlines() if line.startswith('VmHWM:'))
    print(json.dumps(dict(size=result['size'],numpy=np.__version__,peak_bytes=peak,elapsed_ms=round((time.perf_counter()-t)*1000))),file=sys.stderr)
