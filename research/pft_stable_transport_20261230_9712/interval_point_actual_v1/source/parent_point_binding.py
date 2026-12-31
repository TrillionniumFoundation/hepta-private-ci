"""Metadata closure and bounded exact envelope/w loading; no solver invocation."""
from fractions import Fraction as F
import hashlib
import io
import json
import math
import re
import struct

ARTIFACTS={'analytic','analytic_manifest','candidate_manifest','coefficients','global_public',
           'global_witness','input','input_manifest','strict_public','strict_witness'}
META=('original_manifest','global_manifest','input_manifest','original_protocol','global_freeze')
CORE_SHA='628d80375cd7e9c25de9efd1cf1642cca9a76faefe43654dabc4490025592b9e'


class BindingError(ValueError):
    pass


def inc(work,key,n=1):work[key]=work.get(key,0)+n


def need(ok,message,work):
    inc(work,'checks_attempted')
    if not ok:raise BindingError(message)
    inc(work,'checks_completed')


def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=True,allow_nan=False).encode()


def digest(value):return hashlib.sha256(canonical(value)).hexdigest()


def strict_json(data):
    def pairs(items):
        result={}
        for k,v in items:
            if k in result:raise BindingError('duplicate JSON key')
            result[k]=v
        return result
    def invalid(_):raise BindingError('nonfinite JSON number')
    result=json.loads(data,object_pairs_hook=pairs,parse_constant=invalid)
    def check(value):
        if type(value) is float and not math.isfinite(value):raise BindingError('nonfinite JSON value')
        if isinstance(value,dict):
            for v in value.values():check(v)
        elif isinstance(value,list):
            for v in value:check(v)
    check(result);return result


def identity(record):return {k:record[k] for k in ('bytes','sha256')}


def exact(record,work):
    inc(work,'rational_records_attempted')
    need(type(record) is dict and {'numerator_hex','denominator_hex'}<=set(record),'exact hex record required',work)
    ns,ds=record['numerator_hex'],record['denominator_hex']
    need(all(type(x) is str and len(x)<=2051 and re.fullmatch(r'-?0x[0-9a-f]+',x) for x in (ns,ds)),'bounded hex fractions',work)
    n,d=int(ns,16),int(ds,16)
    need(d>0 and hex(n)==ns and hex(d)==ds and math.gcd(n,d)==1,'canonical reduced hex fraction',work)
    need(max(abs(n).bit_length(),d.bit_length())<=8192,'fraction cap',work)
    inc(work,'rational_records_completed');return F(n,d)


def wire_fraction(record,work):
    inc(work,'wire_fractions_attempted')
    need(type(record) is list and len(record)==2,'wire rational pair required',work)
    need(all(type(s) is str and len(s)<=2468 and re.fullmatch(r'-?(0|[1-9][0-9]*)',s) for s in record),'bounded decimal pair',work)
    n,d=map(int,record)
    need(d>0 and str(n)==record[0] and str(d)==record[1] and math.gcd(n,d)==1,'canonical decimal pair',work)
    need(max(abs(n).bit_length(),d.bit_length())<=8192,'wire fraction cap',work)
    inc(work,'wire_fractions_completed');return F(n,d)


