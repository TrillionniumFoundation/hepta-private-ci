"""Independent exact readback: no producer/checker import, NumPy, or solver."""
import gzip
import hashlib
import json
import math
from fractions import Fraction
from pathlib import Path
import struct
import sys
import time

Q = Fraction


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def decode_word(raw):
    assert len(raw) == 8
    bits = int.from_bytes(raw, 'little')
    sign = -1 if bits >> 63 else 1
    exponent = (bits >> 52) & 2047
    fraction = bits & ((1 << 52) - 1)
    assert exponent != 2047
    if exponent:
        numerator, power = sign * ((1 << 52) + fraction), exponent - 1075
    else:
        numerator, power = sign * fraction, -1074
    return Q(numerator * (1 << power)) if power >= 0 else Q(numerator, 1 << -power)


def number(value):
    return decode_word(struct.pack('<d', value))


def decode_hex(value):
    raw = bytes.fromhex(value)
    assert len(raw) % 8 == 0
    return [decode_word(raw[i:i+8]) for i in range(0,len(raw),8)]


def row_value(row, d):
    result = Q(0)
    for j, v in row.items():
        result += v * d[j]
    return result


def bound(rows, rhs, y):
    assert len(y) == len(rows) == len(rhs) and all(v >= 0 for v in y)
    adjoint = [Q(0)] * 147
    objective = Q(0)
    for a, b, v in zip(rows,rhs,y,strict=True):
        objective -= b * v
        for j,x in a.items():
            adjoint[j] += x * v
    # Evaluate each convex scalar |x|+s*x at its possible minimizers -16,0,16.
    coordinate_infima = [min(Q(0),16+16*s,16-16*s) for s in adjoint]
    lower = objective + sum(coordinate_infima,Q(0))
    return lower, objective, -sum(coordinate_infima,Q(0)), adjoint


def read_inputs(root, plan):
    out = {}
    for name,pin in plan['inputs'].items():
        path = Path(pin['path'])
        a = path.stat()
        raw = path.read_bytes()
        b = path.stat()
        assert (a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns,a.st_ctime_ns) == (b.st_dev,b.st_ino,b.st_size,b.st_mtime_ns,b.st_ctime_ns)
        assert len(raw) == pin['bytes'] and digest(raw) == pin['sha256']
        out[name] = raw
    return out


def extract_head(model):
    n = model['network']
    words = []
    for action in range(3):
        assert len(n['w2'][action]) == 48
        words.extend(number(x) for x in n['w2'][action])
        words.append(number(n['b2'][action]))
    return words


def network_words(model):
    n=model['network']
    return b''.join(struct.pack('<d',v) for v in
                    [x for row in n['w1'] for x in row]+n['b1']+
                    [x for row in n['w2'] for x in row]+n['b2'])


