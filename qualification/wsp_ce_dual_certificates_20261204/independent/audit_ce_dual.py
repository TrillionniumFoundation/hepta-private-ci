"""Independent source-bound exact-dyadic/directed-Decimal certificate audit."""
import time
START, CPU_START = time.perf_counter(), time.process_time()
import os
for _variable in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):
    os.environ[_variable]='1'
import hashlib
import io
import json
from pathlib import Path
import platform
import sys
import decimal
from fractions import Fraction
import numpy as np
import decimal_bounds as db

FILES = {}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def read(pin):
    path=Path(pin['path'])
    assert path.stat().st_size <= 16*1024*1024
    raw=path.read_bytes()
    assert sha(raw)==pin['sha256'] and ('bytes' not in pin or len(raw)==pin['bytes']),pin['path']
    FILES[pin['path']]={'sha256':sha(raw),'bytes':len(raw)}
    return raw


def checked_json(pin):
    return json.loads(read(pin))


def array(pin):
    assert '/validation/' not in pin.get('key','') and '/test/' not in pin.get('key','')
    assert not pin.get('key','').startswith(('validation/','test/'))
    result=np.load(io.BytesIO(read(pin)),allow_pickle=False)
    p=pin['payload']
    assert list(result.shape)==p['shape'] and result.dtype.str==p['dtype_str']
    assert result.nbytes==p['bytes'] and sha(result.tobytes(order='C'))==p['sha256']
    assert np.isfinite(result).all()
    return result


def archive(pin):
    return np.load(io.BytesIO(read(pin)),allow_pickle=False)


def decode_bits(values):
    assert values.dtype==np.float64 and np.isfinite(values).all()
    bits=np.ascontiguousarray(values,dtype='<f8').view('<u8').ravel().tolist()
    pairs=[]
    scale=0
    for raw in bits:
        sign=raw>>63; exponent=(raw>>52)&2047; mantissa=raw&((1<<52)-1)
        assert exponent != 2047
        power=-1074 if exponent==0 else exponent-1075
        if exponent:
            mantissa |= 1<<52
        if mantissa:
            trailing=(mantissa&-mantissa).bit_length()-1
            mantissa >>= trailing;power += trailing
            scale=max(scale,-power)
        else:
            power=0
        pairs.append((-mantissa if sign else mantissa,power))
    integers=[mantissa << (power+scale) for mantissa,power in pairs]
    return np.asarray(integers,dtype=object).reshape(values.shape).tolist(),scale


def feasible(Q,y,S):
    if Q.dtype != np.int64 or Q.shape != (len(y),12):
        raise ValueError('invalid Q dtype/shape')
    rows=Q.tolist()
    if any(not isinstance(q,int) or not 0<=q<=S for row in rows for q in row):
        raise ValueError('Q entries outside integer row mass')
    if any(sum(row)!=S for row in rows):
        raise ValueError('Q row mass mismatch')
    labels=[int(value) for value in y]
    if any(not 0<=value<12 for value in labels):
        raise ValueError('labels outside twelve classes')
    counts=[labels.count(k) for k in range(12)]
    actual=[sum(row[k] for row in rows) for k in range(12)]
    if actual != [S*count for count in counts]:
        raise ValueError('Q exact unpenalized-bias column constraint mismatch')
    return rows,labels,counts


def synthetic_controls():
    report=db.synthetic_controls()
    values=np.asarray([0.,-0.,1.,-1.25,.1,float.fromhex('0x0.0000000000001p-1022'),
                       float.fromhex('0x1.fffffffffffffp+1023')],dtype=np.float64)
    integers,power=decode_bits(values)
    for integer,value in zip(integers,values):
        assert Fraction(integer,1<<power)==Fraction.from_float(float(value))
    labels=np.array([0,1,1],dtype=np.int64)
    Q=np.zeros((3,12),dtype=np.int64)
    Q[np.arange(3),labels]=8
    feasible(Q,labels,8)
    bad=[]
    row=Q.copy();row[0,0]+=1;bad.append(row)
    col=Q.copy();col[1,1]-=1;col[1,2]+=1;bad.append(col)
    neg=Q.copy();neg[0,1]=-1;bad.append(neg)
    bad.append(Q.astype(object))
    rejected=0
    for candidate in bad:
        try:feasible(candidate,labels,8)
        except ValueError:rejected+=1
        else:raise AssertionError('invalid dual witness accepted')
    report.update(binary64_boundary_controls=7,exact_feasible_positive_controls=1,
                  exact_feasible_negative_controls=rejected,uses_research_arrays=False)
    return report


