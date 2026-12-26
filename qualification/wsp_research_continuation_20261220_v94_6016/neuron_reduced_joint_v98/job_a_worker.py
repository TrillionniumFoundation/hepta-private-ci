"""Stage A: one joint solver point, one F32 storage image, full original checks.
No actual Actor construction or forward call occurs in this stage.
"""
from pathlib import Path
import gzip
import hashlib
import json
import os
import struct
import time
import fkeep_inputs
import reduced_joint_core as joint_core
import joint_retention
import joint_parent
import exact_f32_round
from artifact_binding import ParentBundle,SidecarBinding,Pin,load_sidecar
from semantic_policy import verify_loaded_program

def need(ok,msg):
    if not ok:raise ValueError(msg)

def encoded(x):
    return (json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()

def raw_readback(path,raw):
    fd=os.open(str(path),os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600)
    try:
        at=0
        while at<len(raw):
            n=os.write(fd,raw[at:]);need(n>0,'complete new artifact');at+=n
        os.fsync(fd)
    finally:os.close(fd)
    fd=os.open(str(path),os.O_RDONLY|os.O_NOFOLLOW)
    try:
        chunks=[];left=len(raw)+1
        while left:
            block=os.read(fd,min(65536,left))
            if not block:break
            chunks.append(block);left-=len(block)
    finally:os.close(fd)
    got=b''.join(chunks);need(got==raw,'whole immutable artifact readback');return got

def run(np,linprog,spec,input_reader,parent_sources,owned_work,evidence,budget,count):
    cpu0,wall0=time.process_time(),time.monotonic()
    bound,pages=fkeep_inputs.load(spec,input_reader,budget,count,evidence.json)
    original_bundle=ParentBundle(bound['model_raw'],tuple(sorted(parent_sources.items())))
    program=verify_loaded_program(joint_parent.PROGRAM)
    result=joint_core.solve_and_validate(np,linprog,bound,pages,exact_f32_round,joint_retention,
        budget,count,evidence.json,evidence.raw,evidence.record,
        spec["reduced_problem"],input_reader)
    evidence.flush_all()
    endpoint=result.get('stored_endpoint');candidate=result.get('candidate');transfer=None
    if candidate is not None:
        need(result['quality_B_eligible'] and result['exact_saved_system_passed'],
             'no quality stage before all original saved comparisons, boxes and square16 pass')
        qwords,zwords=candidate;raw_q=struct.pack('<147I',*qwords)
        got_q=raw_readback(Path(owned_work)/'SOLE_Q147.f32le',raw_q)
        model=joint_parent.patch_exact_q(original_bundle,got_q)
        got_model=raw_readback(Path(owned_work)/'SOLE_JOINT_MODEL.json.gz',model)
        _,parent_receipt=joint_parent.validate_derived(original_bundle,got_model,got_q)
        qpin=evidence.raw('QUALITY_Q147.f32le',got_q)
        modelpin=evidence.raw('SOLE_JOINT_MODEL.json.gz',got_model)
        parameterpin=evidence.raw('ORIGINAL_PARAMETERS_686.f64le',bound['parameters_raw'])
        # Exact existing parent bytes complete B's handoff; no model is run here.
        evidence.raw('SHARED_R3_MODEL.json.gz',original_bundle.model_gzip)
        binding=SidecarBinding(hashlib.sha256(got_model).hexdigest(),original_bundle.source_sha256,joint_parent.PROGRAM)
        header=encoded({'__metadata__':binding.metadata(),'semantic.q12':
            {'dtype':'F32','shape':[2,5],'data_offsets':[0,40]}}).rstrip(b'\n')
        raw_sidecar=struct.pack('<Q',len(header))+header+struct.pack('<10I',*zwords)
        got_sidecar=raw_readback(Path(owned_work)/'SOLE_JOINT_SIDECAR.safetensors',raw_sidecar)
        sidecar=load_sidecar(got_sidecar,Pin(len(got_sidecar),hashlib.sha256(got_sidecar).hexdigest()),binding)
        need(tuple(sidecar.words)==zwords,'same sole endpoint sidecar bytes')
        sidepin=evidence.raw('SOLE_JOINT_SIDECAR.safetensors',got_sidecar)
        row_pages=[]
        for first in range(0,18251,256):
            budget('retain_unique_quality_seed',first);last=min(first+256,18251)
            values=[{'index':r.index,'family':r.family,'identity':list(r.identity),
                'target':r.target,'opponent':r.opponent,'members':[list(x) for x in r.members],
                'strict':r.strict,'candidate_Q_dot_exact':str(result['candidate_Q_row_dots'][r.index])}
                for r in result['rows'][first:last]]
            pin=evidence.raw('JOINT_QUALITY_ROW_%03d.json.gz'%(first//256),gzip.compress(encoded(values),mtime=0))
            row_pages.append({'first':first,'last':last,'raw':pin})
        seed={'schema':'joint-Q147-eight-slot-unique-quality-seed-v94',
            'Q147_F32':qpin,'candidate_parent':modelpin,'sidecar':sidepin,
            'original_parameters':parameterpin,
            'original_R3':joint_parent.pin(original_bundle.model_gzip),
            'candidate_parent_derivation':parent_receipt,'sidecar_binding':binding.metadata(),
            'reference_program':program,'cases':list(bound['bound'].cases),
            'public_word_tables':bound['public_word_tables'],'row_pages':row_pages,
            'actual_storage_passed':True,'same_16_bound_passed':True,'exact_saved_system_passed':True,
            'quality_role':'unique_joint_endpoint_on_exposed_177_only','source_models_actually_run_in_A':0,
            'producer_variant':'v98-original-retained-row-successor',
            'B_admission_rule':'raw exact comparisons + storage + original P196 square16',
            'guarded_fixed_tau_slice_passed':result['full_original_guarded_mapping']['stored_physical_point_passes_full_guarded_exact_slice'],
            'actual_B_calls_must_use_distinct_R3_and_candidate_parents':True,
            'no_external_unexposed_data':True,'no_reselection_repair_or_new_solver_in_B':True}
        transfer=evidence.raw('JOINT_QUALITY_BINDING_SEED.json.gz',gzip.compress(encoded(seed),mtime=0))
        evidence.json('CANDIDATE_TO_B_BINDING.json',{'Q147_F32':qpin,'candidate_parent':modelpin,
            'sidecar':sidepin,'quality_seed':transfer,'candidate_derivation':parent_receipt,
            'candidate_points':1,'B_scientific_execution_not_yet_run':True,'owner_or_production_admission':False})
    public={k:v for k,v in result.items() if k not in
            ('candidate','stored_endpoint','candidate_Q_row_dots','rows')}
    final={'schema':'joint-Q147-eight-slot-A-v98','completed':True,'scientific_result':public,'counts':count,
        'B_seed':transfer,'stored_endpoint_count':int(endpoint is not None),
        'quality_eligible_candidate_count':int(candidate is not None),'whole_original_R3_preserved':True,
        'F_round_grid_claimed':True,'all_network_F32_execution_claimed':False,'native_owner_qualified':False,
        'phase_A_model_or_DP_calls':0,'Fresh6_read':False,
        'cost':{'cpu_seconds':time.process_time()-cpu0,'wall_seconds':time.monotonic()-wall0}}
    evidence.json('A_SCIENTIFIC_RESULT.json',final);return final
