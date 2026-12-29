"""Read all seven saved operator outputs; no decoder, selector or model replay."""
from pathlib import Path
from fractions import Fraction
import math
from hashlib import sha256
from pp_io import read,parse,pin,relative
from pp_admission import admit_phase
from pp_contract import EPISODES,PARTICIPANTS,WEIGHTS,digest
from pp_windows import admit_public_plan


def saved_capture(root,entry):
    record=entry['record'];raw=read(relative(root,record['name']),8<<20,record);value=parse(raw)
    if (value['sequence']!=entry['sequence'] or value['name']!=entry['name']
            or set(value)!={'sequence','name','value'}):
        raise ValueError('Original capture sequence/name/whole graph')
    count=0
    def restore(v,depth=0):
        nonlocal count
        count+=1
        if count>1000000 or depth>128:raise ValueError('Bounded original typed graph')
        if v is None or type(v) in (bool,int,str):return v
        if type(v) is not dict:raise ValueError('Declared original Captures graph only')
        kind=v.get('type')
        if kind=='bytes' and set(v)=={'type','record'}:
            rec=v['record'];return read(relative(root,rec['name']),64<<20,rec)
        if kind=='float64' and set(v)=={'type','word'}:
            result=float.fromhex(v['word'])
            if not math.isfinite(result) or result.hex()!=v['word']:raise ValueError('Original F64 word')
            return result
        if kind=='nonfinite_float' and set(v)=={'type','word'}:
            return {'retained_nonfinite_float_word':v['word']}
        if kind=='Fraction' and set(v)=={'type','numerator','denominator'}:
            n,d=int(v['numerator']),int(v['denominator'])
            if d<=0 or max(abs(n).bit_length(),d.bit_length())>4096:raise ValueError('Bounded exact fraction')
            return Fraction(n,d)
        if kind in ('tuple','list') and set(v)=={'type','items'}:
            items=[restore(x,depth+1) for x in v['items']]
            return tuple(items) if kind=='tuple' else items
        if kind=='dict' and set(v)=={'type','items'}:
            if type(v['items']) is not dict:raise ValueError('Original string-key mapping')
            return {k:restore(x,depth+1) for k,x in v['items'].items()}
        raise ValueError('No unregistered reconstructed object')
    return restore(value['value'])


def verify_window(root,result,*,index,public,freeze_identity,output):
    root=Path(root)
    if (result['schema']!='ndu.modal4.prospective-window-result.v2' or result['complete'] is not True
            or result['ordinal']!=index or result['episode_id']!=EPISODES[index]
            or result['model_freeze_identity']!=freeze_identity
            or result['actual_media_windows_extracted']!=1
            or result['container_opens_attempted']!=2 or result['container_opens_returned']!=2
            or result['codec_decode_attempted']!=8 or result['codec_decode_returned']!=8
            or result['new_window_selector_calls']!=0 or result['new_encoder_calls']!=0
            or result['reselection'] is not False):
        raise ValueError('One complete fixed video/audio window and original eight codec returns')
    prefix=parse(read(root/'ACTUAL_PREFIX.json',8<<20));entries=prefix['capture_index']
    if (prefix['error'] is not None or prefix['extract_returned'] is not True
            or prefix['cache']!=result['cache'] or prefix['codec_decode_attempted']!=8
            or prefix['codec_decode_returned']!=8 or len(entries)>512):
        raise ValueError('Complete original private return prefix')
    captures={}
    for n,entry in enumerate(entries,1):
        if entry['sequence']!=n or entry['name'] in captures:raise ValueError('Unique consecutive typed captures')
        captures[entry['name']]=saved_capture(root,entry)
    selected=captures['fixed_private_selected_window'];complete=captures['complete_extract_return']
    if (type(complete) is not tuple or len(complete)!=3 or selected['id']!=EPISODES[index]
            or digest(selected)!=public['rows'][index]['private_selected_row_commitment']):
        raise ValueError('Full retained extraction belongs to the original selected private row')
    observed,targets,trace=complete
    if type(observed) is not list or type(targets) is not list or len(observed)!=4 or len(targets)!=4:
        raise ValueError('Original list/tuple types are preserved')
    for n,(mode,raw) in enumerate(zip(list(range(4))*2,targets+observed),1):
        request=captures['codec_decode_request_%02d'%n];returned=captures['codec_decode_return_%02d'%n]
        if request!={'mode':mode,'raw':raw} or returned[0] is not True:
            raise ValueError('Every actual original codec request/return is bound')
        label=('original_target_pack_return_' if n<=4 else 'original_observed_pack_return_')+str(mode)
        if captures[label]!=raw:raise ValueError('Pack/decode full original bytes differ')
    pm_pin=result['public_manifest'];private_pin=result['private_descriptor']
    manifest=parse(read(relative(root,pm_pin['name']),65536,pm_pin))
    private_raw=read(relative(root,private_pin['name']),131072,private_pin);private=parse(private_raw)
    if (manifest['schema']!='ndu.modal4.prospective-observed-window.v2'
            or manifest['ordinal']!=index or manifest['episode_id']!=EPISODES[index]
            or manifest['participant_id']!=PARTICIPANTS[index]
            or manifest['window_identity']!=public['rows'][index]['window_identity']
            or manifest['private_target_commitment']!=pin(private_raw)
            or manifest['annotations_or_target_paths_in_manifest'] is not False
            or len(manifest['inputs'])!=4 or len(private['targets'])!=4
            or digest(private['row'])!=digest(selected) or digest(private['trace'])!=digest(trace)):
        raise ValueError('Public-only projection and complete original private commitment')
    staged=[]
    for m,(obs,tgt) in enumerate(zip(observed,targets)):
        observed_pin=manifest['inputs'][m];target_pin=private['targets'][m]
        if (observed_pin['name']!='public/observed/%d.raw'%m
                or target_pin['name']!='private/targets/%d.raw'%m
                or read(relative(root,observed_pin['name']),65536,observed_pin)!=obs
                or read(relative(root,target_pin['name']),65536,target_pin)!=tgt):
            raise ValueError('All eight actual output files are the returned words')
        written=output.put('public/observed/%02d_%d.raw'%(index,m),obs)
        staged.append({'path':str(output.root/written['name']),**{k:written[k] for k in ('bytes','sha256')}})
    after=parse(read(root/'CODEC_AFTER.json',1<<20))
    if after['native']['all_bound_to_original_or_explicit_three'] is not True:
        raise ValueError('Actual codec native-after gate')
    return {'episode_id':EPISODES[index],'participant_id':PARTICIPANTS[index],
        'source_asset_identity':manifest['source_asset_identity'],'window_identity':manifest['window_identity'],
        'public_producer_identity':manifest['public_producer_identity'],'observed':staged,
        'private_descriptor_commitment':manifest['private_target_commitment'],
        'context_weight':str(WEIGHTS[index])}, {'all_typed_captures':len(entries),
        'codec_request_return_pairs':8,'observed_payloads':4,'target_payloads':4,
        'operator_retained_private_bytes_read':True,'new_model_decoder_target_source_calls':0}