def bound_head(X,y,W,b,Q,S,penalty,deadline):
    n,d=X.shape
    assert n==1845 and W.shape==(d,12) and b.shape==(12,) and y.shape==(n,)
    rows,labels,counts=feasible(Q,y,S)
    XI,sx=decode_bits(X);WI,sw=decode_bits(W);BI,sb=decode_bits(b)
    power=max(sx+sw,sb)
    product_shift=1<<(power-sx-sw)
    bias=[value*(1<<(power-sb)) for value in BI]
    weight_columns=list(zip(*WI))
    denom=1<<power
    ce=(db.ZERO,db.ZERO);entropy_numerator=(db.ZERO,db.ZERO)
    log_probability_cache={}
    for i,(x,label,qrow) in enumerate(zip(XI,labels,rows)):
        if time.perf_counter()>deadline:
            raise TimeoutError('fixed independent audit budget exhausted')
        logits=[sum(a*v for a,v in zip(x,column))*product_shift+bias[k]
                for k,column in enumerate(weight_columns)]
        assert max(logits)-min(logits) <= (1<<20)*denom
        ce=db.plus(ce,db.ce_interval(logits,denom,label))
        for q in qrow:
            if not q:continue
            if q not in log_probability_cache:
                log_probability_cache[q]=db.logarithm(db.fraction_interval(q,S))
            term=db.negate(db.multiply_integer(log_probability_cache[q],q))
            entropy_numerator=db.plus(entropy_numerator,term)
    ce=db.divide_positive_integer(ce,n)
    entropy=db.divide_positive_integer(entropy_numerator,S*n)
    pn,pd=penalty.numerator,penalty.denominator
    weight_square=sum(value*value for row in WI for value in row)
    regularizer=db.fraction_interval(pn*weight_square,pd*(1<<(2*sw+1)))
    primal=db.plus(ce,regularizer)
    residual=[[q-S*(k==label) for k,q in enumerate(row)] for row,label in zip(rows,labels)]
    feature_columns=list(zip(*XI));residual_columns=list(zip(*residual))
    moment_square=0
    for column in feature_columns:
        if time.perf_counter()>deadline:
            raise TimeoutError('fixed independent audit budget exhausted')
        for residual_column in residual_columns:
            value=sum(x*q for x,q in zip(column,residual_column))
            moment_square += value*value
    moment_denominator=(1<<sx)*S*n
    quadratic=db.fraction_interval(moment_square*pd,moment_denominator**2*2*pn)
    dual=db.minus(entropy,quadratic)
    gap=db.minus(primal,dual)
    assert gap[1]>=db.ZERO
    return {'primal':primal,'dual':dual,'gap':gap,'class_counts':counts,
        'feature_dyadic_exponent':sx,'weight_dyadic_exponent':sw,'bias_dyadic_exponent':sb,
        'exact_logit_denominator_exponent':power,'distinct_positive_q_logs':len(log_probability_cache),
        'integer_dot_products':n*12+d*12,'python_integer_multiply_add_terms':2*n*d*12}


