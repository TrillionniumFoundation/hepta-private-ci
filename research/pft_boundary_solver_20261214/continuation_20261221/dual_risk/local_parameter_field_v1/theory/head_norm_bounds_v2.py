"""Read the fixed F32 head; bound row norms without a model forward."""
import argparse
import ctypes
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import struct
import time
import numpy as np

MODEL_SHA='116a02532db461f91386a5b20f942ff2c8d4de7341e21b55caafc3d7b25f49a1'
HEAD_SHA='c462f2f38e71d0502104e52dfe9e51313b3d049e4801149f6105468941be1ed6'
FIELD_SHA='14938318a30aa5a770c27f25858fd2d60b8bb93ebe419d67b4603750185f516c'
FIT_SHA='dd658e7898789dbd41f9520c68f911b0485ebe6a642b16a10bf782dc0ed2f256'
PARENT_SHA='cf5231e13ba4278741b7c5550474f36a302eaf1730f5a8f2084aa1b46450d3bc'
GAMMA7=Fraction(7,(1<<53)-7)

def digest(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda:f.read(1<<20),b''):
            h.update(block)
    return h.hexdigest()

def rec(x):
    return {'numerator':str(x.numerator),'denominator':str(x.denominator),
            'approximate_F64':float(x)}

def upward(x):
    value=float(x)
    while Fraction.from_float(value)<x:
        value=math.nextafter(value,math.inf)
    assert math.isfinite(value)
    return value

def sqrt_up(x):
    value=math.sqrt(float(x))
    while Fraction.from_float(value)**2<x:
        value=math.nextafter(value,math.inf)
    assert math.isfinite(value)
    return value

def exact_row_norm2(row):
    values=[]
    for word in np.ascontiguousarray(row).view(np.uint32):
        word=int(word); e=(word>>23)&255; f=word&((1<<23)-1)
        assert e!=255
        n=f if e==0 else ((1<<23)|f)<<(e-1)
        values.append(n*n)
    return Fraction(sum(values),1<<298)

def main(args):
    started,cpu=time.monotonic(),time.process_time()
    source=Path(__file__).resolve()
    paths={'model':args.model,'field':args.field,'fit_result':args.fit_result,
           'parent':args.parent,'source':source}
    before={k:digest(v) for k,v in paths.items()}
    assert before['model']==MODEL_SHA and before['field']==FIELD_SHA
    assert before['fit_result']==FIT_SHA and before['parent']==PARENT_SHA
    libm=ctypes.CDLL('libm.so.6'); libm.fegetround.restype=ctypes.c_int
    rounding=libm.fegetround()
    assert rounding==0, 'this Linux profile requires FE_TONEAREST'
    with args.model.open('rb') as f:
        header_size=struct.unpack('<Q',f.read(8))[0]
        assert 0<header_size<=16*(1<<20)
        header=json.loads(f.read(header_size))
        tensor=header['embed_out.weight']
        assert tensor['dtype']=='F16' and tensor['shape']==[50304,128]
        assert 'embed_out.bias' not in header
        left,right=tensor['data_offsets']
        assert 0<=left<right and right-left==50304*128*2
        f.seek(8+header_size+left)
        raw=f.read(right-left)
    assert len(raw)==right-left
    stored_head_sha=hashlib.sha256(raw).hexdigest()
    head=np.frombuffer(raw,dtype='<f2').reshape(50304,128).astype('<f4')
    assert hashlib.sha256(head.tobytes()).hexdigest()==HEAD_SHA
    assert np.isfinite(head).all()
    with np.load(args.field,allow_pickle=False) as a:
        labels=a['labels'].copy()
    with np.load(args.parent,allow_pickle=False) as a:
        writable=a['writable'].copy(); parent_rows=a['parent_rows'].copy()
        teacher_labels=a['teacher_labels'].copy()
    assert labels.shape==(33,) and np.array_equal(labels,teacher_labels)
    assert head[writable].tobytes()==parent_rows.tobytes()
    # F32*F32 has <=48 significant bits and fits the normal F64 range.
    sums=np.square(head.astype(np.float64))
    levels=0
    while sums.shape[1]>1:
        assert sums.shape[1]%2==0
        sums=sums[:,0::2]+sums[:,1::2]
        levels+=1
    assert levels==7
    computed=sums[:,0]
    assert np.isfinite(computed).all() and np.all(computed>=0)
    maximum_index=int(np.argmax(computed))
    maximum_q_upper=Fraction.from_float(float(computed[maximum_index]))/(1-GAMMA7)
    M=sqrt_up(maximum_q_upper)
    target_bounds=[]
    exact_checks=[]
    for token in sorted(set(map(int,labels))|{maximum_index}):
        exact=exact_row_norm2(head[token])
        upper=Fraction.from_float(float(computed[token]))/(1-GAMMA7)
        assert exact<=upper
        exact_checks.append({'token_id':token,'exact_norm2':rec(exact),
                             'upper_norm2':rec(upper),
                             'computed_error':rec(Fraction.from_float(float(computed[token]))-exact)})
    for i,token in enumerate(labels):
        token=int(token)
        q_upper=Fraction.from_float(float(computed[token]))/(1-GAMMA7)
        own=sqrt_up(q_upper)
        K=upward(Fraction.from_float(M)+Fraction.from_float(own))
        target_bounds.append({'step':i,'token_id':token,
            'target_norm_upper':rec(Fraction.from_float(own)),
            'rival_lipschitz_upper':rec(Fraction.from_float(K))})
    assert all(digest(v)==before[k] for k,v in paths.items())
    result={'schema':'pft.local-field.fixed-head-norm-bound.v1','completed':True,
        'input_source_sha256':before,'source_inputs_unchanged':True,'head_raw_sha256':HEAD_SHA,
        'head_shape':[50304,128],'head_dtype':'float32','head_storage_dtype':'float16',
        'conversion':'exact F16-to-F32 widening, bound to the specified F32 raw hash',
        'stored_head_raw_sha256':stored_head_sha,'parent_rows_match':True,
        'arithmetic':'exact F32 products in F64; explicit seven-level binary addition tree',
        'linux_fegetround':rounding,'gamma7':rec(GAMMA7),
        'computed_maximum_norm_row':maximum_index,'maximum_row_norm2_upper':rec(maximum_q_upper),
        'maximum_row_norm_upper':rec(Fraction.from_float(M)),'target_bounds':target_bounds,
        'exact_integer_norm_spot_checks':exact_checks,
        'model_forward_calls':0,'head_forward_calls':0,'candidate_fits':0,'third_panel_reads':0,
        'head_element_squares':50304*128,'head_pairwise_additions':50304*127,
        'parent_reported_provider_state':'failed; post-input confirmation not established; not promoted by this diagnostic',
        'bound_scope':'real linear head weights; native F32 head evaluation error is a separate condition',
        'wall_seconds':time.monotonic()-started,'cpu_seconds':time.process_time()-cpu}
    with args.output.open('x') as f:
        json.dump(result,f,indent=2,allow_nan=False);f.write('\n')
    print(json.dumps({'completed':True,'M_upper':M,
        'K_min':min(x['rival_lipschitz_upper']['approximate_F64'] for x in target_bounds),
        'K_max':max(x['rival_lipschitz_upper']['approximate_F64'] for x in target_bounds),
        'wall_seconds':result['wall_seconds'],'cpu_seconds':result['cpu_seconds']}))

if __name__=='__main__':
    p=argparse.ArgumentParser()
    for name in ('model','field','fit-result','parent','output'):
        p.add_argument('--'+name,type=Path,required=True)
    main(p.parse_args())
