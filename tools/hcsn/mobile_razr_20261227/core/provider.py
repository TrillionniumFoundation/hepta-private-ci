"""Authored finite-task HCSN renewal provider; no model teacher/action authority."""
from dataclasses import dataclass
import hashlib
import json
import math
from pathlib import Path
import struct
from types import MappingProxyType
import uuid
import numpy as np

MAGIC=b'HCSNRZR1'
HEADER=struct.Struct('<8s14I')
HEADER_VALUES=(1,0x01020304,64,4092,32,32,28,64,1,1,1,1,0,0)
INPUTS,WIDTH,OUTPUTS,STATE_WORDS=32,32,28,64
PARAMETERS,FILE_BYTES=4092,16432
SCHEMA='hepta.razr.hcsn-renewal.v1'
PROFILE='cpu-f64-prepare-f32-state-head.v1'
CALL_A,CALL_U,CALL_W=469/2474,2944/11133,640/3711
TENSORS=(('drive_weight',(32,32),0),('drive_bias',(32,),1024),
 ('time_weight',(32,32),1056),('time_bias',(32,),2080),
 ('gate_weight',(32,32),2112),('gate_bias',(32,),3136),
 ('head_weight',(28,32),3168),('head_bias',(28,),4064))
FEATURE_NAMES=('intent_known','intent_note','intent_flight','intent_product',
 'stage_entry','stage_form','stage_results','stage_verify',
 'candidate_visible','candidate_enabled','candidate_editable','candidate_clickable',
 'candidate_scrollable','candidate_back_available','candidate_target_match','observation_complete',
 'task_fields_complete','literal_available','goal_evidence_present','previous_effect_verified',
 'candidate_observe','candidate_click','candidate_set_text','candidate_finish',
 'uncertainty','budget_remaining','deadline_remaining','action_cost',
 'target_changed','current_owner_verified','prior_failed','bias_one')
HEAD_NAMES=('PERC.visible','PERC.enabled','PERC.target_match','PERC.complete',
 'MEM.prior_effect','MEM.target_changed','MEM.failure','MEM.history_activity',
 'PRED.progress','PRED.completion','PRED.effect','PRED.uncertainty',
 'CTRL.utility','CTRL.budget','CTRL.deadline','CTRL.risk',
 'VERIFY.owner','VERIFY.fields','VERIFY.observation','VERIFY.goal',
 'ACT.observe','ACT.click','ACT.set_text','ACT.finish',
 'LEARN.edit_need','LEARN.retention','LEARN.cost','LEARN.abstain')

def _readonly(value,dtype=np.float32):
    a=np.asarray(value,dtype=dtype)
    return np.frombuffer(a.tobytes(order='C'),dtype=a.dtype).reshape(a.shape)

def _numeric(value,shape,label,low=None,high=None):
    a=np.asarray(value)
    if a.shape!=shape or a.dtype.kind not in 'fiu':
        raise ValueError(f'{label}: finite real numeric shape {shape} required')
    if not isinstance(value,np.ndarray) and any(isinstance(v,(bool,np.bool_)) for v in np.asarray(value,dtype=object).flat):
        raise ValueError(f'{label}: bool is not a numeric coordinate')
    a=np.array(a,dtype=np.float64,copy=True)
    if not np.isfinite(a).all() or (low is not None and np.any(a<low)) or (high is not None and np.any(a>high)):
        raise ValueError(f'{label}: values outside declared finite domain')
    return a

def features(value):
    a=_numeric(value,(32,),'features',0.,1.)
    if a[31]!=1.: raise ValueError('explicit final bias-one coordinate required')
    # The public binary/device port stores FP32. Bounds are checked first;
    # conversion is explicit rounding, never domain clipping.
    return a.astype(np.float32).astype(np.float64)

def checked_state(value):
    return _numeric(value,(64,),'state',0.,1.).astype(np.float32).astype(np.float64)

def initial_state():
    return np.full(64,.5,dtype=np.float32)

@dataclass(frozen=True)
class Weights:
    tensors: object
    binary: bytes
    sha256: str
    def __getitem__(self,name): return self.tensors[name]