def metadata_context(meta,profile,work):
    records=profile['records'];original,global_m=meta['original_manifest'],meta['global_manifest']
    need(original['schema']=='hepta.joint_scale.candidate_manifest.v1' and global_m['schema']=='hepta.rank2-piecewise.candidate-manifest.v1','manifest schema',work)
    for field,key in [('input_sha256','input_npz'),('protocol_sha256','original_protocol'),('source_manifest_sha256','original_source_manifest')]:
        need(original[field]==records[key]['sha256'],'original parent chain: '+field,work)
    need(identity(meta['input_manifest']['private_artifact'])==identity(records['input_npz']),'input manifest identity',work)
    for entry,key in [(original['analytic'],'analytic_npz'),(global_m['coefficient_archive'],'coefficient_npz')]:
        need(identity(entry)==identity(records[key]),'archive provenance: '+key,work)
    need(global_m['freeze_sha256']==records['global_freeze']['sha256'],'global freeze',work)
    fields={'a1','a3','b1','b3','base_b1','base_b3','base_ln_bias','base_ln_weight','base_w1','base_w3'}
    need(set(global_m['original_fields'])==fields,'ten parent fields',work)
    parent=digest(global_m['original_fields'])
    need(parent==global_m['parent_id'],'ten-field parent identity',work)
    arrays=original['analytic_arrays']
    for name in ('C','D'):
        need(arrays[name]==profile['array_records'][name] and arrays[name]['shape']==[42,764] and arrays[name]['dtype']=='float64','C/D provenance',work)
    need(sorted(arrays)==profile['archive_keys'],'analytic member roster',work)
    rows=profile['rows']
    need(rows==list(range(4,768)),'physical selected row mapping',work)
    inc(work,'metadata_row_byte_encodings_attempted')
    raw=b''.join(struct.pack('<q',j) for j in rows)
    row_record={'shape':[764],'dtype':'int64','sha256':hashlib.sha256(raw).hexdigest()}
    inc(work,'metadata_row_byte_encodings_completed')
    need(row_record==original['candidate_arrays']['selected_rows']==global_m['candidate_arrays']['selected_rows'],'physical row record',work)
    need(global_m['coefficient_arrays']['w']==arrays['original_selected_head'],'head and coefficient basis differ',work)
    need(meta['original_protocol']['design_activation_floor']==6,'threshold changed',work)
    mapping={'input':'input_npz','analytic':'analytic_npz','candidate_manifest':'original_manifest',
             'input_manifest':'input_manifest','protocol':'original_protocol','source_manifest':'original_source_manifest'}
    for field,key in mapping.items():
        need(meta['global_freeze']['parent'][field]==records[key]['sha256'],'global parent chain: '+field,work)
    layout={k:{'shape':v['shape'],'dtype':v['dtype']} for k,v in global_m['original_fields'].items()}
    basis={'analytic_archive':records['analytic_npz']['sha256'],
        'K_and_gauge':{k:arrays[k] for k in ('K','gamma0','gamma1','original_selected_head')},
        'fixed_coefficient_archive':records['coefficient_npz']['sha256'],'fixed_coefficient_arrays':global_m['coefficient_arrays']}
    mapping={'C':arrays['C'],'D':arrays['D'],'equation':'kappa_j >= 6 - C_ij - u*D_ij; kappa_j >= 0',
             'producer_protocol':records['original_protocol']['sha256']}
    return {'parent_sha256':parent,'field_layout_sha256':digest(layout),'basis_sha256':digest(basis),
        'constraint_mapping_sha256':digest(mapping),'threshold_sha256':digest({'exact_threshold':['6','1']}),
        'source_version_sha256':digest({k:records[k]['sha256'] for k in ('original_source_manifest','global_freeze','ledger_freeze')}),
        'storage_semantics_sha256':digest({'source':records['global_freeze']['sha256'],'head_rule':global_m['head_rule'],'ledger_does_not_construct_weights':True}),
        'strict_audit_sha256':records['strict_freeze']['sha256'],
        'u_semantics_sha256':digest({'domain':[['0','1'],['1','1']],'zero_is_envelope_boundary_only':True,'head_reciprocal_at_zero_not_evaluated':True}),
        'coefficient_semantics_sha256':digest({'input':'finite binary64 exact as_integer_ratio','alpha':'Fraction(6)-exact(C)','beta':'-exact(D)','zero_baseline':True})}


