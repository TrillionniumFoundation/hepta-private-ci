"""Dependent one-shot evaluation, only after A passes original comparisons and budget."""
from fractions import Fraction as F
from types import SimpleNamespace
import hashlib
import importlib
import io
import json
import struct
import time
import zipfile
from artifact_binding import ParentBundle,SidecarBinding,Pin,load_sidecar,one_gzip
from exact_words import Counts
from fkeep_core import f64
import exact_f32_round
import frozen_value_core
import joint_core
import joint_parent
import joint_quality177
import semantic_policy
import semantic_taps

def need(ok,msg):
    if not ok:raise ValueError(msg)

def pin(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}

def run(spec,input_reader,parent_sources,evidence,budget,count):
    cpu0,wall0=time.process_time(),time.monotonic()
    raw=b''.join(input_reader(x) for x in spec['input_parts'])
    need(pin(raw)==spec['compact_input'] and len(raw)<=8<<20,'fixed dependent B input')
    package=zipfile.ZipFile(io.BytesIO(raw));infos=package.infolist()
    need(len(infos)<=512 and len(set(package.namelist()))==len(infos)
         and sum(i.file_size for i in infos)<=24<<20,'finite complete B input members')
    manifest_raw=package.read('B_INPUT_MANIFEST.json')
    need(pin(manifest_raw)==spec['member_manifest'],'exact dependent manifest')
    manifest=json.loads(manifest_raw)
    need(set(package.namelist())==set(manifest['members'])|{'B_INPUT_MANIFEST.json'},'whole B member set')
    for i,(name,identity) in enumerate(manifest['members'].items()):
        budget('B_input_byte_binding',i)
        need(pin(package.read(name))==identity,'same retained original member '+name)
    actual=json.loads(package.read('ACTUAL_A_RESULT.json'))
    science=json.loads(package.read('ACTUAL_A_SCIENTIFIC_RESULT.json'))
    intent=json.loads(package.read('ACTUAL_A_INTENT.json'))
    index_raw=package.read('ACTUAL_A_INDEX.json')
    field=spec['A_resource_receipt_field']
    need(field in ('official_resource_receipt','configured_host_resource_receipt'),
         'one explicitly frozen normal execution origin')
    receipt=intent[field]
    need(actual['schema']==spec['A_result_schema'] and receipt['schema']==spec['A_resource_schema']
         and actual['completed'] is True and actual['key']==spec['A_key'] and actual['phase']=='A'
         and actual['index']==pin(index_raw) and actual['runtime_after_verified']
         and actual['process']==intent['process'] and intent['phase']=='A'
         and receipt['code_sha256']==spec['A_source']['sha256']
         and science['stored_endpoint_count']==science['quality_eligible_candidate_count']==1,
         'complete source-bound collected A result and its actual resource origin')
    seed_raw=package.read('JOINT_QUALITY_BINDING_SEED.json.gz')
    seed=json.loads(one_gzip(seed_raw,2<<20));transfer=json.loads(package.read('CANDIDATE_TO_B_BINDING.json'))
    def artifact(name):return {'name':name,**pin(package.read(name)),'complete':True}
    expected={'Q147_F32':artifact('QUALITY_Q147.f32le'),
              'candidate_parent':artifact('SOLE_JOINT_MODEL.json.gz'),
              'sidecar':artifact('SOLE_JOINT_SIDECAR.safetensors')}
    need(seed['schema']=='joint-Q147-eight-slot-unique-quality-seed-v94'
         and all(seed[k]==transfer[k]==v for k,v in expected.items())
         and transfer['quality_seed']==science['B_seed']==artifact('JOINT_QUALITY_BINDING_SEED.json.gz')
         and transfer['candidate_points']==1,'same sole retained endpoint and handoff')
    saved=science['scientific_result']
    need(all(saved[k] is True and seed[k] is True for k in
             ('actual_storage_passed','same_16_bound_passed','exact_saved_system_passed'))
         and saved['quality_B_eligible'] is True,'no quality invocation for a failed original contract point')
    need(seed['quality_role']==spec['quality_role']=='unique_joint_endpoint_on_exposed_177_only',
         'fixed exposed-set quality role')
    bundle=ParentBundle(package.read('SHARED_R3_MODEL.json.gz'),tuple(sorted(parent_sources.items())))
    model=package.read('SOLE_JOINT_MODEL.json.gz');raw_q=package.read('QUALITY_Q147.f32le')
    _,derivation=joint_parent.validate_derived(bundle,model,raw_q)
    need(derivation==seed['candidate_parent_derivation']==transfer['candidate_derivation'],
         'actual full protected body and Q147 words, not a supplied candidate SHA alone')
    binding=SidecarBinding(pin(model)['sha256'],bundle.source_sha256,joint_parent.PROGRAM)
    need(seed['sidecar_binding']==binding.metadata() and seed['original_R3']==pin(bundle.model_gzip),
         'separate actual R3 and derived-parent identities')
    actual_program=semantic_policy.verify_loaded_program(joint_parent.PROGRAM)
    side_raw=package.read('SOLE_JOINT_SIDECAR.safetensors')
    sidecar=load_sidecar(side_raw,Pin(len(side_raw),pin(side_raw)['sha256']),binding)
    params=package.read('ORIGINAL_PARAMETERS_686.f64le')
    need(seed['original_parameters']==artifact('ORIGINAL_PARAMETERS_686.f64le'),
         'same original P196 center and fixed B49 words')
    lo,hi,b49,p=joint_core.original_domain(params)
    q=tuple(f64(exact_f32_round.lift_f32_word_to_f64(w)) for w in joint_parent.qwords(raw_q))
    all_z=sidecar.coefficients();z=tuple(all_z[k] for k in joint_core.EDITABLE)
    B=sum(((a-b)*(a-b) for a,b in zip(b49,p[147:])),F(0))
    Q=sum(((a-b)*(a-b) for a,b in zip(q,p[:147])),F(0));Z=sum((x*x for x in z),F(0))
    need(all(a<=v<=b for a,v,b in zip(lo,q,hi)) and all(abs(x)<=1 for x in z)
         and B+Q+Z<=16 and str(B)==saved['fixed_B49_cost_squared']
         and str(Q)==saved['Q_P196_cost_squared'] and str(Z)==saved['sidecar_cost_squared']
         and str(B+Q+Z)==saved['zero_extended_total_square_cost'],'actual stored-point original complete budget')
    count['B_actual_stored_budget_square_terms']=204
    cases=json.loads(package.read('CASES_FROZEN.json'))['cases']
    need(cases==seed['cases'] and len(cases)==177 and sum(c['states'] for c in cases)==76984,
         'same complete exposed177 axis')
    rows=[];dots=[]
    for ordinal,item in enumerate(seed['row_pages']):
        budget('B_same_A_comparison_seed',ordinal)
        chunk=package.read(item['raw']['name'])
        need(artifact(item['raw']['name'])==item['raw'] and item['first']==len(rows)
             and 0<item['last']-item['first']<=256,'exact ordered candidate dot pages')
        values=json.loads(one_gzip(chunk,2<<20))
        need(len(values)==item['last']-item['first'],'complete exact handoff page')
        for value in values:
            need(value['index']==len(rows) and type(value['strict']) is bool
                 and value['family'] in ('old_original','new_root'),'same original comparison role')
            members=tuple(tuple(x) for x in value['members'])
            need(members and all(0<=o<177 and 0<=s<cases[o]['states'] for o,s in members),
                 'complete original world and state axes')
            rows.append(SimpleNamespace(index=value['index'],family=value['family'],
                identity=tuple(value['identity']),target=value['target'],opponent=value['opponent'],
                members=members,strict=value['strict']))
            dot=F(value['candidate_Q_dot_exact'])
            need(max(abs(dot.numerator).bit_length(),dot.denominator.bit_length())<=4096,'bounded exact saved candidate Aq')
            dots.append(dot)
    need(len(rows)==18251 and sum(len(r.members) for r in rows)==24122,'all original expanded comparisons')
    bound={'bound':SimpleNamespace(cases=tuple(cases)),'rows':tuple(rows),
        'world_archive':package.read('WORLDS177.zip'),
        'public_word_tables':{int(k):v for k,v in seed['public_word_tables'].items()}}
    candidate={'candidate':tuple(sidecar.words),'actual_storage_passed':True,
               'same_16_bound_passed':True,'candidate_Q_row_dots':tuple(dots)}
    reference={'Counts':Counts,'prepare_public':semantic_taps.prepare_public,
               'apply_residual':semantic_policy.apply_residual}
    evidence.json('B_ACTUAL_INPUT_BINDING.json',{'actual_A':pin(package.read('ACTUAL_A_RESULT.json')),
        'candidate_artifacts':expected,'actual_program':actual_program,'quality_role':spec['quality_role'],
        'original_R3':pin(bundle.model_gzip),'actual_candidate_derivation':derivation,
        'same_16_total_square_cost_exact':str(B+Q+Z),'new_LP_or_rounding_or_candidate_points':0,
        'actual_parent_forward_calls_declared':153968,'Fresh6_read':False})
    np=importlib.import_module('numpy')
    def candidate_factory():
        policy,receipt=joint_parent.build_actual_joint_reference(np,bundle,model,raw_q)
        need(receipt==derivation,'same unique candidate upon real model construction')
        return policy
    quality=joint_quality177.run(bound,candidate,lambda:semantic_policy.build_parent_reference(bundle),
        candidate_factory,sidecar,reference,frozen_value_core,evidence.raw,evidence.json,
        evidence.record,budget,count)
    final={'schema':'joint-Q147-eight-slot-B-v94','completed':True,
        'quality_role':spec['quality_role'],'A_exact_saved_system_passed':True,'quality':quality,'counts':count,
        'native_owner_or_production_approved':False,'full_mathematical_margin_equivalence_claimed':False,
        'all_network_F32_execution_claimed':False,'new_candidate_or_solver_calls':0,
        'cost':{'cpu_seconds':time.process_time()-cpu0,'wall_seconds':time.monotonic()-wall0}}
    evidence.json('B_SCIENTIFIC_RESULT.json',final);return final