def read_weights_bytes(blob):
    if type(blob) is not bytes or len(blob)!=FILE_BYTES:
        raise ValueError('exact binary weight envelope required')
    if HEADER.unpack_from(blob)!=(MAGIC,*HEADER_VALUES):
        raise ValueError('weight header, schema or reserved fields differ')
    payload=np.frombuffer(blob,dtype='<f4',offset=64,count=4092)
    if not np.isfinite(payload).all() or np.any(np.abs(payload)>16):
        raise ValueError('finite weight coefficients bounded by 16 required')
    tensors={name:payload[offset:offset+math.prod(shape)].reshape(shape) for name,shape,offset in TENSORS}
    return Weights(MappingProxyType(tensors),blob,hashlib.sha256(blob).hexdigest())

def load_weights(path,*,expected_sha256=None):
    with Path(path).open('rb') as f: blob=f.read(FILE_BYTES+1)
    result=read_weights_bytes(blob)
    if expected_sha256 is not None and expected_sha256!=result.sha256:
        raise ValueError('expected model digest differs')
    return result

def encode_weights(tensors):
    if set(tensors)!={n for n,_,_ in TENSORS}: raise ValueError('exact tensor set required')
    chunks=[]
    for name,shape,_ in TENSORS:
        a=_numeric(tensors[name],shape,name,-16,16).astype('<f4')
        if not np.isfinite(a).all(): raise ValueError('nonfinite F32 weight')
        chunks.append(a.tobytes(order='C'))
    return HEADER.pack(MAGIC,*HEADER_VALUES)+b''.join(chunks)

def write_weights(path,tensors):
    blob=encode_weights(tensors)
    with Path(path).open('xb') as f: f.write(blob)
    return read_weights_bytes(blob)

def literal_weights():
    """Authored numerical heuristic assignment; no samples, RNG or teacher."""
    t={name:np.zeros(shape,np.float32) for name,shape,_ in TENSORS}
    t['drive_weight'][:]=2.5*np.eye(32);t['drive_bias'][:]=-1.25
    t['time_weight'][:,25]=.2
    p=(.35-.05)/.95;t['time_bias'][:]=math.log(p/(1-p))
    t['gate_weight'][:]=.25*np.eye(32);t['gate_bias'][:]=1.
    terms=({8:1},{9:1},{14:1},{15:1},{19:1},{28:1},{30:1},{i:1/32 for i in range(32)},
      {5:.5,6:.5,30:-.3},{18:1},{19:1},{24:1},
      {14:.8,19:.6,16:.4,27:-.5,24:-.8,30:-.5},{25:1},{26:1},{24:.5,30:.5,29:-.5},
      {29:1},{16:1},{15:1},{18:1},
      {20:1.5,24:.4,28:.3,27:-.2},
      {21:1.5,8:.5,9:.5,11:.8,14:1,29:.5,24:-.6,30:-.8,27:-.4},
      {22:1.5,8:.5,9:.5,10:1,17:1,29:.5,24:-.7,30:-.8,27:-.4},
      {23:1.5,18:1,19:1,7:.5,24:-.8,30:-.8},
      {30:1,24:.5},{19:1,30:-1},{27:1},{24:1,30:1,29:-1})
    for row,mapping in enumerate(terms):
        for col,value in mapping.items(): t['head_weight'][row,col]=value
    return t

def _sigmoid(x):
    x=np.asarray(x,dtype=np.float64);mask=x>=0;out=np.empty_like(x)
    out[mask]=1/(1+np.exp(-x[mask]));e=np.exp(x[~mask]);out[~mask]=e/(1+e)
    return out

