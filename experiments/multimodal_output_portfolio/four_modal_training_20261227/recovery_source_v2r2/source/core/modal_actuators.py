"""Four actual output actuators; unexecuted, input-only new profile.

Text reuses the frozen T block. Numeric blocks consume actual current-state
features AND visible stencils. Only the selected missing block is adopted.
No target, old Tree, utility table or caller-supplied features are accepted.
"""
from dataclasses import dataclass
import re
import numpy as np
import natural400_adaptive_actor_core as core
import natural400_learned_composed as composed
import natural400_heads as heads
import natural400_media as media
import learned_mass_readout as readout
import text_block as text
from natural400_common import checked, owned, seal, finite_all, stable_tanh_derivative

PROFILE = 'natural400.four-modal-local-actuators.source.v1'
BLOCK_SIZES = (4, 64, 256, 192)  # shared parameter slots, NOT numerical action widths
NUMERIC_FEATURES = 18  # actual readout16 + visible hint + spread
PARAMETER_WORDS = 16140  # T6392 + (64+256+192)*19 + four drive vectors20


@dataclass(frozen=True)
class Owner:
    base_identity: str
    source_manifest_sha256: str
    text_owner: object
    weights: tuple
    biases: tuple
    drive_raw: np.ndarray
    beta: float
    identity: str

    def items(self):
        return tuple((n,a) for m in range(3) for n,a in
            (('numeric_w'+str(m+1),self.weights[m]),('numeric_b'+str(m+1),self.biases[m]))) + (('drive_raw',self.drive_raw),)

    def validate(self):
        if (re.fullmatch(r'[0-9a-f]{64}',self.base_identity) is None
                or re.fullmatch(r'[0-9a-f]{64}',self.source_manifest_sha256) is None
                or type(self.text_owner) is not text.BlockOwner
                or type(self.weights) is not tuple or type(self.biases) is not tuple
                or len(self.weights)!=3 or len(self.biases)!=3
                or type(self.beta) is not float or not 0<self.beta<=1):
            raise ValueError('Complete separate actuator owner')
        self.text_owner.validate()
        if (self.text_owner.base_owner_identity!=self.base_identity
                or self.text_owner.source_manifest_sha256!=self.source_manifest_sha256
                or self.text_owner.beta!=self.beta):
            raise ValueError('Shared T/base/source/beta binding')
        for m in range(3):
            checked(self.weights[m],(BLOCK_SIZES[m+1],18),'numeric residual weights')
            checked(self.biases[m],(BLOCK_SIZES[m+1],),'numeric residual bias')
            if np.any(np.abs(self.weights[m])>4) or np.any(np.abs(self.biases[m])>4):
                raise ValueError('New numeric box [-4,4]')
        checked(self.drive_raw,(4,5),'four physical drive parameters')
        if np.any(np.abs(self.drive_raw)>16):raise ValueError('Drive box [-16,16]')
        if seal(_domain(self),self.items())!=self.identity:
            raise ValueError('Actuator owner words changed')
        return self


def _domain(o):
    return ':'.join((PROFILE,'owner',o.base_identity,o.source_manifest_sha256,
                     o.text_owner.identity,o.beta.hex()))


def make_owner(base,text_owner,weights,biases,drive_raw,*,source_manifest_sha256,beta=1.0):
    if type(base) is not core.Owner:raise TypeError('Original complete base owner')
    base.validate()
    if type(weights) is not tuple or type(biases) is not tuple or len(weights)!=3 or len(biases)!=3:
        raise TypeError('Three explicit numeric parameter blocks')
    o=Owner(base.identity,source_manifest_sha256,text_owner,tuple(owned(x) for x in weights),
        tuple(owned(x) for x in biases),owned(drive_raw),beta,'')
    object.__setattr__(o,'identity',seal(_domain(o),o.items()))
    return o.validate()


def zero_owner(base,*,source_manifest_sha256,beta=1.0):
    """Explicit NEW initialization; original23 blocks are never reconstructed.

    Direct at root has original outputs. A paid segment may already change
    its selected baseline head; zero residual does not erase physical change.
    """
    t=text.make_owner(base,np.zeros((4,94,16),dtype='<f8'),np.zeros((4,94),dtype='<f8'),
        beta=beta,source_manifest_sha256=source_manifest_sha256)
    return make_owner(base,t,tuple(np.zeros((n,18),dtype='<f8') for n in BLOCK_SIZES[1:]),
        tuple(np.zeros(n,dtype='<f8') for n in BLOCK_SIZES[1:]),np.zeros((4,5),dtype='<f8'),
        source_manifest_sha256=source_manifest_sha256,beta=beta)


