"""Checks stored words/certificates only; no rounding choice, dot product or Core evaluation."""
import ast
import base64
from fractions import Fraction as F
import re
import struct
from audit_io import MF_SHA, CORE_SHA, encoded, pin

S = 8192
MOD = 1 << 64
D = F(1, 16384)
UB = 68 * D + 16 * D * D


def fraction(x):
    if type(x) is not dict or set(x) != {'numerator', 'denominator'}:
        raise ValueError('explicit saved rational expected')
    n, d = x['numerator'], x['denominator']
    if type(n) is not str or type(d) is not str or max(len(n), len(d)) > 4096:
        raise ValueError('bounded exact rational strings')
    if not re.fullmatch(r'-?(0|[1-9][0-9]*)', n) or not re.fullmatch(r'[1-9][0-9]*', d):
        raise ValueError('canonical rational tokens')
    q = F(int(n), int(d))
    if str(q.numerator) != n or str(q.denominator) != d:
        raise ValueError('nonreduced saved rational')
    return q


def record(q):
    return {'numerator': str(q.numerator), 'denominator': str(q.denominator)}


def word_fraction(h):
    if type(h) is not str or len(h) != 16 or bytes.fromhex(h).hex() != h:
        raise ValueError('canonical original F64 word')
    u = int.from_bytes(bytes.fromhex(h), 'little')
    if (u >> 52) & 2047 == 2047:
        raise ValueError('nonfinite saved original')
    return F.from_float(struct.unpack('<d', bytes.fromhex(h))[0])


def float_word(x):
    if type(x) is not float:
        raise TypeError('original JSON F64 type')
    h = struct.pack('<d', x).hex()
    word_fraction(h)
    return h


def bool_checks(a, name, value, expected_count=None):
    a.check(name, type(value) is dict and bool(value) and all(type(x) is bool and x for x in value.values()) and (expected_count is None or len(value) == expected_count))


def source_and_inputs(z, a):
    a.stage = 'source_and_saved_inputs'
    mf = z.json('frozen_package/SOURCE_MANIFEST.json')
    mfp = z.members['frozen_package/SOURCE_MANIFEST.json']
    a.check('fixed_source_manifest', mfp == {'bytes': 20020, 'sha256': MF_SHA})
    rows = mf['members']
    a.check('source97_exact', mf['member_count'] == len(rows) == 97 and len({x['path'] for x in rows}) == 97)
    expected = {'frozen_package/' + x['path'] for x in rows} | {'frozen_package/SOURCE_MANIFEST.json'}
    a.check('frozen_package98_exact_namespace', {n for n in z.members if n.startswith('frozen_package/')} == expected)
    py = []
    for r in rows:
        n = 'frozen_package/' + r['path']
        a.check('source_pin:' + r['path'], z.members[n] == {k: r[k] for k in ['bytes','sha256']})
        if n.endswith('.py'):
            ast.parse(z.read(n), filename=n)
            py.append(r['path'])
    a.check('source9_AST_only', len(py) == 9)
    inventory = {'source_manifest': mfp, 'members': [{k:r[k] for k in ['bytes','path','sha256']} for r in rows]}
    a.check('outer_SOURCE_BEFORE', z.json('SOURCE_BEFORE.json') == inventory)
    a.check('outer_SOURCE_AFTER', z.json('SOURCE_AFTER.json') == {'original': inventory, 'execution_copy': inventory})
    a.check('child_SOURCE_BEFORE_AFTER', z.json('science/SOURCE_BEFORE.json') == inventory == z.json('science/SOURCE_AFTER.json'))
    lock = z.json('frozen_package/contracts/INPUT_LOCK.json')
    a.check('input49_unique', len(lock['members']) == 49 and len({r['path'] for r in lock['members']}) == 49)
    inputs = {}
    for r in lock['members']:
        name = r['path']
        a.check('input_pin:' + name, z.members['frozen_package/' + name] == {k:r[k] for k in ['bytes','sha256']})
        inputs[name] = z.members['frozen_package/' + name]
    original_mf = z.json('frozen_package/inputs/reference/FILE_MANIFEST.json')
    admission = z.json('frozen_package/inputs/reference_control/ROOT_ADMISSION.json')
    a.check('original_reference_actual', admission['passed'] is True and admission['normal']['exit_code'] == 0 and admission['normal']['timed_out'] is False and admission['new_candidate_reference_calls'] == 8)
    a.check('original_manifest_result', admission['manifest'] == inputs['inputs/reference/FILE_MANIFEST.json'] and admission['result'] == inputs['inputs/reference/RESULT.json'] and admission['full_members'] == original_mf['members'])
    for r in original_mf['members']:
        a.check('original_reference_member:' + r['path'], inputs['inputs/reference/' + r['path']] == {k:r[k] for k in ['bytes','sha256']})
    core = z.json('frozen_package/core/text_q13.core.json')
    a.check('fixed_core_bytes', z.members['frozen_package/core/text_q13.core.json']['sha256'] == CORE_SHA)
    params = z.json('frozen_package/inputs/reference/PARAMETERS.json')
    a.check('original_parameter_shapes_words', params['shapes']=={'T_weight':[4,94,16],'T_bias':[4,94]} and params['words']==6392 and params['box']==4)
    for key in ['T_weight','T_bias']:
        desc=params[key]
        a.check('original_parameter_descriptor:'+key, inputs['inputs/reference/'+desc['path']]=={k:desc[k] for k in ['bytes','sha256']})
    return inventory, inputs, core