def reconstruct(data):
    base=json.loads(data['belief_candidate'])
    candidate=json.loads(data['candidate'])
    old=json.loads(data['original_model'])
    original=extract_head(base)
    assert extract_head(old)==original
    delta=[x-y for x,y in zip(extract_head(candidate),original,strict=True)]
    raw0,raw1=network_words(base),network_words(candidate)
    assert len(raw0)==len(raw1)==4324*8
    changed=[i for i in range(4324) if raw0[i*8:(i+1)*8]!=raw1[i*8:(i+1)*8]]
    assert all(4128<=i<4272 or i in (4320,4321,4322) for i in changed)
    assert {k:v for k,v in base.items() if k!='network'}=={k:v for k,v in candidate.items() if k!='network'}
    reader=json.loads(data['native_reader'])
    assert reader['original_sha256']==digest(data['original_model'])
    assert reader['candidate_sha256']==digest(data['belief_candidate'])
    targets=json.loads(data['targets'])
    rows=[]; rhs=[]; rhs2=[]; descriptions=[]
    for world_index,world in enumerate(('0000','0032')):
        retained=json.loads(data['audit_'+world])['rows']
        records=reader['worlds'][world_index]['rows']
        objectives=targets[world_index]['states']
        assert len(retained)==len(records)==len(objectives)==(442 if world_index==0 else 350)
        assert targets[world_index]['world']==world
        for i in range(len(records)):
            row=records[i]; a=retained[i]; objective=objectives[i]
            assert row['native_state_index']==a['native_state_index']==objective['state']==i
            for name in ('state_key_hex','state_sha256','legal','baseline_scores_f64_le_hex','verifier_endpoint_f64_le_hex'):
                assert row[name]==a[name]
            assert row['state_sha256']==objective['state_sha256']==digest(bytes.fromhex(row['state_key_hex']))
            h=decode_hex(a['hidden_f64_le_hex'])
            assert len(h)==49 and h[-1]==1 and all(-1<=x<=1 for x in h)
            native_scores=decode_hex(row['candidate_scores_f64_le_hex'])
            terminal=min((k for k in (0,4,5) if row['legal'][k]),key=lambda k:(-native_scores[k],k))
            assert terminal==objective['fixed_terminal']
            target=objective['target']; assert row['legal'][target]
            continuation=[k for k in (1,2,3) if row['legal'][k]]
            if target in continuation:
                competitors=[terminal]+[k for k in continuation if k!=target]
            else:
                assert target==terminal
                competitors=continuation
            def affine(k):
                if k in continuation:
                    coefficient={49*(k-1)+j:x for j,x in enumerate(h)}
                    return coefficient,row_value(coefficient,original)
                return {},native_scores[k]
            target_vector,target_constant=affine(target)
            for competitor in competitors:
                other_vector,other_constant=affine(competitor)
                coefficient={j:other_vector.get(j,Q(0))-target_vector.get(j,Q(0))
                             for j in set(target_vector)|set(other_vector)}
                rows.append(coefficient)
                rhs.append(target_constant-other_constant-Q(1,2**20))
                rhs2.append(target_constant-other_constant-Q(1,2**19))
                descriptions.append({'world':world,'state':i,'target':target,'competitor':competitor})
    archive=json.loads(gzip.decompress(data['constraints']))
    assert archive['action_count']==len(rows)==651
    saved=[{int(j):Q(x) for j,x in a.items()} for a in archive['rows']]
    assert saved[:651]==rows
    assert descriptions==archive['descriptions']
    assert rhs==list(map(Q,archive['final_rhs'][:651]))
    assert rhs2==list(map(Q,archive['internal_rhs'][:651]))
    for j in range(147):
        assert saved[651+2*j]=={j:Q(1),147+j:Q(-1)}
        assert saved[652+2*j]=={j:Q(-1),147+j:Q(-1)}
    assert len(saved)==946 and saved[-1]=={147+j:Q(1) for j in range(147)}
    assert list(map(Q,archive['final_rhs'][651:]))==[Q(0)]*294+[Q(128)]
    assert archive['internal_rhs'][651:]==archive['final_rhs'][651:]
    return rows,rhs,rhs2,delta,changed


