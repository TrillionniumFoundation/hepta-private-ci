"""Independent integer reconstruction of the fixed exact certificate.

No numpy, scipy, solver, owner scientific module, or neural forward is imported.
Every finite IEEE F64 is decoded as an integer times 2^-1074; coefficient
aggregation uses integer products at scale 2^-2148, not the author's Fraction
group accumulator. Original general rational RHS values remain exact Fraction.
"""
import gzip
import hashlib
import io
import json
import math
import os
import resource
import struct
import sys
import time
import traceback
import zipfile
from fractions import Fraction as F
from pathlib import Path

BASE=Path('/workspace/scratch/4f65de059a71')
TASK=BASE/'neuron_audit/e6_dual_bound'
ROOT=Path(__file__).resolve().parent
OUT=ROOT/'independent_verification_v1'
ONE=1<<1074
PRODUCT=1<<2148
SIGN=1<<63


def pin(raw):return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def store(path,obj):
    raw=(json.dumps(obj,indent=2,sort_keys=True,allow_nan=False)+'\n').encode()
    with path.open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())


def integer_f64(word):
    exponent=(word>>52)&2047
    assert exponent!=2047
    mantissa=word&((1<<52)-1)
    n=mantissa if exponent==0 else ((1<<52)|mantissa)<<(exponent-1)
    return -n if word&SIGN else n


def exact_words(raw):
    assert len(raw)%8==0
    return [integer_f64(x[0]) for x in struct.iter_unpack('<Q',raw)]


def rationals(raw):
    assert len(raw)>=12 and raw[:8]==b'HQ147FR1'
    size=struct.unpack_from('<I',raw,8)[0];cursor=12;out=[]
    for _ in range(size):
        assert cursor+9<=len(raw)
        sign,ns,ds=struct.unpack_from('<BII',raw,cursor);cursor+=9
        assert sign in (0,1) and ds>0 and cursor+ns+ds<=len(raw)
        nr=raw[cursor:cursor+ns];dr=raw[cursor+ns:cursor+ns+ds];cursor+=ns+ds
        assert (not nr or nr[-1]) and dr[-1] and (nr or not sign)
        n=int.from_bytes(nr,'little');d=int.from_bytes(dr,'little')
        assert d>0 and math.gcd(n,d)==1
        out.append(F(-n if sign else n,d))
    assert cursor==len(raw)
    return out


def aggregate(weights,h,destination):
    count=0
    for action,w in enumerate(weights):
        if w:
            for j in range(49):destination[49*action+j]+=w*h[j]
            count+=49
    return count