class Returns:
    def __init__(self, z, a):
        self.z, self.a = z, a
        self.serial = 0
        self.passed_checks = 0
        self.sequence = ['REQUEST.json', 'SOURCE_BEFORE.json']
        self.calls = []

    def read(self, label):
        stem = 'CALL_%04d_%s' % (self.serial, label)
        names = [stem + x for x in ['.REQUEST.json','.RETURN.json','.CHECKS.json']]
        req, ret, checked = [self.z.json('science/' + n) for n in names]
        rp = self.z.descriptor('science/' + names[1], names[1])
        self.a.check('returned_before_check:' + stem, checked['return'] == rp and checked['checks'] == ret['checks'] and checked['all_passed'] is True)
        bool_checks(self.a, 'saved_predicates:' + stem, ret['checks'])
        self.passed_checks += len(ret['checks'])
        self.sequence.extend(names)
        self.calls.append({'serial':self.serial,'label':label,'request':self.z.descriptor('science/'+names[0], names[0]),'return':rp,'checks':self.z.descriptor('science/'+names[2], names[2])})
        self.serial += 1
        return req, ret, rp


def round_certificate(c, input_value):
    # Verify the already chosen integer's certificate, without selecting/rounding a new integer.
    x, scaled, value, error = [fraction(c[k]) for k in ['input','scaled','value','error']]
    integer, floor, rem, den = [c[k] for k in ['integer','floor','remainder_numerator','remainder_denominator']]
    if any(type(v) is not int for v in [integer,floor,rem,den]) or den <= 0:
        return False
    return (x == input_value and scaled == x*S and value == F(integer,S) and error == value-x
            and scaled == floor + F(rem,den) and 0 <= rem < den and den == scaled.denominator
            and c['halfway'] is (2*rem == den) and abs(error) <= D
            and (abs(error) != D or integer % 2 == 0))