def publish(path,data):
    raw=(json.dumps(data,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
    with os.fdopen(os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600),'wb') as stream:
        stream.write(raw);stream.flush();os.fsync(stream.fileno())
    return {'path':str(path),'bytes':len(raw),'sha256':sha(raw)}


def run(root,plan_sha):
    plan=checked_json({'path':str(root/'PLAN.json'),'sha256':plan_sha})
    for name,digest in plan['executed_sources'].items():
        assert sha((root/name).read_bytes())==digest,name
    assert sha((root/'PLAN.md').read_bytes())==plan['narrative_sha256']
    assert plan['decimal_precision']==db.PRECISION==150
    controls=synthetic_controls()
    publish(root/'SYNTHETIC_CONTROLS.json',controls)
    source_plan=checked_json(plan['inputs']['main_plan'])
    witness_doc=checked_json(plan['inputs']['witnesses'])
    main=checked_json(plan['inputs']['main_certificate'])
    assert main['plan_sha256']==witness_doc['plan_sha256']==plan['inputs']['main_plan']['sha256']
    assert main['witnesses_sha256']==plan['inputs']['witnesses']['sha256']
    assert main['execution_complete'] is True and main['head_count']==witness_doc['head_count']==12
    assert main['fractional_bits']==128 and source_plan['dual_denominator']==plan['dual_denominator']==1<<52
    assert witness_doc['dual_denominator']==plan['dual_denominator']
    assert source_plan['arms']==plan['arms'] and source_plan['seeds']==plan['seeds']
    for name,digest in source_plan['source_sha256'].items():
        read({'path':str(Path(source_plan['remote_root'])/name),'sha256':digest})
    old_seal=checked_json(plan['inputs']['v1_seal'])
    old_fit=checked_json(old_seal['fit_report'])
    prior_seal=checked_json(source_plan['prior_v2_selection_seal'])
    prior_fit=checked_json(prior_seal['fit_report'])
    inputs=checked_json(prior_seal['fit_inputs'])
    source_rows={r['key']:r for r in inputs['rows']}
    old_rows={r['key']:r for r in old_fit['rows']}
    prior_rows={r['key']:r for r in prior_fit['rows']}
    selected={r['key']:r for r in prior_seal['selected'] if r['role']=='primary'}
    old_selected={(r['key'],r['method']):r for r in old_seal['selected']}
    keys=[f'{seed}/{arm}/native' for seed in plan['seeds'] for arm in plan['arms']]
    assert len(keys)==12 and [r['key'] for r in witness_doc['witnesses']]==keys==[r['key'] for r in main['rows']]
    assert main['target_rational']==source_plan['gap_target_rational']==[1,10000000]
    result_rows=[]
    for witness,main_row in zip(witness_doc['witnesses'],main['rows']):
        before=time.perf_counter();key=witness['key'];cid=witness['candidate_id']
        assert main_row['candidate_id']==cid and main_row['penalty_dyadic']==witness['penalty_dyadic']
        assert cid==selected[key]['candidate_id']==old_selected[key,'ce']['candidate_id']
        assert cid==prior_rows[key]['primary_fixed_v1_selection']==old_rows[key]['selected']['ce']
        assert witness['saved_model']==selected[key]['candidate_arrays']==prior_rows[key]['candidate_arrays']
        assert witness['features']==source_rows[key]['fit_features'] and witness['labels']==source_rows[key]['fit_labels']
        chosen=next(c for c in prior_rows[key]['candidates'] if c['id']==cid)
        original=next(c for c in old_rows[key]['candidates'] if c['id']==cid)
        assert chosen['parameter']==original['parameter']
        integer,power=decode_bits(np.asarray([chosen['parameter']],dtype=np.float64))
        penalty=Fraction(integer[0],1<<power)
        assert penalty>0 and penalty==Fraction(*map(int,witness['penalty_dyadic']))
        X,y=array(witness['features']),array(witness['labels'])
        with archive(witness['saved_model']) as model:W,b=model[cid+'_W'],model[cid+'_b']
        with archive(witness['witness']) as saved:Q=saved['Q']
        values=bound_head(X,y,W,b,Q,plan['dual_denominator'],penalty,START+plan['wall_cap_seconds'])
        assert db.inside_binary_grid(values['primal'],main_row['primal_grid'],128),('primal enclosure mismatch',key)
        assert db.inside_binary_grid(values['dual'],main_row['dual_grid'],128),('dual enclosure mismatch',key)
        expected_gap=int(main_row['primal_grid'][1])-int(main_row['dual_grid'][0])
        assert expected_gap==int(main_row['gap_upper_grid'])>=0
        assert main_row['bound_meets_target']==(expected_gap*10000000<=(1<<128))
        numerator,denominator=db.decimal_ratio(values['gap'][1])
        output={k:v for k,v in values.items() if k not in ('primal','dual','gap')}
        output.update(key=key,candidate_id=cid,penalty_dyadic=witness['penalty_dyadic'],
            primal_decimal=list(map(str,values['primal'])),dual_decimal=list(map(str,values['dual'])),
            gap_decimal=list(map(str,values['gap'])),
            independent_gap_upper_rational={'numerator':str(numerator),'denominator':str(denominator)},
            independent_gap_upper_display=float(values['gap'][1]),
            entire_independent_intervals_inside_main=True,exact_Q_margins_verified=True,
            main_bound_meets_target=main_row['bound_meets_target'],
            independent_bound_meets_target=numerator*10000000<=denominator,
            wall_seconds=time.perf_counter()-before)
        result_rows.append(output)
        print(json.dumps({'phase':'independent_directed_decimal','head':len(result_rows),'key':key,
            'entire_intervals_inside_main':True,'wall_seconds':time.perf_counter()-START}),flush=True)
    assert time.perf_counter()-START<plan['wall_cap_seconds']
    assert main['all_heads_meet_target']==all(r['bound_meets_target'] for r in main['rows'])
    result={'schema':'independent_directed_decimal_ce_gap_audit_v1','passed':True,'plan_sha256':plan_sha,
        'inputs':plan['inputs'],'executed_sources':plan['executed_sources'],'controls':controls,
        'decimal_precision':db.PRECISION,'rows':result_rows,'head_count':12,'read_files':FILES,
        'all_main_intervals_confirmed':True,'all_Q_margins_exact':True,
        'validation_or_test_arrays_read':0,'models_modified':0,'Q_modified':0,'optimization_calls':0,
        'encoder_calls':0,'production_admission':False,'fresh_blind_claimed':False,
        'arithmetic_dependency':'documented correctly-rounded Decimal exp/ln plus adjacent representable bounds',
        'runtime':{'python':platform.python_version(),'numpy':np.__version__,
            'decimal_version':decimal.__version__,'libmpdec_version':decimal.__libmpdec_version__},
        'wall_seconds':time.perf_counter()-START,'cpu_seconds':time.process_time()-CPU_START}
    pin=publish(root/'INDEPENDENT_AUDIT.json',result)
    print(json.dumps({'status':'succeeded','result':pin,'head_count':12,'wall_seconds':time.perf_counter()-START}),flush=True)


if __name__=='__main__':
    if len(sys.argv)==2 and sys.argv[1]=='--synthetic-only':
        print(json.dumps(synthetic_controls(),sort_keys=True))
    else:
        root,plan_sha=Path(sys.argv[1]),sys.argv[2]
        try:run(root,plan_sha)
        except BaseException as error:
            publish(root/'FAILURE.json',{'error_type':type(error).__name__,'error':str(error),
                'plan_sha256':plan_sha,'no_automatic_retry':True,'wall_seconds':time.perf_counter()-START})
            raise
