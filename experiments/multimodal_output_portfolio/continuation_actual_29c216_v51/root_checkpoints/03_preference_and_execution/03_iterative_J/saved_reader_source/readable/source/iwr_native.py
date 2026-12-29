"""Stored native wire, conditioning and returned-word joins only."""
import hashlib
import math
import struct
from reader_io import require, same, canonical


def word(x):
    require(type(x) is float and math.isfinite(x),'Finite retained F64 scalar')
    return struct.pack('>d',x).hex()


def unword(s):
    require(type(s) is str and len(s)==16 and all(c in '0123456789abcdef' for c in s),
            'Canonical original F64 wire word')
    x=struct.unpack('>d',bytes.fromhex(s))[0]
    require(math.isfinite(x),'Finite original wire return'); return x


def verify(ret,binding,rows,nodes,live):
    ncmd=18 if live else 10; ncallbacks=71 if live else 39
    callbacks=[(seq,ret.value(seq)) for seq in ret.series('gc.native_callback',ncallbacks)]
    groups={}
    for seq,v in callbacks: groups.setdefault((v['operation'],v['phase']),[]).append((seq,v))
    expected={('native_worker_start','request'):1,('native_worker_start','returned'):1,
        ('native_numeric','request'):ncmd,('native_numeric','returned'):ncmd,
        ('native_c0_scalar','request'):8,('native_c0_scalar','returned'):8,
        ('native_worker_terminal','returned'):1}
    if live: expected.update({('native_c0_reverse','request'):8,('native_c0_reverse','returned'):8})
    require({k:len(v) for k,v in groups.items()}==expected,'Exact successful native callbacks for this current/trial scope')
    start=groups[('native_worker_start','request')][0][1]
    started=groups[('native_worker_start','returned')][0][1]
    terminal=groups[('native_worker_terminal','returned')][0][1]
    require(same(start['binding'],binding['numeric_inputs']['native_binding'])
            and same(started['binding'],start['binding']) and same(terminal['binding'],start['binding'])
            and terminal['exit_code']==0 and terminal['commands']==ncmd and terminal['contexts']==8
            and terminal['failed'] is False and terminal['terminated_on_failure'] is False
            and terminal['stdout_tail_hex']=='' and len(bytes.fromhex(terminal['stderr_hex']))<=65536,
            'Fresh qualified native session actually completed, including saved stderr')
    commands=('HELLO',)+('LINEARIZE',)*8+(('VJP',)*8 if live else ())+('QUIT',)
    wire={}; returnedbytes=0
    for ordinal,(qrow,rrow,command) in enumerate(zip(groups[('native_numeric','request')],
                                                    groups[('native_numeric','returned')],commands),1):
        qs,q=qrow; rs,r=rrow; raw=bytes.fromhex(q['raw_hex']); out=bytes.fromhex(r['raw_hex'])
        require(qs<rs and q['sequence']==r['sequence']==ordinal and q['command']==r['command']==command
                and raw.endswith(b'\n') and out.endswith(b'\n') and b'\r' not in raw+out
                and len(raw)<=2048 and len(out)<=2048 and q['request_sha256']==hashlib.sha256(raw[:-1]).hexdigest()
                and r['return_sha256']==hashlib.sha256(out).hexdigest(), 'Whole ordered original native frames')
        request=raw[:-1].decode('ascii').split('\t'); response=out[:-1].decode('ascii').split('\t')
        require(request[:2]==[command,str(ordinal)]
                and response[:4]==['OK',str(ordinal),command,q['request_sha256']]
                and response[-1]=='DENY_ALL' and r['io_prefix']['sequence']==ordinal
                and r['io_prefix']['stdin_written_bytes']==len(raw), 'Native wire request/return identity')
        if ordinal==1:
            require(request==['HELLO','1','ndu.native-c0.numeric.v1'] and len(response)==10
                    and response[4]=='ndu.native-c0.numeric.v1' and response[6:9]==['1000000','1024','4096'],
                    'Exact original numeric ABI, not HIA proof authority')
        elif ordinal==ncmd: require(request==['QUIT',str(ncmd)] and response[4]=='8','Original once-only QUIT')
        elif command=='LINEARIZE': require(len(request)==9 and len(response)==22 and response[4]==str(ordinal),'Exact LIN frame dimensions')
        else: require(command=='VJP' and len(request)==6 and len(response)==17,'Exact retained VJP frame dimensions')
        wire[ordinal]=(qs,rs,request,response); returnedbytes+=len(out)
    require(terminal['stdout_bytes']==returnedbytes,'Complete native stdout total including terminal tail')
    scalars={}; names=('mean_increment','mean_utility','covariance','cross_moment','z',
        'normalized_weight_minus','normalized_weight_plus','maximum_weight','scaled_total_weight',
        'normalization_residual','condition_estimate','increment_eigenvalue_lower_estimate','maximum_relative_residual')
    for pos,(qrow,rrow) in enumerate(zip(groups[('native_c0_scalar','request')],groups[('native_c0_scalar','returned')])):
        row,mode=divmod(pos,4); qs,q=qrow; rs,r=rrow; ordinal=pos+2
        wqs,wrs,request,response=wire[ordinal]; cond=q['conditioning']; step=r['step']
        outerqseq=ret.series('gc.native.'+str(mode)+'.request',2)[row]
        outerrseq=ret.series('gc.native.'+str(mode)+'.return',2)[row]
        outerq=ret.value(outerqseq); outerr=ret.value(outerrseq)
        state=nodes[(row,('stop',))]['state']
        parent_words=[]
        for name in ('boundary','active','age','escape'):
            a=state[name]
            require(a.dtype=='<f8','Original full-state word format')
            parent_words.extend(word(x[0]) for x in struct.iter_unpack('<d',a.raw))
        require(len(parent_words)==400 and same(cond['full_state_words'],parent_words),
                'Actual complete400 parent-state words feed the original state-dependent C0 preferences')
        require(outerqseq<qs<wqs<wrs<rs<outerrseq
                and outerq['actual_row']==rows[row]['identity'] and cond['tree_identity']==rows[row]['identity']
                and cond['action']==mode+1 and cond['path']==() and cond['row']==0
                and same(cond['native_binding'],dict(start['binding'],covariance_profile_digest=wire[1][3][5]))
                and all(same(cond[k],v) for k,v in outerq['conditioning'].items())
                and q['conditioning_digest']==hashlib.sha256(canonical(cond)).hexdigest()==request[2]
                and tuple(request[3:])==tuple(cond['raw_weight_words'])+tuple(cond['increment_words'])+tuple(cond['child_words']),
                'This actual new row and child pair supplied the native request')
        require(tuple(cond['child_words'])==tuple(word(v) for v in outerq['children'])
                and cond['current_fee_word']==word(float(outerq['current_fee']))
                and cond['duration_micros']==1000000
                and cond['clock_scope']=='h1_model_reference_not_QVI_or_wall', 'Original actual children/current fee/reference clock')
        primal=dict(step['native_primal'])
        require(primal['handle']==ordinal and primal['request_digest']==response[3]
                and primal['law_digest']==response[5] and primal['estimate_digest']==response[6]
                and primal['receipt_digest']==response[7] and primal['conditioning_digest']==request[2]
                and primal['authority']=='DENY_ALL' and primal['duration_micros']==1000000
                and primal['convention']=='Increment' and same(primal['input_words'],request[3:]),
                'Actual native primal receipt retained in the scalar step')
        for name,raw in zip(names,response[8:-1]):
            require(word(primal[name])==raw,'Exact native returned word '+name)
        require(same(step['coefficients'],q['coefficients'])
                and step['conditioning_digest']==q['conditioning_digest']
                and word(step['mean'])==word(primal['mean_utility'])
                and word(step['z'])==word(primal['z'])
                and same(step['weights'],(primal['normalized_weight_minus'],primal['normalized_weight_plus']))
                and same(step['increments'],tuple(unword(x) for x in cond['increment_words']))
                and word(step['probability_plus'])==cond['raw_weight_words'][1]
                and word(step['complement'])==cond['raw_weight_words'][0], 'Native returned fields to saved C0 step')
        require(r['old_closed_step_reused'] is False and r['covariance_forced_to_one'] is False
                and same(r['outside_fee'],float(outerq['current_fee']))
                and same(outerr['scalar_steps'],(step,)) and same(outerr['values'],(r['net_value'],))
                and same(outerr['current_fees'],(r['outside_fee'],))
                and same(outerr['full_state_words'],(tuple(unword(x) for x in cond['full_state_words']),))
                and same(outerr['features'],(tuple(unword(x) for x in cond['feature_words']),)),
                'Full original C0/state/feature return enters exactly this scalar graph')
        scalars[(row,mode)]={'request':outerq,'return':outerr,'callback':r}
    if live:
        used=set()
        for ordinal,(qrow,rrow) in enumerate(zip(groups[('native_c0_reverse','request')],
                                                  groups[('native_c0_reverse','returned')]),10):
            qs,q=qrow; rs,r=rrow; wqs,wrs,request,response=wire[ordinal]
            handle=q['step']['native_primal']['handle']; row,mode=divmod(handle-2,4)
            require(handle not in used and handle in range(2,10), 'Every issued current C0 context reversed exactly once')
            used.add(handle); source=scalars[(row,mode)]; primal=q['step']['native_primal']
            require(same(q['step'],source['callback']['step']) and request[2:4]==[str(handle),primal['request_digest']]
                and request[4:]==[word(q['mean_utility_seed']),word(q['z_seed'])]
                and response[4:7]==[str(handle),primal['law_digest'],primal['estimate_digest']],
                'Actual same-primal native VJP input/seed and original output digests')
            label='gc.C0_vjp.'+str(row)+'.'+str(mode)
            outerq=ret.one(label+'.request'); outerr=ret.one(label+'.return')
            action=ret.value(ret.series('gc.J.action_vjp.return',2)[row])
            seed=struct.unpack_from('<d',action['value'].raw,8*(mode+1))[0]
            require(ret.series(label+'.request',1)[0]<qs<wqs<wrs<rs<ret.series(label+'.return',1)[0]
                and word(q['value_bar'])==word(outerq['seed'])==word(seed)
                and q['mean_increment_covariance_raw_cross_seeds']==0
                and q['old_closed_child_probability_vjp_called'] is False,
                'Risk-tilted actual J action cotangent, not an unrelated seed')
            v=r['returned']; native=v['native_return']
            names=('weight_minus','increment_minus','utility_minus','weight_plus','increment_plus','utility_plus',
                   'duration_seconds','maximum_relative_linear_residual')
            require(native['seed_digest']==response[7] and native['law_digest']==response[5]
                and native['estimate_digest']==response[6] and native['authority']=='DENY_ALL', 'All original VJP digest fields')
            for name,raw in zip(names,response[8:-1]): require(word(native[name])==raw,'Exact VJP returned word '+name)
            require(same(v['children'],(native['utility_minus'],native['utility_plus']))
                and word(v['duration_storage_bar'])==word(native['duration_seconds'])
                and v['fixed_h1_no_physical_clock_derivative'] is True
                and all(same(outerr[k],(v[k],)) for k in ('full_state','children','probability_plus','current_fee','features')),
                'Full native child/state/probability/fee cotangent return enters the same actual reverse')
        require(used==set(range(2,10)), 'All eight live native contexts consumed')
    return scalars,{'callbacks':ncallbacks,'commands':ncmd,'new_contexts':8,'VJP_calls':8 if live else 0,
        'full_native_wire_source_and_return_words_joined':True,
        'native_C0_cubic_sqrt_tanh_or_preference_map_recomputed':False}