def core_trace_structure(core, returned, arguments):
    """Follow saved SSA wiring; deliberately do not implement/evaluate any opcode."""
    fs = {f['name']:f for f in core['functions']}
    traces, calls = returned['opcode_returns'], returned['calls']
    ti = ci = 0
    def walk(name, args):
        nonlocal ti, ci
        if ci >= len(calls):
            return None
        call = calls[ci];ci += 1
        if call['function'] != name or call['arguments'] != args:
            raise ValueError('stored Core call inputs differ from saved SSA')
        f = fs[name]
        env = dict(zip([p['name'] for p in f['params']], args))
        if len(args) != len(f['params']) or len(f['blocks']) != 1:
            raise ValueError('frozen Core structure')
        block = f['blocks'][0]
        for i, op in enumerate(block['ops']):
            inputs = [env[n] for n in op['args']]
            child = walk(op['attrs']['function'], inputs) if op['op'] == 'call' else None
            row = traces[ti];ti += 1
            if row[:2] != [name,i]:
                raise ValueError('saved expanded opcode order')
            value = row[2];out = op['out'][0]
            if out['type'] == 'u64':
                if type(value) is not int or not 0 <= value < MOD:
                    raise ValueError('saved u64 opcode type/range')
            elif out['type'] == 'bool':
                if type(value) is not bool:
                    raise ValueError('saved bool opcode type')
            else:
                raise ValueError('unexpected Core type')
            if op['op'] == 'call' and value != child:
                raise ValueError('stored child-return/call-site mismatch')
            if op['op'] == 'const' and value != op['attrs']['value']:
                raise ValueError('stored constant differs from frozen literal')
            env[out['name']] = value
        value = env[block['term']['values'][0]]
        if call['return'] != value:
            raise ValueError('stored SSA terminal differs from call return')
        return value
    result = walk('text_q13', arguments)
    return ti == len(traces) == 174 and ci == len(calls) == 5 and result == returned['returned_u64'] and returned['opcode_count_including_call_sites'] == 174 and returned['call_count_including_entry'] == 5


