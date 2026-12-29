"""Source-only inheritance, reader-port and recovered-metadata documentation."""
import ast, base64, difflib, json, zipfile
from pathlib import Path
from build_recovered_metadata import ROOT,SOURCE,OUT,REMOTE,SHA,pin,can,save,put,desc
REPO=ROOT.parent/'hepta-private-ci/experiments/multimodal_output_portfolio'
OLD=REPO/'natural400_encoder_prefix_recovery_20261226/source_v2r4b'
GPU=REPO/'prospective_modal4_20261227/gpu_encoder_v3/source_v3'
def tool(v):
    if 'status' in v and 'value' in v:assert v['status']=='fulfilled';v=v['value']
    assert not v.get('isError',False)
    return v.get('structuredContent') or json.loads(v['content'][0]['text'])
def main():
    old_map={name:OLD/'vendor_encoder_v3'/name for name in ('MODEL_API.original.json','RUNTIME_LOCK.original.json',
        'fresh_model_admission.py','fresh_tensor_words.py','prior_encode_epic64.py','neural_media_codecs.py')}
    old_map.update({name:OLD/name for name in ('n4_retention.py','n4_return_pack.py','n4_return_reader.py','n4_fraction.py','erp_words.py')})
    old_map['gpu_io.py']=GPU/'science/gpu_io.py';inherited=[]
    for name,original in old_map.items():
        raw=original.read_bytes();assert raw==(SOURCE/name).read_bytes(),name
        save(OUT/'originals'/name,raw)
        inherited.append({'current_name':name,'original_path':str(original),'original_bytes_equal':True,**pin(raw)})
    original=OLD/'vendor_encoder_v3/fresh_encode_calls.py';old=original.read_bytes();new=(SOURCE/'cpu_encode_calls.py').read_bytes()
    save(OUT/'originals/fresh_encode_calls.py',old)
    save(OUT/'CPU_ENCODER_FINAL.patch',''.join(difflib.unified_diff(old.decode().splitlines(True),new.decode().splitlines(True),
        fromfile='published_CPU/fresh_encode_calls.py',tofile='CPU28/cpu_encode_calls.py')).encode())
    def method(raw,name):
        cls=next(x for x in ast.parse(raw).body if isinstance(x,ast.ClassDef) and x.name=='Encoder')
        return next(x for x in cls.body if isinstance(x,ast.FunctionDef) and x.name==name)
    class Cardinality(ast.NodeTransformer):
        def visit_Constant(self,n):
            if n.value==64:return ast.copy_location(ast.Constant(28),n)
            if n.value=='One fixed order of sixteen times four forwards':return ast.copy_location(ast.Constant('One fixed order of seven times four forwards'),n)
            return n
    assert ast.dump(Cardinality().visit(method(old,'one')),include_attributes=False)==ast.dump(method(new,'one'),include_attributes=False)
    for name in ('__init__','close'):assert ast.dump(method(old,name),include_attributes=False)==ast.dump(method(new,name),include_attributes=False)
    put('INHERITANCE.json',{'schema':'ndu.cpu28.source-inheritance.v1','source_manifest_sha256':SHA,'unchanged_members':inherited,
        'unchanged_count':12,'reference_checkout_head':'8b798d801ff6940c835df17d926acf1050a1a1dc',
        'original_CPU_success_commit':'201f25288362cef2a6ec49e26c77b6c68ea84289','original_CPU_normal':'1a2b4e3cb43-d253-36c8a',
        'original_encoder':desc(original),'current_encoder':desc(SOURCE/'cpu_encode_calls.py'),
        'one_AST_equal_after_exact_cardinality_normalization':True,'init_close_AST_equal':True,
        'changed_finish':'28 calls and tower totals, explicit returned/recorded/durable/retained convergence',
        'scientific_processor_forward_pooling_expressions_unchanged':True,'CPU_GPU_bitwise_equality_claimed':False})
    py=sorted(p for p in SOURCE.iterdir() if p.suffix=='.py');assert len(py)==22
    for p in py:ast.parse(p.read_bytes(),filename=str(p))
    put('STATIC_RESULT.json',{'schema':'ndu.cpu28.recovered-metadata-static.v1','passed':True,'source_manifest_sha256':SHA,
        'source_members':30,'Python_AST_only':22,'source_prepare_normal':'1a2b7ab4f1d-d253-3dea6',
        'exact_inherited_members':12,'new_model_or_forward':0,'candidate_execution':False})
    remote_read=tool(json.loads((ROOT/'actual_environment_v1/REMOTE_NORMAL_READBACK.tool.json').read_bytes()))
    expected=json.loads((ROOT/'actual_environment_v1/ENVIRONMENT_ACTUAL.remote.json').read_bytes())
    expected_map={r['path']:r for r in expected['normal'].values()}
    expected_map[REMOTE+'/ENVIRONMENT_ACTUAL_BINDING.json']=desc(ROOT/'actual_environment_v1/ENVIRONMENT_ACTUAL.remote.json')
    for row in remote_read['files']:
        raw=row['text'].encode();assert row['eof'] and pin(raw)=={k:expected_map[row['path']][k] for k in ('bytes','sha256')}
    assert len(remote_read['files'])==5
    chunks=json.loads((ROOT/'actual_environment_v1/REMOTE_LOCK_READBACK.tool_bundle.json').read_bytes());parts=[];offset=0
    for n,entry in enumerate(chunks):
        v=tool(entry['tool']);raw=base64.b64decode(v['data_base64'],validate=True)
        assert entry['chunk']==n and v['offset']==offset and pin(raw)['sha256']==v['chunk_sha256']
        assert v['version']=='2050:20388332:454845:1798378675654112209:1798378675661358597'
        offset+=len(raw);assert v['next_offset']==offset and v['size']==454845
        parts.append(raw)
    assert v['eof'] and b''.join(parts)==(ROOT/'actual_environment_v1/ENCODER_LOCK.original.json').read_bytes()
    put('REMOTE_METADATA_READBACK.json',{'schema':'ndu.cpu28.remote-lock-readback.v1','passed':True,'normal_and_binding_originals':5,
        'lock_complete_chunks':7,'actual_encoder_lock':desc(ROOT/'actual_environment_v1/ENCODER_LOCK.original.json'),
        'remote_lock_path':REMOTE+'/ENCODER_LOCK.original.json','source_and_environment_actual_output_unchanged':True,
        'new_normal_jobs':0,'new_encoder_calls':0})
    mf=json.loads((SOURCE/'SOURCE_MANIFEST.json').read_bytes());files={**mf['files'],'SOURCE_MANIFEST.json':pin((SOURCE/'SOURCE_MANIFEST.json').read_bytes())}
    put('N7_CPU_PORT.json',{'schema':'ndu.modal4.cpu28.n7-port.v1','backend':'desktop-cpu-f32','source_root':str(SOURCE),
        'source_manifest_sha256':SHA,'all_members':files,'reader':'admit_encoder.py:admit_encoder(binding, output_root)',
        'reader_root_rule':'Copy all thirty original members to a dedicated flat source directory. Bind its absolute path; no extra source namespace files.',
        'reader_runtime_dependencies':'Python stdlib and NumPy; no Torch or Transformers model import',
        'input_binding_schema':'ndu.modal4.cpu-encoder-consumer-binding.v1','return_schema':'ndu.modal4.cpu-encoder-admission.v1',
        'encoder_lock_schema':'ndu.modal4.cpu-encoder-lock.v1',
        'actual_encoder_lock':desc(ROOT/'actual_environment_v1/ENCODER_LOCK.original.json'),
        'actual_environment_binding':desc(ROOT/'actual_environment_v1/ENVIRONMENT_ACTUAL.remote.json'),
        'actual_environment_normal':'1a2b7ae7508-d253-3df0a','actual_metadata_only':True,
        'preselection_rule':'Preserve original lock bytes; its preparation_plan_identity is permanently null. Plan includes complete lock SHA in one direction before any window selection.',
        'environment_relocation_rule':'Retain raw lock and all nine normal/environment originals. Validation copy may change only nine path fields with a complete relocation record. validate_lock must reproduce the saved proof exactly.',
        'public_input_schema':'ndu.modal4.prospective-gpu-input-seven.v2','public_input_filename':'GPU_INPUT_MANIFEST.json',
        'legacy_public_name_scope':'Original observation ABI only, not execution device.',
        'return_fields':['schema','passed','backend','source_manifest_sha256','model_freeze_identity','preparation_plan_identity',
            'input_manifest','source_public_manifest','rows','normal','archives','readback','encoder_lock'],
        'row_fields':['episode_id','participant_id','source_asset_identity','window_identity','public_producer_identity','observation_source_identity','observed','embeddings'],
        'embedding_fields':['file','raw_f32_sha256','unit_f32_sha256','input_sha256','mode'],
        'modal_order':['text','image','audio','video'],'rows':7,'pairs':28,'pair_bytes':6144,
        'full_saved_return_admission':{'calls':84,'captures':203,'events':86,'frames':289,'forwards':28,
            'normal_originals':4,'full_archives':2,'all_typed_and_F32_bytes':True,'all_source_input_before_after':True,
            'all_returns_recorded_durable_converge':True,'prearchive_process_and_final_receipt_both_required':True},
        'N7_independent_obligations':['Verify original window producer source/normal/whole archive','Verify frozen lock and preselection plan',
            'Join every observed payload SHA and window identity','Keep target release under its own complete generated-output/readback gate'],
        'target_release_authorized':False,'actual_28_encoder_success':False,'cloud_ledger_changed':False})
    print(json.dumps({'passed':True,'N7_port':desc(OUT/'N7_CPU_PORT.json'),'inheritance':desc(OUT/'INHERITANCE.json'),
                     'remote_actual_lock':desc(ROOT/'actual_environment_v1/ENCODER_LOCK.original.json')},sort_keys=True))
if __name__=='__main__':main()