def bind(docs,ids,work):
    ledger,seal,forward=(docs[k] for k in ('ledger_public','ledger_seal','forward'))
    profile,context,freeze=(docs[k] for k in ('ledger_profile','ledger_context','ledger_freeze'))
    joint,witness,request,jfreeze=(docs[k] for k in ('joint_public','joint_witness','joint_request','joint_freeze'))
    need(ledger['schema']=='hepta.affine-ledger.readonly-result.v1' and ledger['status']=='passed','ledger not passed',work)
    need(ledger['all_exact_comparisons_passed'] is True and ledger['bound_bytes_unchanged'] is True,'ledger comparison/source incomplete',work)
    need(ledger['binding_errors_before']==ledger['binding_errors_after']=={} and ledger['bindings_before']==ledger['bindings_after'],'ledger pre/post identity failure',work)
    before=ledger['bindings_before'];need(len(before)==ledger['binding_key_count']==117,'ledger binding coverage',work)
    need(len(ledger['comparisons'])==11 and all(x['completed'] is True and x['equal'] is True for x in ledger['comparisons']),'ledger exact comparisons incomplete',work)
    need(all(ledger[k]==0 for k in ('actual_candidate_constructions','model_forwards','network_distributed_experiments','optimizer_calls','new_basis_or_gauge_computations')),'ledger scope',work)
    need(seal['schema']=='hepta.affine-ledger.readonly-seal.v1' and seal['status']=='passed','ledger seal',work)
    sealed={}
    for item in seal['files']:
        need(item['name'] not in sealed,'duplicate seal role',work);sealed[item['name']]=identity(item)
    for name,role in [('READONLY_LEDGER_PUBLIC.json','ledger_public'),('FORWARD_OUTPUT.private.json','forward')]:
        need(sealed[name]==identity(ids[role]),'sealed bytes differ: '+role,work)
    need(seal['freeze_sha256']==ledger['freeze_sha256']==ids['ledger_freeze']['sha256'],'ledger freeze identity',work)
    need(profile['schema']=='hepta.affine-ledger.readonly-input-profile.v1' and profile['dimensions']=={'constraints':42,'feature':768,'selected':764},'fixed dimensions',work)
    need(profile['metadata_keys']==list(META) and set(profile['records'])<=set(before),'metadata role roster',work)
    for key,rec in profile['records'].items():need(identity(rec)==before[key],'inherited source identity: '+key,work)
    for name in META:need(identity(ids[name])==identity(profile['records'][name]),'metadata snapshot identity: '+name,work)
    for name,role in [('CONTEXT_V1.json','ledger_context'),('INPUT_BINDINGS_V1.json','ledger_profile')]:
        need(identity(freeze['files'][name])==identity(ids[role])==before['adapter_source:'+name],'context/profile source binding',work)
    need(before['adapter_source_freeze']==identity(ids['ledger_freeze']),'source freeze snapshot',work)
    need(context['domain']==[['0','1'],['1','1']] and context['rows']==profile['rows'] and context['budget']==profile['budget'],'context domain/rows/budget',work)
    need(digest(context)==ledger['context_value_sha256']==profile['context_value_sha256']==freeze['context_value_sha256'],'old context identity',work)
    need(metadata_context({k:docs[k] for k in META},profile,work)==context['identities'],'basis and mapping semantic closure',work)
    calls=[x for x in ledger['cli_calls'] if x['name']=='FORWARD']
    need(len(calls)==1 and calls[0]['exit_code']==0 and all(calls[0][k] is True for k in ('successful_call','terminal_received','output_parse_completed')),'forward CLI terminal evidence',work)
    need(identity(calls[0]['output'])==identity(ids['forward']),'forward output receipt link',work)
    need(forward['schema']=='hepta.affine-ledger.cli-result.v1' and forward['status']=='completed' and all(x['status']=='completed' for x in forward['events']),'forward state incomplete',work)
    state=forward['state']
    need(state['schema']=='hepta.affine-ledger.state.v1' and state['context']==context and state['tombstones']==[] and len(state['additions'])==4,'full active ledger context',work)
    need(digest(state)==forward['final_state_sha256'] and len(state['visible'])==764,'final state digest/columns',work)
    need(joint['schema']=='hepta.joint-convex-readonly.public-result.v1' and joint['status']=='bounded_complete_ideal_kappa_family','prior joint success',work)
    need(joint['audit_calls_attempted']==joint['audit_calls_completed']==1 and joint['source_request_bindings_unchanged'] is True,'joint completion/identity',work)
    need(identity(joint['private_witness'])==identity(ids['joint_witness']),'joint private witness link',work)
    need(joint['request_sha256']==witness['request_sha256']==ids['joint_request']['sha256'] and joint['freeze_sha256']==witness['execution_freeze_sha256']==ids['joint_freeze']['sha256'],'joint request/freeze chain',work)
    need(identity(jfreeze['request'])==identity(ids['joint_request']),'joint freeze request identity',work)
    audit=joint['file_audit'];need(audit['status']=='completed' and audit['completed'] is True and audit['post_binding_completed'] is True,'joint audit terminal',work)
    need(witness['file_audit_completed'] is True and witness['source_request_bindings_unchanged'] is True and witness['public_status']==joint['status'],'joint witness completion',work)
    entries={}
    for entry in audit['file_read_ledger']:
        alias=entry['alias'];need(alias not in entries and all(entry[k] is True for k in ('attempted','completed','identity_qualified')),'joint ledger incomplete/duplicate',work)
        entries[alias]={'bytes':entry['python_read_bytes'],'sha256':entry['sha256']}
    pre={k:v for k,v in entries.items() if not k.startswith('post:')}
    need(len(entries)==166 and len(pre)==83 and set(entries)==set(pre)|{'post:'+k for k in pre},'joint pre/post roster',work)
    for key,value in pre.items():need(entries['post:'+key]==value,'joint pre/post identity: '+key,work)
    artifacts={k:v['sha256'] for k,v in request['artifacts'].items()}
    need(set(artifacts)==ARTIFACTS and artifacts==witness['artifact_sha256']==audit['artifact_sha256'],'ten joint artifacts',work)
    for key,rec in request['artifacts'].items():
        if key!='input':need(pre[key]==identity(rec),'joint artifact ledger: '+key,work)
    need(request['dimensions']==profile['dimensions'],'joint/ledger dimensions',work)
    parent=context['identities']['parent_sha256']
    need(parent==audit['parent_id']==witness['parent_id']==docs['global_manifest']['parent_id'],'joint/ledger parent identity',work)
    for role,key in [('original','original_source_manifest'),('global','global_freeze'),('strict','strict_freeze')]:
        need(witness['source_freezes'][role]==profile['records'][key]['sha256']==pre[role+':freeze']['sha256'],'joint/ledger source freeze: '+role,work)
    role_map={'analytic':'analytic_npz','analytic_manifest':'original_manifest','coefficients':'coefficient_npz','candidate_manifest':'global_manifest','input':'input_npz','input_manifest':'input_manifest'}
    for role,key in role_map.items():need(identity(request['artifacts'][role])==identity(profile['records'][key]),'shared artifact: '+role,work)
    need(identity(ids['coefficients'])==identity(profile['records']['coefficient_npz']),'coefficient archive pin',work)
    need(audit['exact_geometry_trace']['completed'] is True and audit['exact_geometry_trace']['status']=='completed' and audit['exact_cross_gram_and_head_square_recomputed'] is True,'prior exact geometry incomplete',work)
    need(audit['physical_head_mapping_inherited_from_bound_construction_and_strict'] is True and audit['used_arrays_unchanged'] is True,'prior physical basis evidence',work)
    need(audit['joint_solver_trace']['completed'] is True and audit['joint_solver_trace']['status']=='completed','prior mathematical witness incomplete',work)
    need(type(witness['exact_gram']) is list and len(witness['exact_gram'])==3 and all(type(r) is list and len(r)==3 for r in witness['exact_gram']),'Gram record shape',work)
    G=tuple(tuple(exact(q,work) for q in row) for row in witness['exact_gram']);c=exact(witness['c'],work)
    need(c==exact(witness['solver_answer']['c'],work)==exact(audit['output']['c'],work) and c>0,'exact c agreement',work)
    arrays=docs['global_manifest']['coefficient_arrays'];w_record=arrays['w']
    need(w_record['dtype']=='float64' and w_record['shape']==[764] and set(arrays)=={'a0','a1','v','w','q0','q1'},'w/coeff member layout',work)
    ownership={'worker_'+str(i):list(range(191*i,191*(i+1))) for i in range(4)}
    context_payload={'schema':'hepta.point-actual.context.v1','ownership':ownership,'physical_rows':profile['rows'],
        'parent_id':parent,'ten_artifact_sha256':artifacts,'ledger_context_sha256':digest(context),
        'basis_sha256':context['identities']['basis_sha256'],'h_source':identity(ids['forward']),
        'visible_wire_sha256':digest(state['visible']),'final_ledger_state_sha256':forward['final_state_sha256'],
        'h_semantics':'max(0, full canonical affine lines) on [0,1]; u=0 is envelope-only',
        'gram_order':['a0','a1','v'],'gram_and_c_witness':identity(ids['joint_witness']),
        'w_archive':identity(ids['coefficients']),'w_member':w_record,'core_sha256':CORE_SHA}
    return {'gram':G,'c':c,'visible':state['visible'],'w_record':w_record,'coefficient_members':sorted(arrays),
            'ownership':ownership,'context_payload':context_payload,'context':digest(context_payload),
            'parent_id':parent,'artifact_sha256':artifacts,'old_source_bindings_verified':117,'joint_file_identities_verified':166}


