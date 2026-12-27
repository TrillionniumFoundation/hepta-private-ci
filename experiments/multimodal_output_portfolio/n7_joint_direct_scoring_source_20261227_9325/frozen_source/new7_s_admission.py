"""Actual new G/R then original T admission; no inference replay."""
from pathlib import Path
from new7_s_common import *
from new7_artifacts import admit as admit_new
from n7_admission import target_install


def admit_generation_and_readback(inp,reg,state,*,guard):
    guard()
    gen,gproof=admit_new(inp['generation'],'G',GR_SHA,reg)
    guard()
    readback,rproof=admit_new(inp['independent_readback'],'R',GR_SHA,reg)
    actual_r_input=parse(read(Path(inp['independent_readback']['root'])/'control/INPUT_BINDING.original.json',1<<20))
    if actual_r_input['generation']!=inp['generation']:
        raise ValueError('The successful independent R read exactly this complete G')
    c=gen['closure']
    if (gen['schema']!='ndu.new7.target-free-generation-return.v1'
            or gen['passed'] is not True or gen['closure_identity']!=digest(c)
            or c['registration_identity']!=digest(reg) or c['source_manifest_sha256']!=GR_SHA
            or c['bundles']!=280 or c['payloads']!=1120 or c['phases']!=21
            or c['named_calls']!=5271 or c['scientific_private_target_reads']!=0
            or c['training_reselection_DP_LP_VJP_FD']!=0
            or readback['schema']!='ndu.new7.independent-all-payload-readback.v1'
            or readback['passed'] is not True or readback['source_manifest_sha256']!=GR_SHA
            or readback['generation_closure_identity']!=gen['closure_identity']
            or readback['registration_identity']!=digest(reg)
            or readback['payloads_read_in_full']!=1120
            or readback['both_candidates_all7_complete'] is not True
            or readback['full_typed_parameters_state_policy_event_law_and_hard_bytes_read_back'] is not True
            or readback['new_model_codec_native_target_calls']!=0):
        raise ValueError('Complete target-free candidate G and independent full R')
    derived,conversion=derived_cohort_binding(reg,gen)
    for i,e in enumerate(EPISODES):
        if set(c['predictions'][e])!=set(scoring.CANDIDATES) or set(readback['rows'][e])!=set(scoring.CANDIDATES):
            raise ValueError('Both registered candidates for every row, no filtering')
        if c['inputs'][e]['alpha']!=reg['cohort_weights'][i]:
            raise ValueError('G used the unchanged registered context law')
        for name in scoring.CANDIDATES:
            item=c['predictions'][e][name];rb=readback['rows'][e][name]
            if (rb['passed'] is not True or rb['row_identity']!=item['row_identity']
                    or rb['payload_count']!={'joint':96,'direct':64}[name]
                    or rb['full_policy_and_event_words_equal'] is not True
                    or rb['new_model_codec_target_calls']!=0):
                raise ValueError('Every actual candidate output and its independent R')
    guard()
    freeze,admitted,old_gproof,old_rproof=gr.context(reg)
    public=admitted['binding']
    observations=tuple(b['observation_identity'] for b in derived)
    if (tuple(old_gproof['observation_identities'])!=observations
            or tuple(old_rproof['observation_identities'])!=observations
            or public['rows']!=reg['public_rows']):
        raise ValueError('New candidates use exactly the original seven target commitments')
    scope_state=state['generation_and_original_dependencies']
    scope={'source_sha':gr.DEP_SHA,'executor_sha':gr.DEP_EXECUTOR,
        'source_files':scope_state['dependency'],
        'executor_files':scope_state['dependency_executor']}
    original_g=parse(external(reg['original_N7_G_binding'],1<<20))
    original_r=parse(external(reg['original_N7_R_binding'],1<<20))
    proof={'schema':'ndu.new7.S.complete-prior-G-R-admission.v1',
        'new_generation':gproof,'new_independent_readback':rproof,
        'new_generation_closure_identity':gen['closure_identity'],
        'registered_candidate_identity':digest(reg),
        'original_G':old_gproof,'original_R':old_rproof,
        'cohort_conversion':conversion,'all_new7_G_R_verified_before_target_admission':True,
        'target_source_reads':0,'new_generation_calls':0}
    return {'gen':gen,'readback':readback,'freeze':freeze,'public':public,
        'original_generation_binding':original_g,'original_readback_binding':original_r,
        'original_readback_admission':old_rproof,'source_scope':scope,
        'derived_cohort_binding':derived,'proof':proof}