def prepare_coefficients(drive_pre,time_pre):
    drive=_numeric(drive_pre,(32,),'drive preactivation')
    time=_numeric(time_pre,(32,),'time preactivation')
    x=.825-drive;y=np.maximum(x,0.);z=np.exp(-y);zz=z*z;gap0=-np.expm1(-y)
    call=gap0*gap0*(CALL_A*(2+z)+CALL_U*(3+2*z+zz))+CALL_W*(y*zz*zz-gap0)
    put=(1+3*y)*np.exp(-3*y)
    hit=np.where(x>=0,(.625+.5*y)*zz,1-.375*np.exp(2*np.minimum(x,0.)))
    call,put,hit=(np.clip(v,0.,1.) for v in (call,put,hit))
    dt=.05+.95*_sigmoid(time);rate=.5+hit;equilibrium=.5/rate
    steady=(3*call+9*put+4*equilibrium*hit)/16
    db=np.exp(-.75*dt);da=np.exp(-rate*dt);gap=(rate-.75)*dt
    near=np.abs(gap)<1e-4;blend=np.empty_like(gap)
    blend[near]=1+gap[near]*(-.5+gap[near]*(1/6-gap[near]/24))
    blend[~near]=-np.expm1(-gap[~near])/gap[~near]
    g=.75*.25*hit*dt*db*blend
    rb=-np.expm1(-.75*dt)*steady-g*equilibrium;ra=-np.expm1(-rate*dt)*equilibrium
    if min(float(np.min(v)) for v in (db,da,g,rb,ra)) < -2e-15 or np.max(db+g+rb)>1+2e-15 or np.max(da+ra)>1+2e-15:
        raise ArithmeticError('affine coefficient invariant failed')
    values=dict(db=db,g=g,rb=rb,da=da,ra=ra,dt=dt,call=call,put=put,hit=hit)
    if not all(np.isfinite(v).all() for v in values.values()):
        raise ArithmeticError('nonfinite prepared coefficient')
    return values

@dataclass(frozen=True)
class Forward:
    state: np.ndarray
    heads: np.ndarray
    latent: np.ndarray
    coefficients: object

def step(weights,input_features,state):
    if not isinstance(weights,Weights): raise TypeError('verified Weights required')
    x,old=features(input_features),checked_state(state)
    def linear(name):
        # Explicit bias-first scalar reduction is shared with JavaCPU oracle.
        result=weights[name+'_bias'].astype(np.float64).copy()
        for j in range(32): result+=weights[name+'_weight'][:,j].astype(np.float64)*x[j]
        return result
    q=prepare_coefficients(linear('drive'),linear('time'));gate_pre=linear('gate')
    b,a=old[:32],old[32:]
    new=np.concatenate((q['db']*b+q['g']*a+q['rb'],q['da']*a+q['ra']))
    if not np.isfinite(new).all() or np.min(new)<0 or np.max(new)>1:
        raise ArithmeticError('computed state violates invariant')
    new=_readonly(new)
    # The head consumes the actual stored F32 state and F32 latent SSBO values.
    latent=_readonly(6*(new[:32].astype(np.float64)-.375)*_sigmoid(gate_pre))
    raw=weights['head_bias'].astype(np.float64).copy()
    for j in range(32): raw+=weights['head_weight'][:,j].astype(np.float64)*float(latent[j])
    heads=_readonly(raw)
    if not np.isfinite(heads).all(): raise ArithmeticError('computed head is nonfinite')
    return Forward(new,heads,latent,MappingProxyType({k:_readonly(v,np.float64) for k,v in q.items()}))

def sequence(weights,sequence_features,state=None):
    x=np.asarray(sequence_features)
    if x.ndim!=2 or x.shape[0]<1 or x.shape[1]!=32: raise ValueError('nonempty [T,32] required')
    current=initial_state() if state is None else checked_state(state)
    outputs,states,latents=[],[],[]
    for event in x:
        result=step(weights,event,current);outputs.append(result.heads);states.append(result.state)
        latents.append(result.latent);current=result.state
    return dict(heads=np.stack(outputs),states=np.stack(states),latents=np.stack(latents),final_state=np.array(current,copy=True))