def envelope_arithmetic(kind,x,y,work):
    inc(work,'envelope_arithmetic_attempted')
    need(work['envelope_arithmetic_attempted']<=200000,'envelope arithmetic cap',work)
    value=x+y if kind=='add' else x*y
    need(max(abs(value.numerator).bit_length(),value.denominator.bit_length())<=8192,'envelope arithmetic fraction cap',work)
    inc(work,'envelope_arithmetic_completed');return value


def envelope_columns(visible,work,expected_columns=764):
    need(type(expected_columns) is int and 1<=expected_columns<=768,'column count cap',work)
    need(type(visible) is list and len(visible)==expected_columns,'complete visible columns required',work)
    columns=[];total=0
    for parts in visible:
        inc(work,'columns_parsed_attempted')
        need(type(parts) is list and 1<=len(parts)<=8192,'segment list cap',work)
        total+=len(parts);need(total<=8192,'total affine line cap',work)
        prior_end=F(0);previous=None;lines=[]
        for part in parts:
            inc(work,'segments_parsed_attempted')
            need(type(part) is list and len(part)==4,'segment roster',work)
            lo,hi,alpha,beta=(wire_fraction(x,work) for x in part)
            need(lo==prior_end and lo<hi<=1,'segment coverage/order',work)
            lv=envelope_arithmetic('add',alpha,envelope_arithmetic('mul',beta,lo,work),work)
            rv=envelope_arithmetic('add',alpha,envelope_arithmetic('mul',beta,hi,work),work)
            need(lv>=0 and rv>=0,'nonnegative floor',work)
            if previous is not None:
                pa,pb=previous
                pv=envelope_arithmetic('add',pa,envelope_arithmetic('mul',pb,lo,work),work)
                need(pb<beta and pv==lv,'canonical convex continuity',work)
            lines.append((alpha,beta));previous=(alpha,beta);prior_end=hi
            inc(work,'segments_parsed_completed')
        need(prior_end==1,'full unit envelope domain',work);columns.append(tuple(lines))
        inc(work,'columns_parsed_completed')
    return tuple(columns)