def _check_rows(rows):
    if type(rows) is not tuple or len(rows)!=4:raise TypeError('Four complete output rows')
    for m,d in enumerate(heads.DIMENSIONS):
        checked(rows[m],(64,257) if m==0 else (d,),'persistent complete output')
        if m and np.any(np.abs(rows[m])>1):raise ValueError('Numeric row outside [-1,1]')


@dataclass(frozen=True)
class OutputState:
    base_identity: str
    actuator_identity: str
    packet_identity: str
    rows: tuple
    history: tuple
    identity: str

    def validate(self):
        _check_rows(self.rows)
        if type(self.history) is not tuple or len(self.history)>5:
            raise ValueError('Four common root blocks plus at most one continuation block')
        if _output_id(self)!=self.identity:raise ValueError('Output words/history changed')
        return self


def _output_id(o):
    return seal(PROFILE+':output:'+repr((o.base_identity,o.actuator_identity,o.packet_identity,o.history)),
                tuple(('mode'+str(m),a) for m,a in enumerate(o.rows)))


def _new_output(base,owner,packet,rows,history):
    o=OutputState(base.identity,owner.identity,packet.identity,tuple(owned(x) for x in rows),tuple(history),'')
    object.__setattr__(o,'identity',_output_id(o))
    return o


def initial_output(base,owner,packet,actual_root_composed):
    owner.validate();base.validate();media.validate_packet(packet)
    composed.validate(base.head_owner,base.readout_weights,actual_root_composed)
    if owner.base_identity!=base.identity or len(actual_root_composed.head_tape.features)!=1:
        raise ValueError('N1 original owner/current-state composition')
    return _new_output(base,owner,packet,tuple(x[0] for x in actual_root_composed.head_tape.outputs),()).validate()


def selected_positions(packet,modality,block_index):
    media.validate_packet(packet)
    if type(modality) is not int or modality not in range(4) or type(block_index) is not int:
        raise ValueError('Four modalities and explicit input-only block index')
    if modality==0:
        if block_index!=0:raise ValueError('Frozen T uses its first four missing bytes')
        return text.positions(packet)
    if block_index!=0:raise ValueError('First profile repairs the complete fixed missing region')
    return packet.memories[modality].missing


def visible_stencil(packet,modality,positions):
    """Visible-only geometry; RGB v/127.5-1, PCM v/32768 (context features)."""
    if modality not in (1,2,3):raise ValueError('Numeric modality')
    media.validate_packet(packet)
    item=packet.memories[modality];hidden=frozenset(item.missing)
    hint=[];spread=[];anchors=[]
    for offset in positions:
        if offset not in hidden:raise ValueError('Only originally missing positions')
        if modality==1:
            y,rem=divmod(offset,96);x,c=divmod(rem,3)
            if not 8<=x<24 or not 8<=y<24:raise ValueError('32x32 center-hole geometry')
            ids=(96*y+3*7+c,96*y+3*24+c,96*7+3*x+c,96*24+3*x+c)
            factors=((24-x)/34.0,(x-7)/34.0,(24-y)/34.0,(y-7)/34.0)
        elif modality==2:
            if not 4000<=offset<12000:raise ValueError('Fixed PCM gap geometry')
            ids=(3999,12000);factors=((12000-offset)/8001.0,(offset-3999)/8001.0)
        else:
            frame,j=divmod(offset,3072)
            if frame not in (1,2):raise ValueError('Four-frame endpoint geometry')
            ids=(j,3*3072+j);factors=((3-frame)/3.0,frame/3.0)
        if any(j in hidden for j in ids):raise ValueError('Originally visible stencil only')
        vals=tuple((item.values[j]/32768.0 if modality==2 else item.values[j]/127.5-1.0) for j in ids)
        hint.append(sum(a*b for a,b in zip(factors,vals)))
        spread.append((max(vals)-min(vals))/2.0)
        anchors.append({'offset':offset,'visible_indices':ids,'visible_integer_words':
            tuple(item.values[j] for j in ids),'factors':factors,'normalized':vals})
    return {'hint':owned(hint),'spread':owned(spread),'anchors':tuple(anchors)}