def protected_head_edit(weights,new_keys,new_values,protected_keys,*,tolerance=2e-6):
    """New W K=V, deltaW A=0; keys [33,N] include explicit final bias one.

    Only finite supplied keys are protected, not unseen tasks or open semantics.
    The candidate is separate and every equality is rechecked after F32 storage.
    """
    if not isinstance(weights,Weights) or type(tolerance) not in (int,float) or not 0<tolerance<=2e-5:
        raise ValueError('verified parent and bounded finite tolerance required')
    k,v,a=(np.asarray(z) for z in (new_keys,new_values,protected_keys))
    if k.ndim!=2 or a.ndim!=2 or v.ndim!=2 or k.shape[0]!=33 or a.shape[0]!=33 or v.shape!=(28,k.shape[1]) or not 1<=k.shape[1]<=64 or a.shape[1]>64:
        raise ValueError('edit key or target shapes out of contract')
    k=_numeric(k,k.shape,'new keys',-16,16);v=_numeric(v,v.shape,'new targets',-256,256)
    a=_numeric(a,a.shape,'protected keys',-16,16)
    if not np.all(k[-1]==1) or not np.all(a[-1]==1): raise ValueError('explicit bias-one keys required')
    w=np.column_stack((weights['head_weight'],weights['head_bias'])).astype(np.float64)
    _,singular,vh=np.linalg.svd(a.T,full_matrices=True)
    threshold=np.finfo(np.float64).eps*max(a.shape)*(singular[0] if len(singular) else 1.)
    rank=int(np.count_nonzero(singular>threshold));null=vh[rank:].T
    residual=v-w@k;free=null.T@k
    delta=residual@np.linalg.pinv(free)@null.T if null.shape[1] else np.zeros_like(w)
    candidate=(w+delta).astype(np.float32);converted=candidate.astype(np.float64)
    target_error=float(np.max(np.abs(converted@k-v)))
    protected_error=float(np.max(np.abs((converted-w)@a))) if a.shape[1] else 0.
    if not np.isfinite(candidate).all() or target_error>tolerance or protected_error>tolerance:
        raise ValueError('infeasible or quantized edit constraint failure')
    t={name:np.array(weights[name],copy=True) for name,_,_ in TENSORS}
    t['head_weight'],t['head_bias']=candidate[:,:32],candidate[:,32]
    edited=read_weights_bytes(encode_weights(t))
    receipt=dict(schema=SCHEMA+'.protected-head-edit',parent_sha256=weights.sha256,candidate_sha256=edited.sha256,
      protected_key_count=a.shape[1],new_key_count=k.shape[1],protected_rank=rank,editable_dimensions=int(null.shape[1]),
      target_max_abs_error=target_error,protected_max_abs_error=protected_error,target_tolerance=tolerance,
      changed_f32_head_coefficients=int(np.count_nonzero(candidate!=w.astype(np.float32))),
      semantics='explicit supplied raw latent keys and authored targets; finite-key retention only',
      objective_learned=False,old_llm_used=False,derivative_steps=0,optimizer_steps=0,device='cpu')
    return edited,receipt

@dataclass(frozen=True)
class Preview:
    token: str
    scope: str
    epoch: int
    revision: int
    weights_sha256: str
    forward: Forward