def load_w(blob,member_record,roster,work):
    import numpy as np
    need(type(member_record['shape']) is list and len(member_record['shape'])==1,'w manifest shape',work)
    length=member_record['shape'][0]
    need(type(length) is int and 1<=length<=768,'w dimension cap',work)
    inc(work,'npz_load_attempted');values=None
    with np.load(io.BytesIO(blob),allow_pickle=False) as archive:
        inc(work,'npz_load_returned')
        need(len(archive.files)==len(set(archive.files)) and sorted(archive.files)==roster,'coefficient NPZ roster',work)
        inc(work,'w_decode_attempted');array=archive['w'];inc(work,'w_decode_completed')
        need(array.dtype==np.dtype('<f8') and array.shape==(length,) and array.flags.c_contiguous and np.isfinite(array).all(),'finite F64 w layout',work)
        record={'dtype':str(array.dtype),'shape':list(array.shape),'sha256':hashlib.sha256(array.tobytes(order='C')).hexdigest()}
        need(record==member_record,'w exact byte identity',work);array.setflags(write=False)
        values=[]
        for value in array:
            inc(work,'w_exact_promotions_attempted');values.append(F(*float(value).as_integer_ratio()));inc(work,'w_exact_promotions_completed')
        need(hashlib.sha256(array.tobytes(order='C')).hexdigest()==member_record['sha256'],'w unchanged after promotion',work)
    inc(work,'npz_load_completed');return tuple(values)