def forward(base,owner,packet,actual_composed,previous,modality,block_index,*,retain_partial):
    """One missing-block adoption. Direct/paid use this same function.

    Retain the return before validate_return/codec. No hard-quality gradient.
    """
    if type(previous) is not OutputState:raise TypeError('Actual persistent output')
    base.validate();owner.validate();media.validate_packet(packet);previous.validate()
    composed.validate(base.head_owner,base.readout_weights,actual_composed)
    if (previous.base_identity!=base.identity or previous.actuator_identity!=owner.identity
            or previous.packet_identity!=packet.identity or owner.base_identity!=base.identity
            or not callable(retain_partial) or len(actual_composed.head_tape.features)!=1
            or len(previous.history)>=5):raise ValueError('Bound N1 source and finite history')
    positions=selected_positions(packet,modality,block_index)
    rows=list(previous.rows);edited=np.array(rows[modality],copy=True)
    result={'profile':PROFILE,'owner':owner,'packet_identity':packet.identity,
        'source_composed_identity':actual_composed.identity,'previous':previous,
        'modality':modality,'block_index':block_index,'positions':positions}
    if modality==0:
        bt=text.forward(base,owner.text_owner,packet,actual_composed,retain_partial=retain_partial)
        retain_partial({'phase':'text_block_return','value':bt})
        for offset in positions:edited[offset,33:127]=bt.text_output[offset,33:127]
        result['text_tape']=bt
    else:
        stencil=visible_stencil(packet,modality,positions)
        retain_partial({'phase':'visible_stencil_return','value':stencil})
        k=len(positions);features=actual_composed.head_tape.features[0]
        slots=tuple(j%BLOCK_SIZES[modality] for j in range(k))
        design=owned(np.column_stack((np.broadcast_to(features,(k,16)),stencil['hint'],stencil['spread'])))
        products=np.zeros((k,18),dtype='<f8');partial=np.zeros_like(products)
        affine=np.zeros(k,dtype='<f8');delta=np.zeros(k,dtype='<f8');raw=np.zeros(k,dtype='<f8')
        tanh_return=np.zeros(k,dtype='<f8')
        completed=0;component=-1
        try:
            for j,offset in enumerate(positions):
                total=0.0
                for component in range(18):
                    products[j,component]=float(owner.weights[modality-1][slots[j],component])*float(design[j,component])
                    total=total+float(products[j,component]);partial[j,component]=total
                affine[j]=total+float(owner.biases[modality-1][slots[j]])
                delta[j]=owner.beta*float(affine[j])
                raw[j]=float(actual_composed.head_tape.raws[modality][0,offset])+float(delta[j])
                tanh_return[j]=float(np.tanh(raw[j]))
                edited[offset]=(actual_composed.head_tape.outputs[modality][0,offset]
                    if delta[j]==0 else tanh_return[j])
                completed=j+1
        except BaseException as error:
            retain_partial({'phase':'failed_numeric_prefix','modality':modality,'positions':positions,
                'completed_coordinates':completed,'component':component,'design':design,'products':products,
                'partial_sums':partial,'affine':affine,'delta':delta,'new_raw':raw,
                'tanh_return':tanh_return,'partial_output':edited,
                'error':{'type':type(error).__name__,'message':str(error)},
                'remaining_zero_entries_are_placeholders':True})
            raise
        retain_partial({'phase':'complete_numeric_arithmetic','modality':modality,'positions':positions,
            'completed_coordinates':completed,'design':design,'products':products,
            'partial_sums':partial,'affine':affine,'delta':delta,'new_raw':raw,
            'tanh_return':tanh_return,'complete_selected_output':edited})
        result.update(stencil=stencil,slots=slots,design=design,products=owned(products),partial_sums=owned(partial),
                      affine=owned(affine),delta=owned(delta),new_raw=owned(raw),tanh_return=owned(tanh_return))
    rows[modality]=owned(edited)
    result['output']=_new_output(base,owner,packet,tuple(rows),
        previous.history+((modality,block_index,actual_composed.identity),))
    result['hard_payload_generated']=False;result['hard_quality_gradient_claimed']=False
    result['identity']=_tape_identity(result)
    return result


def _tape_identity(t):
    metadata=(t['owner'].identity,t['packet_identity'],t['source_composed_identity'],
              t['previous'].identity,t['output'].identity,t['modality'],t['block_index'],t['positions'])
    if t['modality']==0:
        metadata+=(t['text_tape'].identity,);items=()
    else:
        metadata+=(t['stencil']['anchors'],t['slots'])
        items=tuple((k,t[k]) for k in ('design','products','partial_sums','affine','delta','new_raw','tanh_return'))
        items+=(('hint',t['stencil']['hint']),('spread',t['stencil']['spread']))
    return seal(PROFILE+':tape:'+repr(metadata),items)