def collect(binding,metadata,model_freeze,*,source_sha,output):
    if len(binding['windows'])!=7:raise ValueError('All seven independent original windows; no survivor selection')
    selection,selection_proof=admit_phase(binding['selection_job'],source_sha=source_sha,phase='select')
    heads,head_proof=admit_phase(binding['head_job'],source_sha=source_sha,phase='head')
    selroot=Path(binding['selection_job']['root']);record=selection['public_plan']
    public=admit_public_plan(parse(read(relative(selroot,record['name']),65536,record)),metadata,model_freeze)
    if heads['public_plan_identity']!=digest(public) or heads['model_freeze_identity']!=model_freeze['identity']:
        raise ValueError('Seven actual sources for the same checkpoint and selected windows')
    rows=[];proofs=[];checks=[]
    for i,item in enumerate(binding['windows']):
        output.check()
        result,proof=admit_phase(item,source_sha=source_sha,phase='window',ordinal=i)
        if result['source']!=heads['heads'][i]['source']:raise ValueError('Original pinned HEAD/range identity')
        row,check=verify_window(item['root'],result,index=i,public=public,
            freeze_identity=model_freeze['identity'],output=output)
        rows.append(row);proofs.append(proof);checks.append(check)
    manifest={'schema':'ndu.modal4.prospective-observed-seven.v2','model_freeze_identity':model_freeze['identity'],
        'window_producer_source_manifest_sha256':source_sha,'selection_identity':selection['selection_identity'],
        'episodes':EPISODES,'participants':PARTICIPANTS,'rows':rows,'observed_files':28,
        'new_encoder_products_present':False,'target_descriptor_body_or_paths_in_public_export':False,
        'weights':tuple(str(w) for w in WEIGHTS),'independent_participant_clusters':2,
        'whole_annotation_CSV_historical_access':True,'global_unseen_or_pretraining_claim':False}
    descriptor=output.json('public/OBSERVED_MANIFEST.json',manifest)
    gpu_rows=[{k:row[k] for k in ('episode_id','participant_id','source_asset_identity',
        'window_identity','public_producer_identity','observed')} for row in rows]
    for row in gpu_rows:
        row['observation_source_identity']=digest(tuple((v['bytes'],v['sha256']) for v in row['observed']))
    gpu=output.json('public/GPU_INPUT_MANIFEST.json',{
        'schema':'ndu.modal4.prospective-gpu-input-seven.v2','rows':gpu_rows,
        'model_freeze_identity':model_freeze['identity'],'source_public_manifest':descriptor,
        'observation_source_identity_is_payload_set_not_Memory_packet_identity':True,
        'private_descriptor_or_target_content_or_paths_present':False,'expected_encoder_pairs':28})
    return {'schema':'ndu.modal4.prospective-seven-window-readback.v2','passed':True,
        'model_freeze_identity':model_freeze['identity'],'public_manifest':descriptor,'gpu_input_manifest':gpu,
        'selection':selection_proof,'heads':head_proof,'windows':proofs,'checks':checks,
        'all7_original_windows_complete':True,'observed_files':28,'private_payloads_verified':28,
        'all_model_decode_score_native_calls':0,'operator_archive_integrity_reads_include_private_returns':True,
        'encoder_admission_and28_actual_F32_returns_still_required':True,
        'target_release_to_evaluation_not_authorized_by_this_report':True}