def admit_original_T(binding,admitted):
    """Invoked only by the separately authorized S normal after actual T."""
    release,proof,full=target_install(binding,admitted['freeze'],
        admitted['original_generation_binding'],admitted['original_readback_binding'],
        admitted['original_readback_admission'],admitted['public'],**admitted['source_scope'])
    if tuple(proof['observation_identities'])!=tuple(
            x['observation_identity'] for x in admitted['derived_cohort_binding']):
        raise ValueError('The installed targets share the complete new7 context law')
    return release,proof,full


def prepare_native(control):
    """Full original executable read, fresh single-link copy; no compilation."""
    import os
    raw=read(gr.DEPENDENCY/'vendor_b2/bindings/NATIVE_ORIGIN.json',65536,
        {'bytes':832,'sha256':'d9836b3cd5a7246d9dd6ff57fda7e0b82c341756145a8136efef531294a89ba2'})
    origin=parse(raw);binding=origin['binding']
    if (origin['binary_bytes']!=593656
            or binding['binary_sha256']!='45713b4fdfe2fdb8d786a70ab63fb60b18548be93d9fa88633789fcb79bb9972'
            or binding['build_source_manifest_sha256']!='59a99523ad80dbe2b91271d73a80015d03085206b388800ed32bd77dc1d56551'
            or binding['base_native_commit']!='b066437990dae3b4950ac2711bcf3f7ac8f54d08'
            or binding['profile']!='ndu.native-c0.numeric.v1'):
        raise ValueError('Same already-built native numerical contract')
    write(Path(control)/'NATIVE_ORIGIN.original.json',raw)
    binary=read(binding['binary_path'],16<<20,
        {'bytes':origin['binary_bytes'],'sha256':binding['binary_sha256']})
    path=Path(control)/'ndu-finite-law-numeric'
    pin=write(path,binary);os.chmod(path,0o700)
    if record(path,16<<20)!=pin:
        raise ValueError('Complete create-only single-link executable copy')
    copied=dict(binding,binary_path=str(path))
    save(Path(control)/'NATIVE_BINDING.json',copied)
    proof={'source_path':binding['binary_path'],'source_and_copy':pin,'copy_path':str(path),
        'binding':copied,'new_compile_runs':0,'copy_is_not_a_native_session':True}
    save(Path(control)/'NATIVE_COPY_RETURN.json',proof)
    return copied,proof


def validate_publication(pub,inp,*,sha,commit,reg):
    required={'schema','stage','source_manifest_sha256','generation_source_manifest_sha256',
        'registration_identity','generation','independent_readback','target_release'}
    if (type(inp) is not dict or set(inp)!=required
            or inp['schema']!='ndu.new7.S.stage-input.v1' or inp['stage']!='S'
            or inp['source_manifest_sha256']!=sha
            or inp['generation_source_manifest_sha256']!=GR_SHA
            or inp['registration_identity']!=digest(reg)):
        raise ValueError('Exact finite scoring input and frozen candidate lineage')
    if (type(commit) is not str or len(commit)!=40
            or any(c not in '0123456789abcdef' for c in commit)
            or pub['schema']!='ndu.new7.S.source-publication.v1' or pub['stage']!='S'
            or pub['commit']!=commit or pub['source_manifest_sha256']!=sha
            or pub['generation_source_manifest_sha256']!=GR_SHA
            or pub['registration_identity']!=digest(reg) or pub['authorize_once']!=SPEC['key']
            or pub['automatic_followup'] is not False or pub['automatic_adoption'] is not False
            or pub['full_source_independent_review_passed'] is not True
            or pub['actual_new_G_and_independent_R_verified'] is not True
            or pub['actual_original_T_verified'] is not True
            or pub['root_T_barrier_released'] is not True):
        raise ValueError('Reviewed exact S publication after actual G/R/T gates')
    qual=parse(external(pub['source_only_qualification'],1<<20))
    if (qual['schema']!='ndu.new7.S.source-only-qualification.v1'
            or qual['passed'] is not True or qual['source_manifest_sha256']!=sha
            or qual['new_target_or_public_data_reads']!=0 or qual['new_science_calls']!=0
            or qual['source_before_after_equal'] is not True):
        raise ValueError('Actual zero-science qualification of this exact source')
    review=external(pub['source_review'],1<<20)
    reviewed=parse(review)
    if (pub['source_review_source_manifest_sha256']!=sha or type(reviewed) is not dict
            or reviewed.get('passed') is not True or reviewed.get('source_manifest_sha256')!=sha
            or reviewed.get('canonical_string_to_int_binding_reviewed') is not True
            or type(reviewed.get('private_target_reads')) is not int or reviewed['private_target_reads']!=0
            or type(reviewed.get('science_calls')) is not int or reviewed['science_calls']!=0):
        raise ValueError('Independent passed JSON review of this exact source and canonical conversion')
    return qual,review