def validate_return(base,packet,actual_composed,tape):
    if type(tape) is not dict or tape.get('profile')!=PROFILE:raise TypeError('Actual modal return')
    owner=tape['owner'];owner.validate();tape['previous'].validate();tape['output'].validate()
    media.validate_packet(packet);composed.validate(base.head_owner,base.readout_weights,actual_composed)
    if (tape['packet_identity']!=packet.identity
            or tape['source_composed_identity']!=actual_composed.identity
            or owner.base_identity!=base.identity
            or any(x.base_identity!=base.identity or x.actuator_identity!=owner.identity
                   or x.packet_identity!=packet.identity for x in (tape['previous'],tape['output']))):
        raise ValueError('Source and complete output owner binding')
    if tape['identity']!=_tape_identity(tape):raise ValueError('Retained modal tape changed')
    m=tape['modality'];positions=selected_positions(packet,m,tape['block_index'])
    if positions!=tape['positions']:raise ValueError('Input-only coordinates changed')
    for other in range(4):
        mask=np.zeros_like(tape['output'].rows[other],dtype=bool)
        if other==m:
            if m==0:
                for j in positions:mask[j,33:127]=True
            else:mask[list(positions)]=True
        if tape['output'].rows[other][~mask].tobytes()!=tape['previous'].rows[other][~mask].tobytes():
            raise ValueError('Nonselected output word changed')
    if m==0:text.validate_return(base,packet,actual_composed,tape['text_tape'])
    else:
        k=len(positions)
        if tape['slots']!=tuple(j%BLOCK_SIZES[m] for j in range(k)):
            raise ValueError('Fixed shared numeric slot map changed')
        for key,shape in (('design',(k,18)),('products',(k,18)),('partial_sums',(k,18)),
                ('affine',(k,)),('delta',(k,)),('new_raw',(k,)),('tanh_return',(k,))):checked(tape[key],shape,'actual numeric '+key)
    return {'passed':True,'modality':m,'selected':positions,'output_identity':tape['output'].identity,
            'hard_codec_or_quality_proved':False}


def pullback_continuous(base,packet,actual_composed,tape,output_bars,*,apply_readout=True):
    """Real-expression VJP. Previous output is a separate edge, not discarded.

    Raw head bars bypass a second tanh derivative. All feature terms are added
    before ONE learned-readout pullback. Discrete positions/samples stay fixed.
    """
    validate_return(base,packet,actual_composed,tape)
    if type(apply_readout) is not bool:raise TypeError('Explicit readout aggregation mode')
    if type(output_bars) is not tuple or len(output_bars)!=4:raise TypeError('Four cotangents')
    for m,d in enumerate(heads.DIMENSIONS):
        checked(output_bars[m],(64,257) if m==0 else (d,),'modal output cotangent')
        if np.any(np.abs(output_bars[m])>2**20):raise ValueError('Bounded cotangent')
    m=tape['modality'];positions=tape['positions'];owner=tape['owner']
    previous=[a.copy() for a in output_bars]
    rawbars=[np.zeros((1,d),dtype='<f8') for d in heads.DIMENSIONS]
    featurebar=np.zeros((1,16),dtype='<f8')
    tw=np.zeros((4,94,16),dtype='<f8');tb=np.zeros((4,94),dtype='<f8')
    nw=[np.zeros_like(a) for a in owner.weights];nb=[np.zeros_like(a) for a in owner.biases]
    visible_bars=None
    if m==0:
        masked=np.zeros((1,64,257),dtype='<f8')
        for offset in positions:
            masked[0,offset,33:127]=output_bars[0][offset,33:127]
            previous[0][offset,33:127]=0
        pb=text.pullback_affine(tape['text_tape'],masked)
        tw,tb=pb['weight'],pb['bias'];featurebar+=pb['additional_features']
        rawbars[0]=masked.reshape(1,-1)
    else:
        bar=output_bars[m][list(positions)]*stable_tanh_derivative(tape['new_raw'])
        rawbars[m][0,list(positions)]=bar;previous[m][list(positions)]=0
        scaled=owner.beta*bar;k=len(positions)
        design_bar=np.zeros((k,18),dtype='<f8')
        for j,slot in enumerate(tape['slots']):
            nw[m-1][slot]+=scaled[j]*tape['design'][j];nb[m-1][slot]+=scaled[j]
            design_bar[j]=scaled[j]*owner.weights[m-1][slot]
        featurebar[0]+=design_bar[:,:16].sum(axis=0)
        visible_bars=owned(design_bar[:,16:])
    head_w=tuple(owned(b.T@actual_composed.head_tape.features) for b in rawbars)
    head_b=tuple(owned(b.sum(axis=0)) for b in rawbars)
    for j in range(4):featurebar+=rawbars[j]@base.head_owner.weights[j]
    rb=readout.pullback(actual_composed.readout_tape,featurebar) if apply_readout else None
    result={'previous_outputs':tuple(owned(x) for x in previous),
        'text_weight':owned(tw),'text_bias':owned(tb),
        'numeric_weights':tuple(owned(x) for x in nw),'numeric_biases':tuple(owned(x) for x in nb),
        'head_weights':head_w,'head_biases':head_b,'readout_weights':None if rb is None else rb['weights'],
        'state':None if rb is None else rb['state'],'feature_bar':owned(featurebar),'visible_stencil_bars':visible_bars,
        'readout_pullbacks':int(apply_readout),'initial_pullbacks':0,'input_pullbacks':0,
        'discrete_output_or_reward_derivative':False}
    finite_all((*head_w,*head_b,featurebar,tw,tb,*nw,*nb))
    if rb is not None:finite_all(tuple(rb['state'].values()))
    return result
