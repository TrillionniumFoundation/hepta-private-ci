"""Two bounded supervised shared-T proposals; no hard-codec or NDU gradient claim."""
from fractions import Fraction as F
from collections.abc import Mapping
import math
import numpy as np
from scipy.optimize import linprog
from scipy.sparse import coo_matrix
from natural400_common import owned
from actor72_support import digest
import neural_media_codecs as codec
import text_block as block
from tb2_alignment import propose
from tb2_contract import BETA,LP_METHOD,LP_OPTIONS
from tb2_box_projection import project_parameters

VARIABLES=6393

def _plain_solver(x):
    # This is transport of every actual OptimizeResult field, not a success
    # filter. Ordinary status failure, None and nonfinite raw numeric returns
    # remain observable before any proposal-validation assertion.
    if x is None or type(x) in (str,bool,int,float,np.ndarray):return x
    if isinstance(x,np.generic):return x.item()
    if isinstance(x,Mapping):return {str(k):_plain_solver(v) for k,v in x.items()}
    if type(x) is tuple:return tuple(_plain_solver(v) for v in x)
    if type(x) is list:return [_plain_solver(v) for v in x]
    raise TypeError('Unexpected SciPy returned transport type '+type(x).__name__)

def _samples(base,public,targets,kind,meter):
    samples=[]
    points=((),) if kind=='strong_direct_T' else tuple(base[0])
    for i in (0,1):
        for path in points:
            g=base[i][path];packet=public['packets'][i]
            selected=block.positions(packet)
            def align(old,target,pos):
                return propose(old,target,pos,retain_partial=lambda x:meter.snapshot('alignment_failed_prefix',x))
            a=meter.call('finite_text_alignment',align,g['emitted']['payloads'][0],bytes(targets[i][1]),selected)
            actual=meter.call('text_distance_reference',codec.edit_distance,a['proposed_bytes'],a['target'])
            previous=meter.call('text_distance_reference',codec.edit_distance,a['incumbent'],a['target'])
            if actual!=a['minimum_distance'] or actual>previous:raise ValueError('Independent complete byte distance')
            t=g['terminal_composed']
            samples.append({'ordinal':i,'path':path,'packet_identity':packet.identity,
                'composed_identity':t.identity,'feature_words':owned(t.head_tape.features[0]),
                'original_text':owned(t.head_tape.outputs[0][0]),'alignment':a,
                'original_distance':previous,'source_generation_capture':g['tb2_complete_capture']})
    return tuple(samples)

def matrix(samples):
    if type(samples) is not tuple or len(samples) not in (2,10):raise ValueError('One fixed complete sample domain')
    rows=[];cols=[];data=[];rhs=[];spec=[]
    def index(slot,c,j):return (slot*94+c)*17+j
    for sample_id,s in enumerate(samples):
        x=tuple(float(v) for v in s['feature_words'])+(1.,)
        if len(x)!=17 or not all(math.isfinite(v) and abs(v)<=1+2**-24 for v in x):
            raise ValueError('Actual bounded learned16 feature')
        selected=s['alignment']['selected_positions'];labels=s['alignment']['labels']
        for slot,(offset,char) in enumerate(zip(selected,labels)):
            t=char-33
            for c in range(94):
                if c==t:continue
                k=len(rhs)
                for j,f in enumerate(x):
                    rows.extend((k,k));cols.extend((index(slot,t,j),index(slot,c,j)))
                    data.extend((-BETA*f,BETA*f))
                rows.append(k);cols.append(6392);data.append(1.)
                gap=float(s['original_text'][offset,33+t])-float(s['original_text'][offset,33+c])
                rhs.append(gap);spec.append((sample_id,slot,offset,t,c))
    if not 0<len(rhs)<=3720 or len(data)>130200:raise ValueError('Finite LP row/nonzero domain')
    objective=np.zeros(VARIABLES,dtype='<f8');objective[-1]=-1
    return {'shape':(len(rhs),VARIABLES),'row':np.asarray(rows,dtype='<i4'),
        'col':np.asarray(cols,dtype='<i4'),'data':np.asarray(data,dtype='<f8'),
        'rhs':np.asarray(rhs,dtype='<f8'),'objective':objective,
        'bounds':((-4.,4.),)*6392+((0.,4.),),'constraint_labels':tuple(spec),
        'samples_identity':digest(samples),'beta':BETA,'method':LP_METHOD,'options':dict(LP_OPTIONS)}