class Session:
    """Single-caller numerical state; no phone action or owner authorization."""
    def __init__(self,weights,scope,epoch=0):
        if not isinstance(weights,Weights) or type(scope) is not str or not 1<=len(scope)<=200:
            raise ValueError('verified weights and bounded scope required')
        if type(epoch) is not int or not 0<=epoch<=2**53-1: raise ValueError('bounded integer epoch required')
        self.weights,self.scope,self.epoch=weights,scope,epoch
        self.revision=0;self.state=initial_state();self._pending={}

    def _check(self,epoch,revision):
        if type(epoch) is not int or type(revision) is not int or epoch!=self.epoch or revision!=self.revision:
            raise ValueError('stale epoch or revision')
        if self.revision>=2**53-1: raise ValueError('revision exhausted')

    def preview(self,x,*,expected_epoch,expected_revision):
        self._check(expected_epoch,expected_revision)
        if len(self._pending)>=64: raise ValueError('candidate preview capacity exhausted')
        value=step(self.weights,x,self.state)
        ticket=Preview(uuid.uuid4().hex,self.scope,self.epoch,self.revision,self.weights.sha256,value)
        self._pending[ticket.token]=ticket
        return ticket

    def commit(self,ticket):
        if not isinstance(ticket,Preview) or self._pending.get(ticket.token) is not ticket or ticket.scope!=self.scope or ticket.epoch!=self.epoch or ticket.revision!=self.revision or ticket.weights_sha256!=self.weights.sha256:
            raise ValueError('preview is stale, foreign or already consumed')
        self._check(ticket.epoch,ticket.revision)
        self.state=np.array(ticket.forward.state,copy=True);self.revision+=1;self._pending.clear()
        return ticket.forward

    def run(self,x,*,expected_epoch,expected_revision):
        return self.commit(self.preview(x,expected_epoch=expected_epoch,expected_revision=expected_revision))

    def reset(self,*,expected_epoch,expected_revision):
        self._check(expected_epoch,expected_revision)
        self.state=initial_state();self.revision+=1;self._pending.clear()

    def adopt(self,weights,*,expected_epoch,expected_revision,parent_sha256):
        self._check(expected_epoch,expected_revision)
        if not isinstance(weights,Weights) or parent_sha256!=self.weights.sha256 or self.epoch>=2**53-1:
            raise ValueError('verified successor and exact current parent required')
        previous=self.weights.sha256;self.weights=weights;self.epoch+=1;self.revision=0
        self.state=initial_state();self._pending.clear()
        return dict(previous_sha256=previous,active_sha256=weights.sha256,epoch=self.epoch,
          state_policy='explicit reset on all adoption including rollback',production_admission=False)

    def snapshot(self):
        checked_state(self.state)
        return dict(schema=SCHEMA+'.session',profile=PROFILE,scope=self.scope,weights_sha256=self.weights.sha256,
          epoch=self.epoch,revision=self.revision,state_f32_le_hex=np.asarray(self.state,dtype='<f4').tobytes().hex())

    @classmethod
    def restore(cls,weights,scope,epoch,snapshot):
        fields={'schema','profile','scope','weights_sha256','epoch','revision','state_f32_le_hex'}
        if not isinstance(weights,Weights) or type(snapshot) is not dict or set(snapshot)!=fields:
            raise ValueError('snapshot envelope differs')
        if snapshot['schema']!=SCHEMA+'.session' or snapshot['profile']!=PROFILE or snapshot['scope']!=scope or snapshot['weights_sha256']!=weights.sha256 or type(snapshot['epoch']) is not int or snapshot['epoch']!=epoch or type(snapshot['revision']) is not int or not 0<=snapshot['revision']<=2**53-1 or type(snapshot['state_f32_le_hex']) is not str or len(snapshot['state_f32_le_hex'])!=512:
            raise ValueError('snapshot identity, shape or revision differs')
        state=checked_state(np.frombuffer(bytes.fromhex(snapshot['state_f32_le_hex']),dtype='<f4'))
        instance=cls(weights,scope,epoch);instance.state=state.astype(np.float32);instance.revision=snapshot['revision']
        return instance

def manifest(weights):
    return dict(schema=SCHEMA,file_bytes=FILE_BYTES,parameters=PARAMETERS,dtype='little-endian IEEE754 float32',
      header_format='<8s14I',header_values=list(HEADER_VALUES),sha256=weights.sha256,
      tensors=[dict(name=n,shape=list(s),offset_floats=o) for n,s,o in TENSORS],
      features=[dict(index=i,name=n,bounds=[0,1]) for i,n in enumerate(FEATURE_NAMES)],
      heads=[dict(index=i,name=n,units='author-defined raw advisory score') for i,n in enumerate(HEAD_NAMES)],
      state_layout='b[32] then ready[32]; default all 0.5',cpu_profile=PROFILE,
      parameter_origin='explicit authored coefficients; no old model, teacher or data fitting',
      action_authority=False,raw_language_capability=False,foundation_quality_established=False,
      recursive_self_improvement_established=False,phone_execution_evidence=False,gpu_execution_evidence=False,npu_execution_evidence=False)

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('--output',required=True);args=p.parse_args()
    output=Path(args.output);output.mkdir(parents=True,exist_ok=False)
    weights=write_weights(output/'weights.bin',literal_weights())
    (output/'manifest.json').write_text(json.dumps(manifest(weights),indent=2)+'\n')
    print(json.dumps(dict(output=str(output),sha256=weights.sha256,bytes=FILE_BYTES)))