def class_relations(req, ret, core, a):
    tag = '%s:%s:%s' % (req['row'],req['slot'],req['ascii'])
    a.check('class_identity:' + tag, all(ret[k] == req[k] for k in ['row','slot','ascii']))
    bool_checks(a, 'class_preconditions:' + tag, ret['preconditions'], 7)
    bool_checks(a, 'class21checks:' + tag, ret['checks'], 21)
    w = [word_fraction(x) for x in req['weight_words']]
    f = [word_fraction(x) for x in req['feature_words']]
    h,b,beta,l = [word_fraction(req[k]) for k in ['head_word','bias_word','beta_word','saved_output_word']]
    alpha = fraction(ret['alpha']); signs = ret['signs']
    masks = [fraction(x) for x in ret['masked_features']]
    a.check('class_saved_domain:' + tag, len(w)==len(f)==len(signs)==len(masks)==16 and beta==1 and 0<=alpha<=4 and abs(h)<=32 and abs(b)<=4 and sum(map(abs,f))<2)
    a.check('class_saved_coefficients:' + tag, all(s in [-1,0,1] and wv==s*alpha and mv==(fv if s else 0) for s,wv,fv,mv in zip(signs,w,f,masks)))
    nf,nm,nw = [fraction(ret[k]) for k in ['feature_l1','masked_feature_l1','weight_l1']]
    a.check('class_saved_norms:' + tag, nf==sum(map(abs,f)) and nm==sum(map(abs,masks)) and nw==sum(map(abs,w)))
    rr = ret['rounding']
    certs = [rr['alpha'],rr['head'],rr['bias']] + rr['features'] + rr['weights']
    expected_inputs = [alpha,h,b] + masks + w
    a.check('35_saved_rounding_certificates:' + tag, len(certs)==35 and ret['rounding_return_count']==35 and all(round_certificate(c,x) for c,x in zip(certs,expected_inputs)))
    a.check('saved_rounded_arrays:' + tag, ret['feature_q13']==[x['integer'] for x in rr['features']] and ret['weight_q13']==[x['integer'] for x in rr['weights']] and ret['head_q13']==rr['head']['integer'] and ret['bias_q13']==rr['bias']['integer'])
    ai=rr['alpha']['integer']; fi=ret['feature_q13']; wi=ret['weight_q13']; base=ret['base_q13']; args=ret['arguments_u64']
    a.check('saved_rounding_ranges:' + tag, 0<=ai<=32768 and all(type(x) is int and abs(x)<=16384 for x in fi) and wi==[s*ai for s in signs] and all(fi[j]==0 for j in range(16) if signs[j]==0) and base==ret['head_q13']+ret['bias_q13'] and abs(base)<=294912 and -(1<<19)<=base<(1<<19))
    a.check('six_exact_u64_and_strings:' + tag, len(args)==6 and all(type(x) is int and 0<=x<MOD for x in args) and ret['arguments_decimal_strings']==[str(x) for x in args])
    # Decode byte fields to the ALREADY stored quantized words; no affine integer sum.
    lanes = [((args[j//4] >> (16*(j%4))) & 65535)-32768 for j in range(16)]
    ir = ret['integer_reference']; n = ir['exact_q26_integer']; u = ir['returned_u64']
    a.check('packed_fields_equal_saved_words:' + tag, lanes==fi==ir['feature_integers'] and args[4]>>16==0 and args[5]>>36==0 and all(((args[4]>>j)&1)==int(signs[j]<0) for j in range(16)) and (args[5]&65535)==ai==ir['alpha_integer'] and ((args[5]>>16)&1048575)==ir['base_raw20']==base%(1<<20) and ir['base_signed']==base)
    a.check('integer_signed_u64_relation:' + tag, type(n) is int and type(u) is int and 0<=u<MOD and u==n%MOD and ir['returned_signed_i64']==n and ret['core_reference']['returned_u64']==u and ret['core_reference']['returned_signed_i64']==n and abs(n)<=44*S*S+(1<<18) and abs(n)<1<<32)
    exact = fraction(ret['exact_affine']); q = fraction(ret['quantized_affine']); eps = fraction(ret['epsilon']); res = fraction(ret['saved_F64_minus_exact_affine']); bound = fraction(ret['class_bound'])
    a.check('saved_affine_reference_binding:' + tag, exact==fraction(req['saved_exact_affine']) and l==fraction(ret['saved_F64_output_as_exact']) and res==l-exact==fraction(req['saved_signed_residual']) and eps==abs(res))
    a.check('saved_error_bound_relations:' + tag, q==F(n,S*S) and fraction(ret['quantization_error'])==q-exact and abs(q-exact)<=bound and bound==D*(nw+nf+2)+16*D*D and bound<=fraction(ret['uniform_bound'])==UB)
    a.check('stored_Core_wiring174_no_opcode_evaluation:' + tag, core_trace_structure(core,ret['core_reference'],args))
    return {'row':req['row'],'slot':req['slot'],'ascii':req['ascii'],'target':req['target'],'position':req['position'], 'L':l,'A':exact,'Q':q,'epsilon':eps,'bound':bound,'N':n,'U':u,'arguments':args}


def all_returns(z, a, inventory, input_pins, core):
    a.stage = '763_saved_calls'
    calls = Returns(z,a)
    req, admission, _ = calls.read('admit_saved_inputs')
    a.check('admit_saved_lock', req == {'input_lock': z.members['frozen_package/contracts/INPUT_LOCK.json']})
    a.check('admit_saved_input49', admission['input_pins'] == input_pins and admission['fixed_classes']==752 and admission['fixed_groups']==8 and admission['upstream_root_admission']==input_pins['inputs/reference_control/ROOT_ADMISSION.json'])
    wraw = z.read('frozen_package/inputs/reference/T_weight.f64le')
    braw = z.read('frozen_package/inputs/reference/T_bias.f64le')
    a.check('parameter_full6392_words', len(wraw)==4*94*16*8 and len(braw)==4*94*8)
    groups_out, classes_out, workloads_out = [], [], []
    source_result = z.json('science/RESULT.json')
    completed = 0
    for row in range(2):
        before = z.json('frozen_package/inputs/raw/RAW_before_%d.json'%row)
        after = z.json('frozen_package/inputs/raw/RAW_after_%d.json'%row)
        a.check('same_original_raw_input:%d'%row, before['row']==after['row']==row and all(before[k]==after[k] for k in ['packet_identity','selected_positions','labels','features_words','original_selected_words','beta_word']))
        features = [before['features_words'][i*16:(i+1)*16] for i in range(16)]
        heads = [before['original_selected_words'][i*16:(i+1)*16] for i in range(376)]
        beta = before['beta_word']
        a.check('original_full_raw_word_arrays:%d'%row, len(before['features_words'])==16*16 and len(before['original_selected_words'])==376*16 and len(beta)==16 and len(before['selected_positions'])==len(before['labels'])==4)
        row_compact = []
        row_admission = admission['raw_rows'][row]
        a.check('original_admission_raw_row:%d'%row, row_admission == {'row':row,'packet_identity':before['packet_identity'],'positions':before['selected_positions'],'labels':before['labels'],'feature_words':features,'beta_word':beta})
        for slot in range(4):
            stem = 'inputs/reference/REF_%d_%d'%(slot,row)
            oldreq = z.json('frozen_package/'+stem+'.REQUEST.json')
            oldret = z.json('frozen_package/'+stem+'.RETURN.json')
            oldchecks = z.json('frozen_package/'+stem+'.CHECKS.json')
            target,position = before['labels'][slot],before['selected_positions'][slot]
            tag='%d:%d'%(row,slot)
            a.check('original_full_reference_ABI:'+tag, set(oldreq)=={'row','slot','features','head','weights','bias','beta','label','position'} and set(oldret)=={'affine','counts_at_return','output','partial_sums','predicted_ascii','products','progress','scaled'})
            a.check('original_reference_scope:'+tag, oldreq['row']==row and oldreq['slot']==slot and oldreq['label']==target and oldreq['position']==position and [float_word(x) for x in oldreq['features']]==features and [float_word(x) for x in oldreq['head']]==heads[slot*94:(slot+1)*94] and float_word(oldreq['beta'])==beta)
            a.check('original_reference_checks_binding:'+tag, oldchecks['row']==row and oldchecks['slot']==slot and oldchecks['target']==target and oldchecks['position']==position and {k:oldchecks['retained_full_return'][k] for k in ['bytes','sha256']}==input_pins[stem+'.RETURN.json'])
            shapes = all(len(oldret[k])==94 for k in ['affine','output','partial_sums','products','scaled']) and len(oldreq['weights'])==len(oldreq['bias'])==len(oldchecks['real_output_of_rounded_candidate'])==len(oldchecks['F64_minus_real_output'])==94
            a.check('original_complete94_vectors:'+tag, shapes and all(len(v)==16 for k in ['products','partial_sums'] for v in oldret[k]))
            for k in ['affine','output','scaled']:
                for x in oldret[k]:float_word(x)
            for k in ['products','partial_sums']:
                for xs in oldret[k]:
                    for x in xs:float_word(x)
            group=[];rps=[]
            for c in range(94):
                ascii_value=c+33
                req,ret,rp=calls.read('class_r%d_s%d_c%d'%(row,slot,ascii_value))
                offset=(slot*94+c)*16*8;boff=(slot*94+c)*8
                weights=[wraw[offset+8*j:offset+8*(j+1)].hex() for j in range(16)]
                bias=braw[boff:boff+8].hex()
                a.check('original_parameter_words:%s:%d'%(tag,c), [float_word(x) for x in oldreq['weights'][c]]==weights and float_word(oldreq['bias'][c])==bias)
                expected={'row':row,'slot':slot,'ascii':ascii_value,'position':position,'target':target,
                    'feature_words':features,'weight_words':weights,'head_word':heads[slot*94+c],
                    'bias_word':bias,'beta_word':beta,'saved_output_word':float_word(oldret['output'][c]),
                    'saved_exact_affine':record(fraction(oldchecks['real_output_of_rounded_candidate'][c])),
                    'saved_signed_residual':record(fraction(oldchecks['F64_minus_real_output'][c])),
                    'original_request':input_pins[stem+'.REQUEST.json'],'original_return':input_pins[stem+'.RETURN.json'],
                    'original_checks':input_pins[stem+'.CHECKS.json']}
                a.check('complete_class_request_original_words:%s:%d'%(tag,c), req==expected)
                reduced=class_relations(req,ret,core,a)
                reduced['return']=rp
                group.append(reduced);rps.append(rp);row_compact.append(reduced)
                classes_out.append({k:(record(v) if type(v) is F else v) for k,v in reduced.items()})
                completed+=1
            req,ret,rp=calls.read('margin_r%d_s%d'%(row,slot))
            a.check('complete_margin_request:'+tag, req=={'row':row,'slot':slot,'target':target,'class_returns':rps})
            bool_checks(a,'margin5_checks:'+tag,ret['checks'],5)
            a.check('margin_scope_and_count:'+tag, ret['row']==row and ret['slot']==slot and ret['target']==target and ret['position']==position and len(ret['comparisons'])==93)
            winner_l=max(group,key=lambda x:x['L'])['ascii'];winner_n=max(group,key=lambda x:x['N'])['ascii']
            a.check('saved_argmax_only:'+tag, winner_l==ret['winner_saved_first_tie']==oldret['predicted_ascii']==ret['saved_reference_prediction']==target==ret['winner_q13_signed_first_tie']==winner_n)
            t=group[target-33];slacks=[]
            competitors=[x for x in group if x['ascii']!=target]
            for c,cmp in zip(competitors,ret['comparisons']):
                allowance=t['bound']+c['bound']+t['epsilon']+c['epsilon'];margin=t['L']-c['L'];slack=margin-allowance
                expected={'target':target,'competitor':c['ascii'],'saved_F64_margin_exact':record(margin),
                    'same_input_real_margin':record(t['A']-c['A']),'quantized_q26_integer_margin':t['N']-c['N'],
                    'quantized_real_margin':record(t['Q']-c['Q']),'sum_class_bounds':record(t['bound']+c['bound']),
                    'sum_saved_F64_residual_bounds':record(t['epsilon']+c['epsilon']),'total_allowance':record(allowance),
                    'strict_margin_slack':record(slack),'strict_margin_passed':margin>allowance}
                a.check('saved_margin_relations:%s:%d'%(tag,c['ascii']),cmp==expected and slack>0 and t['N']>c['N'])
                slacks.append(slack)
            summary={'row':row,'slot':slot,'target':target,'return':rp,'winner_saved_first_tie':winner_l,
                'winner_q13_signed_first_tie':winner_n,'minimum_strict_margin_slack':record(min(slacks)),
                'all_93_strict_bridge_margins':True}
            a.check('RESULT_group_summary:'+tag, source_result['groups'][row*4+slot]==summary)
            groups_out.append(summary)
        req,ret,rp=calls.read('workload_r%d'%row)
        a.check('workload_complete_request:%d'%row,req=={'row':row,'class_returns':[x['return'] for x in row_compact]})
        bool_checks(a,'workload5_checks:%d'%row,ret['checks'],5)
        names=['WORKLOAD_ROW%d.v1.json'%row,'WORKLOAD_ROW%d.v1.base64.txt'%row,'WORKLOAD_ROW%d.MAP.json'%row]
        wr,br,mr=[z.read('science/'+n) for n in names]
        workload=ret['workload'];mapping=ret['mapping']
        a.check('workload_original_bytes_base64:%d'%row,wr==encoded(workload) and pin(wr)==ret['workload_bytes'] and br==ret['workload_base64'].encode('ascii') and base64.b64decode(br,validate=True)==wr and mr==encoded(mapping))
        a.check('workload_schema376:%d'%row,ret['row']==row and set(workload)=={'schema','warmup_iterations','repetitions','cases'} and workload['schema']=='hepta.hia.agent.workload.v1' and workload['warmup_iterations']==0 and workload['repetitions']==1 and len(workload['cases'])==len(mapping)==376)
        for i,(c,case,mp) in enumerate(zip(row_compact,workload['cases'],mapping)):
            want={'function':'text_q13','arguments':c['arguments'],'expected':{'status':'returned','values':[c['U']]}}
            wantmp={'case_index':i,'row':row,'slot':c['slot'],'ascii':c['ascii'],'class_return':c['return'],
                'arguments_decimal_strings':[str(x) for x in c['arguments']],'expected_u64_decimal_string':str(c['U']),'expected_signed_i64':c['N']}
            a.check('workload_saved_u64_case:%d:%d'%(row,i),case==want and mp==wantmp and all(type(x) is int and 0<=x<MOD for x in case['arguments']+case['expected']['values']))
        summary={'row':row,'workload':z.descriptor('science/'+names[0],names[0]),'base64_transport':z.descriptor('science/'+names[1],names[1]),'mapping':z.descriptor('science/'+names[2],names[2]),'complete_return':rp}
        a.check('RESULT_workload_summary:%d'%row,source_result['workloads'][row]==summary)
        workloads_out.append(summary)
        calls.sequence.extend(names)
    a.stage='whole_sequence_and_counts'
    calls.sequence.extend(['COMPLETION_CHECKS.json','SOURCE_AFTER.json','RESULT.json'])
    mf=z.json('science/FILE_MANIFEST.json'); rows=mf['members']
    a.check('retained_order_before_checks_and_workloads', [x['path'] for x in rows]==calls.sequence)
    a.check('science_full2301_namespace', {n.removeprefix('science/') for n in z.members if n.startswith('science/')}==set(calls.sequence)|{'FILE_MANIFEST.json'} and len(rows)==2300)
    for r in rows:
        a.check('science_full_member_pin:'+r['path'],r==z.descriptor('science/'+r['path'],r['path']))
    readback=z.json('SCIENCE_READBACK.json')
    # Producer readback walks the manifest's 2300 members; our independent ZIP
    # scan additionally verifies the manifest itself as the 2301st science file.
    expected_rb=rows
    a.check('source_science_readback_exact',readback=={'full_bytes_checked':True,'members':expected_rb})
    bool_checks(a,'whole_completion_checks',z.json('science/COMPLETION_CHECKS.json'),9)
    count=source_result['counts']
    a.check('source_success_not_audit_fabricated',source_result['passed'] is True and source_result['status']=='PASSED' and source_result['error'] is None)
    a.check('763_requests_returns_and_total_checks',calls.serial==763 and count['requests']==count['returns']==763 and count['failed_calls']==count['failed_checks']==0 and count['passed_checks']==calls.passed_checks)
    a.check('retained_files_bytes_at_result_boundary',count['retained_files']==len(rows)-1==2299 and count['retained_bytes']==sum(x['bytes'] for x in rows if x['path']!='RESULT.json'))
    a.check('fixed_all_counts',completed==source_result['classes_completed']==752 and len(groups_out)==source_result['groups_completed']==8 and source_result['rounding_returns']==752*35==26320 and source_result['local_core_opcode_returns']==752*174==130848 and len(workloads_out)==2)
    a.check('zero_external_science_scope',all(source_result[k]==0 for k in ['HIA_candidate_imports','HIA_proofs','native_calls','model_calls','codec_calls','new_target_source_reads']) and source_result['hardware_or_loaded_execution_admission'] is False)
    a.check('source_result_before_binding',source_result['source_before']==inventory)
    child_stdout=z.json('stdout.original')
    a.check('child_stdout_exact_summary',child_stdout=={'passed':True,'classes_completed':752,'groups_completed':8,'counts':count,'HIA_proofs':0})
    a.save('CALL_INDEX.json',calls.calls)
    a.save('SAVED_CLASS_RELATIONS.json',classes_out)
    a.save('SAVED_MARGIN_SUMMARIES.json',groups_out)
    a.save('SAVED_WORKLOAD_IDENTITIES.json',workloads_out)
    return {'calls':calls.serial,'classes':completed,'groups':len(groups_out),'competitors':8*93,
        'rounding_certificates':752*35,'stored_Core_opcode_entries':752*174,'workloads':2,'workload_cases_each':376,
        'original_predicates':calls.passed_checks,'result_pin':z.members['science/RESULT.json'],
        'source_result_scope':source_result['scope'],'actual_HIA_calls':0,'new_quantization_or_Core_or_reference_calls':0}