def main():
    assert __debug__
    self_raw=Path(__file__).read_bytes()
    frozen_raw=(ROOT/'INDEPENDENT_VERIFICATION_PROTOCOL.json').read_bytes()
    frozen=json.loads(frozen_raw)
    assert frozen['verifier']==pin(self_raw)
    OUT.mkdir(mode=0o700,exist_ok=False)
    store(OUT/'CLAIM.json',dict(key=frozen['key'],protocol=pin(frozen_raw),verifier=pin(self_raw),automatic_retry=False))
    resource.setrlimit(resource.RLIMIT_CPU,(120,121))
    resource.setrlimit(resource.RLIMIT_AS,(1<<30,1<<30))
    resource.setrlimit(resource.RLIMIT_FSIZE,(64<<20,64<<20))
    os.nice(15)
    if hasattr(os,'sched_getaffinity'):os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    start_wall,start_cpu=time.monotonic(),time.process_time()
    counts=dict(old_rows=0,new_rows=0,coefficient_integer_products=0,raw_target_rows=0,support_checks=0)
    result=dict(status='STARTED',independent_verification_complete=False,counts=counts,
        new_solver_calls=0,new_model_calls=0,new_candidates=0,new_head_calls=0,
        old_scientific_key_replayed=False,independent_full_row_reconstruction=True)
    def budget():
        assert time.monotonic()-start_wall<115,'independent verification wall threshold'
        assert time.process_time()-start_cpu<115,'independent verification CPU threshold'
    try:
        protocol_raw=(TASK/'PROTOCOL_FROZEN.json').read_bytes()
        assert pin(protocol_raw)==frozen['scientific_protocol']
        protocol=json.loads(protocol_raw)
        for name,item in protocol['source_pins'].items():assert pin((TASK/'source'/name).read_bytes())==item
        inputs={}
        for name,item in protocol['shared_inputs'].items():
            raw=Path(item['path']).read_bytes()
            assert pin(raw)=={k:item[k] for k in ('bytes','sha256')}
            inputs[name]=raw
        execution=TASK/'execution_v1'
        terminal_raw=(execution/'RESULT_PUBLIC.json').read_bytes()
        witness_raw=(execution/'EXACT_WEIGHTED_ROW_AND_SUPPORT.private.json').read_bytes()
        assert pin(terminal_raw)==frozen['scientific_result'] and pin(witness_raw)==frozen['scientific_witness']
        terminal=json.loads(terminal_raw);witness=json.loads(witness_raw)
        parent_raw=(execution/'PARENT_RECEIPT.json').read_bytes()
        parent=json.loads(parent_raw)
        claim=json.loads((execution/'CLAIM.json').read_bytes())
        assert parent['protocol_sha256']==claim['protocol_sha256']==pin(protocol_raw)['sha256']
        assert parent['key']==claim['key']==protocol['scientific_key']==terminal['scientific_key']
        assert parent['child_reaped'] and parent['exit_code']==0 and not parent['timed_out']
        assert parent['failure'] is None and not parent['cleanup_errors'] and parent['result_parse_error'] is None
        assert parent['work_accounting']=='complete_result_and_durable_intents' and not parent['unmatched_started_completed']
        assert terminal['scientific_completed'] and terminal['exit_code']==0
        for name in ['solver_calls','new_weight_candidates','new_head_matvecs','new_argmax_calls','new_full_Actor_calls','new_value_DP_calls','training_steps']:
            assert terminal[name]==0
        assert claim['source_pins']==protocol['source_pins']
        for item in parent['artifacts']:assert pin((execution/item['name']).read_bytes())=={k:item[k] for k in ('bytes','sha256')}
        for item in terminal['completed_artifacts']:assert pin((execution/item['name']).read_bytes())=={k:item[k] for k in ('bytes','sha256')}
        events=[json.loads(x) for x in (execution/'PARENT_EVENTS.jsonl').read_text().splitlines()]
        assert [x['event'] for x in events]==['CHILD_LAUNCH_INTENT','CHILD_OBSERVED','CHILD_TERMINAL_OBSERVED']
        z=exact_words(inputs['saved_dual']);assert len(z)==77340
        lambdas=[max(0,n) for n in z[:76898]]
        lambda_fractions=[F(n,ONE) for n in lambdas]
        assert rationals((execution/'FIXED_POSITIVE_MULTIPLIERS.private.rationals').read_bytes())==lambda_fractions
        transformed=json.loads((execution/'MULTIPLIER_TRANSFORM.json').read_bytes())
        assert transformed['positive']==sum(n>0 for n in lambdas)
        assert transformed['negative_clamped']==sum(n<0 for n in z[:76898])
        assert transformed['zeros']==sum(n==0 for n in lambdas)
        with zipfile.ZipFile(io.BytesIO(inputs['SHARED_EXACT_CONTRACT.zip'])) as archive:
            contract=json.loads(archive.read('CONTRACT.json'))
            exact=rationals(archive.read('EXACT_VALUES.rationals'))
            common=json.loads(archive.read('COMMON_COMPILE_RESULT.json'))
        assert len(exact)==38483
        assert contract['matrix_A_sha256']==common['A']['sha256']
        assert all(rhs+F(1,1<<36)<=0 for rhs in exact[13165:24259])
        for value,entry in zip(exact[24259:30281],contract['new_constant_rows']):
            assert value>0 if entry['strict_positive'] else value>=0
        assert all(-1<=v<=1 for v in exact[30281:])
        old_ids=list(struct.iter_unpack('<5i',inputs['SHARED_ROW_IDENTITIES.i32le']))
        new_gids=[x[0] for x in struct.iter_unpack('<i',inputs['SHARED_NEW_GROUP_IDS.i32le'])]
        assert len(old_ids)==13165 and len(new_gids)==len(set(new_gids))==4448
        new_offsets={gid:i*392 for i,gid in enumerate(new_gids)}
        old_weights={};old_hidden={};old_digest=hashlib.sha256();weighted=hashlib.sha256();d_old=F(0)
        for i,(origin,row,gid,target,competitor) in enumerate(old_ids):
            if i%256==0:budget()
            assert origin in (0,1) and target!=competitor
            offset=392*gid if origin==0 else new_offsets[gid]
            source=inputs['SHARED_H_OLD.f64le'] if origin==0 else inputs['SHARED_H_NEW.f64le']
            hidden=source[offset:offset+392];assert len(hidden)==392
            h_words=struct.unpack('<49Q',hidden);identity=(origin,gid)
            if identity not in old_weights:old_weights[identity]=[0,0,0];old_hidden[identity]=exact_words(hidden)
            a_words=[0]*147
            for action,sign in ((target,1),(competitor,-1)):
                if action in (1,2,3):
                    old_weights[identity][action-1]+=sign*lambdas[i]
                    for j,word in enumerate(h_words):
                        a_words[49*(action-1)+j]=0 if origin==0 and word&(SIGN-1)==0 else word^(SIGN if sign<0 else 0)
            old_digest.update(struct.pack('<147Q',*a_words))
            d_old+=lambda_fractions[i]*exact[i]
            weighted.update(f'old|{i}|{lambda_fractions[i]}|{exact[i]}\n'.encode())
            counts['old_rows']+=1
        assert old_digest.hexdigest()==contract['matrix_A_sha256']
        c_old=[0]*147
        for key,weights in old_weights.items():
            counts['coefficient_integer_products']+=aggregate(weights,old_hidden[key],c_old)
        with zipfile.ZipFile(io.BytesIO(inputs['group_records'])) as archive:
            manifest=json.loads(archive.read('MANIFEST.json'));data={}
            assert set(archive.namelist())==set(manifest)|{'MANIFEST.json'}
            for name,item in manifest.items():
                payload=archive.read(name);assert pin(payload)=={k:item[k] for k in ('bytes','sha256')}
                if name in ('GROUP_KEYS.raw406','ROW_TO_GROUP.u32le','TARGET_ROWS.private.json.gz'):data[name]=payload
        keys=data['GROUP_KEYS.raw406'];assert len(keys)==48139*406
        row_gids=[x[0] for x in struct.iter_unpack('<I',data['ROW_TO_GROUP.u32le'])]
        rows=json.loads(gzip.decompress(data['TARGET_ROWS.private.json.gz']))
        assert len(rows)==len(row_gids)==76984 and set(row_gids)==set(range(48139))
        labels=[None]*48139;sizes=[0]*48139
        unsafe=retained=0
        for index,(row,gid) in enumerate(zip(rows,row_gids)):
            key=keys[406*gid:406*(gid+1)]
            assert bytes(row['legal_mask'])==key[384:390]
            target=row['target'];assert type(target) is int and 0<=target<6 and key[384+target]
            assert target==(row['old_action'] if row['unsafe'] else row['e6_action'])
            assert target in row['required_allowed']
            label=(target,row['old_action'],row['e6_action'])
            if labels[gid] is None:labels[gid]=label
            assert labels[gid]==label
            if row['original49']:assert target==row['e6_action']
            unsafe+=bool(row['unsafe']);retained+=target==row['e6_action']!=row['old_action']
            sizes[gid]+=1;counts['raw_target_rows']+=1
        assert unsafe==227 and retained==752
        mapping=list(struct.iter_unpack('<4I',inputs['saved_target_mapping']));assert len(mapping)==63733
        c_new=[0]*147;d_new=0;d_family={'revert':0,'keep':0}
        index=constants=unique_strict=raw_pairs=raw_strict=0
        previous_key=None
        for gid,(target,old,e6) in enumerate(labels):
            if gid%256==0:budget()
            key=keys[406*gid:406*(gid+1)]
            if previous_key is not None:assert previous_key<key
            previous_key=key
            terminal_scores=exact_words(key[390:]);fixed={0:0,4:terminal_scores[0],5:terminal_scores[1]}
            weights=[0,0,0]
            for competitor,legal in enumerate(key[384:390]):
                if not legal or competitor==target:continue
                strict=competitor<target;unique_strict+=strict
                raw_pairs+=sizes[gid];raw_strict+=sizes[gid]*strict
                if target in fixed and competitor in fixed:
                    difference=fixed[target]-fixed[competitor]
                    assert difference>0 if strict else difference>=0
                    constants+=1;continue
                assert mapping[index]==(gid,target,competitor,int(strict))
                weight=lambdas[13165+index];rhs=fixed.get(competitor,0)-fixed.get(target,0)
                d_new+=weight*rhs;d_family['revert' if target!=e6 else 'keep']+=weight*rhs
                for action,sign in ((target,1),(competitor,-1)):
                    if action in (1,2,3):weights[action-1]+=sign*weight
                weighted.update(f'new|{index}|{lambda_fractions[13165+index]}|{F(rhs,ONE)}\n'.encode())
                index+=1;counts['new_rows']+=1
            counts['coefficient_integer_products']+=aggregate(weights,exact_words(key[:384])+[ONE],c_new)
        assert (index,constants,unique_strict,raw_pairs,raw_strict)==(63733,72756,88403,212182,139227)
        assert counts['coefficient_integer_products']==terminal['counts']['coefficient_product_terms']==2397962
        co=[F(x,PRODUCT) for x in c_old];cn=[F(x,PRODUCT) for x in c_new];c=[x+y for x,y in zip(co,cn)]
        dn=F(d_new,PRODUCT);d=d_old+dn
        assert co==list(map(F,witness['c_old'])) and cn==list(map(F,witness['c_new']))
        assert c==list(map(F,witness['c'])) and d==F(witness['d'])
        assert d_old==F(witness['d_old']) and dn==F(witness['d_new'])
        assert {k:F(v,PRODUCT) for k,v in d_family.items()}=={k:F(v) for k,v in witness['d_new_family'].items()}
        assert weighted.hexdigest()==witness['weighted_original_row_stream_sha256']
        params=exact_words(inputs['SHARED_PARAMETERS.f64le']);assert len(params)==686
        parent196=[F(x,ONE) for x in params[490:686]];p=parent196[:147]
        b49=[F(x,ONE) for x in params[441:490]]
        model=json.loads(gzip.decompress(inputs['SHARED_R3_MODEL.json.gz']))['network']
        actual_head=b''.join(struct.pack('<49d',*(row+[bias])) for row,bias in zip(model['w2'],model['b2']))
        assert actual_head==inputs['SHARED_PARAMETERS.f64le'][:147*8]+inputs['SHARED_PARAMETERS.f64le'][441*8:490*8]
        fixed_distance=sum(((x-y)**2 for x,y in zip(b49,parent196[147:])),F(0))
        radius=F(16)-fixed_distance;eta=F(contract['outer_box_halfside_exact'])
        assert radius>=0 and eta>0
        assert eta==F(112263146002103006206191890674319089359,340282366920938463463374607431768211456)
        assert p==list(map(F,witness['parent'])) and fixed_distance==F(witness['fixed_B_parent_distance_squared'])
        assert radius==F(witness['radius_squared']) and eta==F(witness['eta'])
        center=sum((x*y for x,y in zip(c,p)),F(0));l1=sum(map(abs,c),F(0));c2=sum((x*x for x in c),F(0))
        u=[F(max(0,z[77045+j])-max(0,z[76898+j]),ONE) for j in range(147)]
        v=[x-y for x,y in zip(c,u)];u1=sum(map(abs,u),F(0));v2=sum((x*x for x in v),F(0))
        residual=d-center;box=residual-eta*l1;ball=residual**2-radius*c2
        t=residual-eta*u1;split=t*t-radius*v2
        checks={
          'box_only':dict(strict_excess_exact=str(box),contradiction=box>0),
          'R4_only':dict(positive_side_exact=str(residual),squared_gap_exact=str(ball),contradiction=residual>0 and ball>0),
          'fixed_dual_split':dict(positive_side_exact=str(t),squared_gap_exact=str(split),contradiction=t>0 and split>0)}
        assert checks==witness['checks']==terminal['support_checks']
        for name,value in dict(center_dot=center,c_l1=l1,c_norm_squared=c2,u_l1=u1,v_norm_squared=v2).items():assert value==F(witness[name])
        assert u==list(map(F,witness['u'])) and v==list(map(F,witness['v']))
        counts['support_checks']=3
        assert all(x['contradiction'] for x in checks.values())
        assert terminal['original_real_contract_excluded'] and terminal['stored_F32_with_exact_and_native_gates_excluded']
        assert not terminal['native_argmax_only_domain_excluded'] and not terminal['other_safe_action_tables_or_changed_body_excluded']
        for key,value in terminal['counts'].items():
            if key.endswith('_started'):assert terminal['counts'][key[:-8]+'_completed']==value
        for item in parent['artifacts']:assert pin((execution/item['name']).read_bytes())=={k:item[k] for k in ('bytes','sha256')}
        assert (execution/'PARENT_RECEIPT.json').read_bytes()==parent_raw
        for name,item in protocol['source_pins'].items():assert pin((TASK/'source'/name).read_bytes())==item
        for name,item in protocol['shared_inputs'].items():assert pin(Path(item['path']).read_bytes())=={k:item[k] for k in ('bytes','sha256')}
        result.update(status='PASS_INDEPENDENT_EXACT_CERTIFICATE',independent_verification_complete=True,
            scientific_key=protocol['scientific_key'],scientific_protocol=pin(protocol_raw),scientific_result=pin(terminal_raw),
            scientific_witness=pin(witness_raw),source_pins_rechecked=8,input_pins_rechecked=17,
            scientific_parent_receipt=pin(parent_raw),sources_inputs_and_outputs_unchanged_after_verification=True,
            archived_parent_artifacts_rehashed=len(parent['artifacts']),
            all_147_old_new_combined_coefficients_match=True,all_original_RHS_and_fixed_multipliers_match=True,
            restored_old_dense_A_sha256=old_digest.hexdigest(),weighted_original_row_stream_sha256=weighted.hexdigest(),
            fixed_saved_multiplier_rule_reproduced=True,support_checks=checks,
            display_only_approximations=dict(box_excess=float(box),ball_positive_side=float(residual),
                ball_squared_gap=float(ball),split_positive_side=float(t),split_squared_gap=float(split)),
            domain='fixed full target action table, original exact comparisons, original parent Fraction box and full196 R4, fixed H/B49/terminal/mask',
            native_argmax_only_domain_excluded=False,changed_body_or_other_target_or_budget_excluded=False,
            original_scientific_cost=dict(worker_cpu_seconds=terminal['cpu_seconds'],worker_wall_seconds=terminal['wall_seconds'],
                parent_observed_child_cpu_seconds=parent['child_user_seconds_observed']+parent['child_system_seconds_observed'],
                parent_cpu_seconds=parent['parent_cpu_seconds'],entry_to_receipt_wall_seconds=parent['elapsed_entry_to_receipt_seconds']))
    except BaseException as exc:
        result.update(status='INDEPENDENT_VERIFICATION_FAILED',error_type=type(exc).__name__,error=str(exc),traceback=traceback.format_exc())
    finally:
        result.update(independent_verifier_cpu_seconds=time.process_time()-start_cpu,
            independent_verifier_wall_seconds=time.monotonic()-start_wall,
            independent_verifier_max_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            result_fsync_reporting_cost_excluded=True)
        store(OUT/'RESULT.json',result)
        print(json.dumps(dict(path=str(OUT/'RESULT.json'),**pin((OUT/'RESULT.json').read_bytes()),status=result['status'],
            cpu_seconds=result['independent_verifier_cpu_seconds'],wall_seconds=result['independent_verifier_wall_seconds'])),flush=True)
    if not result['independent_verification_complete']:raise SystemExit(1)


if __name__=='__main__':main()