def _solve(m,meter):
    # Complete sparse operands are represented by ordinary typed arrays.
    # The actual canonical CSR passed to HiGHS is retained before entry.
    a=coo_matrix((m['data'],(m['row'],m['col'])),shape=m['shape']).tocsr()
    meter.snapshot('actual_solver_CSR',{'data':a.data.copy(),'indices':a.indices.copy(),
        'indptr':a.indptr.copy(),'shape':a.shape,'rhs':m['rhs'],'objective':m['objective'],
        'bounds':m['bounds'],'method':m['method'],'options':m['options']})
    raw=linprog(m['objective'],A_ub=a,b_ub=m['rhs'],bounds=m['bounds'],
        method=m['method'],options=m['options'])
    return _plain_solver(raw)

def inspect_return(samples,m,returned):
    report={'solver_return':returned,'solver_mathematical_optimality_claimed':False,
        'constraint_count':m['shape'][0],'parameter_words':6392,
        'exact_margin_values':(),'supported':False,'reason':'non-success solver return',
        'proposal_gradient_kind':'finite supervised labels plus ordinary-F64 LP proposal',
        'exact_global_NDU_gradient':False,'hard_decoder_derivative':False}
    x=returned.get('x')
    if (returned.get('status')!=0 or returned.get('success') is not True
        or type(x) is not np.ndarray or x.dtype.str!='<f8' or x.shape!=(VARIABLES,)
        or not np.isfinite(x).all()
        or not 0<float(x[-1])<=4):return report
    projected,projection=project_parameters(x)
    report.update(projected_x=projected,parameter_projection=projection)
    values=[];v=projected[:6392].reshape(4,94,17)
    for sample_id,slot,offset,t,c in m['constraint_labels']:
        s=samples[sample_id];f=tuple(F.from_float(float(z)) for z in s['feature_words'])+(F(1),)
        difference=sum(((F.from_float(float(v[slot,t,j]))-F.from_float(float(v[slot,c,j])))*f[j]
                       for j in range(17)),F())
        gap=F.from_float(float(s['original_text'][offset,33+t]))-F.from_float(float(s['original_text'][offset,33+c]))
        values.append(gap+F.from_float(BETA)*difference)
    minimum=min(values)
    report.update(exact_margin_values=tuple(values),minimum_exact_margin=minimum,
        saved_solver_gamma=float(x[-1]),supported=minimum>0,
        reason='positive exact margins of projected F64 words' if minimum>0 else 'nonpositive exact projected-word margin')
    # This proves only the real affine stored-word expression, not the later
    # scalar-F64 implementation or hard payload; those are separately executed.
    return report

def train(kind,base,public,targets,old_owner,zero,meter,source_manifest):
    if kind not in ('shared_T','strong_direct_T'):raise ValueError('Two preregistered proposals only')
    samples=_samples(base,public,targets,kind,meter)
    m=meter.call('bounded_T_LP_matrix',matrix,samples)
    returned=meter.call('bounded_T_LP',lambda data:_solve(data,meter),m)
    check=meter.call('exact_T_margin_check',inspect_return,samples,m,returned)
    if check['supported']:
        vectors=check['projected_x'][:6392].reshape(4,94,17)
        w=owned(vectors[:,:,:16]);b=owned(vectors[:,:,16])
    else:w=zero.weight;b=zero.bias
    owner=meter.call('new_T_candidate_owner',block.make_owner,old_owner,w,b,
                    beta=BETA,source_manifest_sha256=source_manifest)
    result={'kind':kind,'samples':samples,'matrix':m,'complete_solver_return':returned,
        'proposal_check':check,'owner':owner,'base_owner_identity':old_owner.identity,
        'fallback_to_zero':not check['supported'],'automatic_adoption':False,
        'same_capacity_and_limits_as_other_proposal':True,
        'root_only_direct_may_spend_less_than_shared_upper_budget':True}
    meter.snapshot('complete_'+kind+'_training_return',result)
    return result