def main():
    start=time.perf_counter(); cpu=time.process_time()
    root=Path(sys.argv[1]).resolve()
    raw_plan=(root/'PLAN.json').read_bytes()
    assert digest(raw_plan)==sys.argv[2]
    plan=json.loads(raw_plan)
    for name,pin in plan['sources'].items():
        assert digest((root/name).read_bytes())==pin
    binding_raw=(root/'VERIFY_BINDING.json').read_bytes()
    assert digest(binding_raw)==sys.argv[3]
    binding=json.loads(binding_raw)
    assert binding['plan_sha256']==digest(raw_plan)
    for name,pin in binding['outputs'].items():
        raw=(root/'output'/name).read_bytes()
        assert len(raw)==pin['bytes'] and digest(raw)==pin['sha256']
    data=read_inputs(root,plan)
    result=json.loads((root/'output/RESULT.json').read_bytes())
    witness=json.loads((root/'output/WITNESS.json').read_bytes())
    assert result['status']=='certified_fixed_affine_l1_bounds'
    assert result['plan_sha256']==witness['plan_sha256']==digest(raw_plan)
    rows,rhs,rhs2,d,changed=reconstruct(data)
    U=sum(map(abs,d),Q(0)); infinity=max(map(abs,d))
    assert U<=128 and infinity<=16
    residual=[b-row_value(a,d) for a,b in zip(rows,rhs,strict=True)]
    assert min(residual)>=0
    inner=[b-row_value(a,d) for a,b in zip(rows,rhs2,strict=True)]
    violations=[{'row':i,'excess':str(-v)} for i,v in enumerate(inner) if v<0]
    assert violations==result['exact_internal_violations'] and len(violations)==18
    assert result['exact_internal_2delta_feasible'] is False
    assert result['exact_original_delta_feasible'] is True
    assert result['changed_q_words']==changed
    assert Q(result['candidate_upper'])==U and Q(result['candidate_linf'])==infinity
    support=[j for j,v in enumerate(d) if v]
    active=[i for i,v in enumerate(inner) if abs(v)<=Q(1,2**30)]
    assert support==witness['support_indices'] and len(support)==46
    assert active==witness['active_row_indices'] and len(active)==47
    y=list(map(Q,witness['raw_y']))
    assert len(y)==651 and all(v>=0 for v in y)
    assert all(v==0 for i,v in enumerate(y) if i not in active)
    assert [str(v) for v in y]==witness['raw_y']
    first=bound(rows,rhs,y)
    for index,key in enumerate(('lower','nominal','penalty','s')):
        value=first[index]
        assert ([str(v) for v in value] if isinstance(value,list) else str(value))==result['raw_bound'][key]
    scales=sorted(set([Q(0),Q(1)]+[Q(1)/abs(s) for s in first[3] if s]))
    candidates=[]
    for alpha in scales:
        # Independent coordinate-infimum expression, evaluated using the fixed
        # raw adjoint. No matrix refit and no approximate arithmetic.
        v=alpha*first[1]+sum((min(Q(0),16+16*alpha*s,16-16*alpha*s) for s in first[3]),Q(0))
        candidates.append({'scale':str(alpha),'lower':str(v)})
    assert candidates==witness['scalar_trials']
    winning=min(candidates,key=lambda r:(-Q(r['lower']),Q(r['scale'])))
    assert winning['scale']==witness['selected_scale']==result['selected_scale']
    scaled=[Q(witness['selected_scale'])*v for v in y]
    assert [str(v) for v in scaled]==witness['selected_y']
    second=bound(rows,rhs,scaled)
    for index,key in enumerate(('lower','nominal','penalty','s')):
        value=second[index]
        assert ([str(v) for v in value] if isinstance(value,list) else str(value))==result['selected_bound'][key]
    lower=second[0]
    assert Q(result['lower'])==lower==Q(winning['lower']) and 0<=lower<=U
    gap=U-lower
    assert Q(result['gap_upper'])==gap and Q(result['gap_over_candidate_upper'])==gap/U
    assert result['diagnostic_target_pass']==(gap<=Q(1,1000))
    assert result['witness_nnls_calls']==1 and result['candidate_solves']==result['gradient_steps']==result['model_forward_calls']==result['native_calls']==0
    # Check the independent signed-word decoder and weak-duality safeguards.
    for value in (0.,-0.,1.,-1.,2**-1074,2**-1022,1.25,-2.75):
        assert number(value)==Q(*value.as_integer_ratio())
    assert bound([{0:Q(-1)}],[Q(-2)],[Q(1)])[0]==2
    assert bound([{0:Q(-1)}],[Q(-2)],[Q(2)])[0]==-12
    try:
        bound([{0:Q(-1)}],[Q(-2)],[Q(-1)])
    except AssertionError:
        pass
    else:
        raise AssertionError('negative y admitted')
    assert read_inputs(root,plan)==data
    report={'schema':'hepta-q147-l1-independent-exact-audit-v1','status':'passed',
            'plan_sha256':digest(raw_plan),'verification_binding_sha256':digest(binding_raw),
            'main_result_sha256':binding['outputs']['RESULT.json']['sha256'],
            'witness_sha256':binding['outputs']['WITNESS.json']['sha256'],
            'independent_source_imports_producer_or_main':False,'optimizer_calls':0,
            'model_calls':0,'rows_reconstructed':651,'epigraph_rows_verified':295,
            'state_identity_bindings':792,'head_coordinates':147,'protected_network_words':4177,
            'nonzero_edit_coordinates':46,'original_margin_feasible':True,
            'internal_margin_violations':18,'scalar_candidates_verified':len(scales),
            'lower':str(lower),'upper':str(U),'gap':str(gap),
            'lower_display':float(lower),'upper_display':float(U),'gap_display':float(gap),
            'inputs_unchanged':True,'wall_seconds':time.perf_counter()-start,
            'cpu_seconds':time.process_time()-cpu,'python':sys.version}
    with (root/'INDEPENDENT_AUDIT.json').open('x') as stream:
        json.dump(report,stream,sort_keys=True,indent=2,allow_nan=False);stream.write('\n')
    print(json.dumps(report,sort_keys=True))


if __name__=='__main__':
    main()
