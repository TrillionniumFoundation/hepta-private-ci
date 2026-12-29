"""Original 23-block owner restoration, plus explicitly NEW zero T parameters."""
import io,zipfile
import numpy as np
import natural400_input as inp
import natural400_heads as heads
import initial_walsh_field as initial
import learned_mass_readout as readout
import natural400_adaptive_actor_core as core
from natural400_kernel import FrozenInnovationKernel
from natural400_common import owned
from actor72_support import same_words
from tb2_inputs import _file
from tb2_contract import BASE_OWNER,KERNEL_ID,BETA
import text_block as block

SHAPES=dict(inp.SHAPES)
for _m,_d in enumerate(heads.DIMENSIONS):
    SHAPES['head_w'+str(_m)]=(_d,16);SHAPES['head_b'+str(_m)]=(_d,)
SHAPES.update({k:v for k,v in core.SHAPES.items() if k!='actor_mass'})
SHAPES.update({'initial_'+k:v for k,v in initial.SHAPES.items()})
SHAPES.update({'readout_'+k:v for k,v in readout.SHAPES.items()})
SHAPES['actor_mass']=(8,3)

def _members(raw,names,exact_total):
    if type(raw) is not bytes or len(raw)>8<<20:raise ValueError('Bounded actual archive')
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        infos=z.infolist();all_names=[i.filename for i in infos]
        if (len(all_names)!=exact_total or len(set(all_names))!=len(all_names)
            or any(i.is_dir() or i.flag_bits&1 or '/' in i.filename or '\\' in i.filename
                   or i.file_size>8<<20 for i in infos)
            or any(n+'.npy' not in all_names for n in names)):
            raise ValueError('Exact original NPZ member domain')
        return {n:z.read(n+'.npy') for n in names}

def _array(raw,shape):
    a=np.load(io.BytesIO(raw),allow_pickle=False,max_header_size=65536)
    if (type(a) is not np.ndarray or a.dtype.str!='<f8' or a.shape!=shape
        or not a.flags.c_contiguous or not np.isfinite(a).all()):
        raise ValueError('Complete finite original F64 block')
    return owned(a)

def arrays(owner):
    owner.validate();a={k:getattr(owner.input_weights,k) for k in inp.SHAPES}
    for m in range(4):a['head_w'+str(m)]=owner.head_owner.weights[m];a['head_b'+str(m)]=owner.head_owner.biases[m]
    a.update({k:getattr(owner,k) for k in core.SHAPES if k!='actor_mass'})
    a.update({'initial_'+k:getattr(owner.initial_weights,k) for k in initial.SHAPES})
    a.update({'readout_'+k:getattr(owner.readout_weights,k) for k in readout.SHAPES})
    a['actor_mass']=owner.actor_mass
    if tuple(a)!=tuple(SHAPES) or sum(x.size for x in a.values())!=829287:raise ValueError('All original23 blocks')
    return a

def _restore(a):
    iw=inp.weights(*(a[k] for k in inp.SHAPES))
    hw=heads.make_owner(tuple(a['head_w'+str(m)] for m in range(4)),tuple(a['head_b'+str(m)] for m in range(4)))
    ini=initial.make_owner(*(a['initial_'+k] for k in initial.SHAPES),mode='trainable_mixture')
    rw=readout.make_owner(*(a['readout_'+k] for k in readout.SHAPES))
    o=core.make_owner(iw,hw,ini,rw,*(a[k] for k in core.SHAPES if k!='actor_mass'),actor_mass=a['actor_mass'])
    if o.identity!=BASE_OWNER:raise ValueError('No recreation or replacement of the original owner')
    for k,v in arrays(o).items():same_words(v,a[k],'Restored '+k)
    return o

def load(admitted,meter,source_manifest):
    binding=admitted['binding']
    raw=meter.call('original_owner_file',_file,binding['owner_npz'],8<<20)
    parts=meter.call('original_owner_members',_members,raw,tuple(SHAPES),23)
    a={k:meter.call('original_owner_array',_array,parts[k],shape) for k,shape in SHAPES.items()}
    owner=meter.call('original_owner_restore',_restore,a)
    raw=meter.call('original_kernel_file',_file,binding['kernel_npz'],8<<20)
    parts=meter.call('original_kernel_members',_members,raw,('kernel_weight','kernel_bias'),63)
    kw=meter.call('original_kernel_array',_array,parts['kernel_weight'],(15,2))
    kb=meter.call('original_kernel_array',_array,parts['kernel_bias'],(2,))
    kernel=meter.call('original_kernel_restore',FrozenInnovationKernel,kw,kb)
    if kernel.source_id!=KERNEL_ID:raise ValueError('Actual frozen kernel identity')
    def make_zero(o,source):
        return block.make_owner(o,np.zeros((4,94,16),dtype='<f8'),np.zeros((4,94),dtype='<f8'),
            beta=BETA,source_manifest_sha256=source)
    zero=meter.call('new_zero_T_owner',make_zero,owner,source_manifest)
    if np.any(zero.weight!=0) or np.any(zero.bias!=0):raise ValueError('Explicit zero initialization')
    return owner,kernel,zero
