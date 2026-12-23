"""New eval source/config/entry binding, without executing any producer source."""
import ast
import base64
import zlib

from eval_common import *


def config_check(value,reader_sha):
    keys={'schema','owning_task','mode','arm','cooperative_seconds','resource_profile',
        'resource_contract_sha256','input_manifest_sha256','private_input_files',
        'core_manifest_sha256','environment','source_manifest_sha256','protocol_sha256',
        'independent_reader_manifest_sha256'}
    need(type(value) is dict and set(value)==keys
         and value['schema']=='fixed-pair-eval-private600-execution-v1'
         and value['mode']==MODE and value['arm']=='phase_trainable'
         and type(value['owning_task']) is str and 0<len(value['owning_task'])<=256,
         'Exact new eval execution mode/config schema')
    exact_int(value['cooperative_seconds'],576,'Fixed cooperative budget')
    for key,expected in (
        ('resource_profile',PROFILE),('resource_contract_sha256',CONTRACT_SHA),
        ('core_manifest_sha256',CORE_SHA),('source_manifest_sha256',SOURCE_SHA),
        ('protocol_sha256',PROTOCOL_SHA),('independent_reader_manifest_sha256',reader_sha)):
        need(value[key]==expected,'Fixed execution pin: '+key)
    need(digest(value['input_manifest_sha256']) and digest(reader_sha),'Native/reader seals')
    env=value['environment']
    need(sha(canonical(env))==ENV_SHA and set(env)==
         {'python','packages','module_entry_identities','qualification'},'Exact actual qualified environment')
    rows=value['private_input_files']
    need(type(rows) is list and len(rows)==6,'Exactly six declared private inputs')
    for row in rows:
        descriptor(row)
        need(row['bytes']>0,'Nonempty input original')
    need(tuple(r['name'] for r in rows)==INPUT_NAMES
         and sum(r['bytes'] for r in rows)<=8388608,'Sorted unique actual input byte accounting')
    indexed={r['name']:{k:r[k] for k in ('bytes','sha256')} for r in rows}
    need(next(r for r in rows if r['name']=='natural-bank.zip')==BANK_INPUT
         and indexed['initial.f32le']==INITIAL and indexed['initial.layout.json']==LAYOUTS['initial']
         and indexed['head8.layout.json']==LAYOUTS['head8']
         and indexed['head8-head0-span.f32le']['bytes']==LENGTH
         and indexed['checkpoint-reconstruction.json']['bytes']<=16384,
         'Exact bank/full checkpoint/layout/span declarations')
    return value


def entry_envelope(raw,template,config,sources,bundle):
    def normalized(word):
        tree=ast.parse(word,filename='retained-entry.py')
        found={}
        for node in tree.body:
            if isinstance(node,ast.Assign) and len(node.targets)==1 and isinstance(node.targets[0],ast.Name):
                name=node.targets[0].id
                if name in ('BLOB','BLOB_SHA'):
                    need(name not in found and isinstance(node.value,ast.Constant)
                         and type(node.value.value) is str,'Literal unique embedded source fields')
                    found[name]=node.value.value
                    node.value=ast.Constant(value='')
        need(set(found)=={'BLOB','BLOB_SHA'},'Both exact embedded literals')
        return ast.dump(tree,include_attributes=False),found
    actual,words=normalized(raw)
    expected,_=normalized(template)
    need(actual==expected,'Entire entry AST matches frozen original scaffold; no extra statements')
    compressed=base64.b64decode(words['BLOB'],validate=True)
    need(base64.b64encode(compressed).decode()==words['BLOB']
         and digest(words['BLOB_SHA']) and sha(compressed)==words['BLOB_SHA'],'Exact compressed entry payload')
    decoder=zlib.decompressobj()
    expanded=decoder.decompress(compressed,524289)
    need(len(expanded)<=524288 and decoder.eof and not decoder.unused_data and not decoder.unconsumed_tail,
         'One complete bounded entry source envelope')
    payload=parse(expanded)
    need(set(payload)=={'schema','files','config'} and
         payload['schema']=='fixed-pair-eval-private600-source-payload-v1'
         and canonical(payload['config'])==canonical(config)
         and set(payload['files'])==set(sources),'Complete new eval source/config payload')
    for name,row in payload['files'].items():
        need(set(row)=={'bytes','sha256','text'} and type(row['text']) is str,'Exact embedded source row')
        original=bundle.read('evidence/source/'+name,262144)
        need(row['text'].encode('utf-8')==original and
             {k:row[k] for k in ('bytes','sha256')}==sources[name],'Embedded/retained source original equality')
    return dict(source_envelope_bytes=len(expanded),compressed_bytes=len(compressed),
                complete_entry_AST_and_embedded_bytes_bound=True,entry_executed_by_auditor=False)


def verify(bundle,config_raw,build_raw,reader_sha,entry_template):
    config,build=parse(config_raw),parse(build_raw)
    config_check(config,reader_sha)
    need(canonical(config)==config_raw,'Exact frozen canonical configuration bytes')
    need(build['schema']=='fixed-pair-eval-private600-source-build-v1'
         and build['config_sha256']==sha(config_raw)
         and build['private_input_manifest_sha256']==config['input_manifest_sha256']
         and build['independent_reader_manifest_sha256']==reader_sha
         and build['source_manifest_sha256']==SOURCE_SHA and build['protocol_sha256']==PROTOCOL_SHA
         and build['core_snapshot_sha256']==SNAPSHOT_SHA and build['core_manifest_sha256']==CORE_SHA,
         'External new build/config/source/reader seals')
    sources=build['sources']
    need(type(sources) is dict and len(sources)==35,'Complete35-source runtime closure')
    exact_int(build['source_files'],35,'Exact build source count')
    need(type(build['source_bytes']) is int and build['source_bytes']==sum(v['bytes'] for v in sources.values())
         <=524288,'Exact source byte accounting')
    for name,row in sources.items():
        need(type(row) is dict and set(row)=={'bytes','sha256'} and type(row['bytes']) is int
             and 0<row['bytes']<=262144 and digest(row['sha256']),'Bounded complete source row')
        need(identity(bundle.read('evidence/source/'+name,262144))==row,'All35 retained source originals')
    need(bundle.json('evidence/execution_binding.json',65536)==config
         and bundle.json('evidence/source_identities.json',65536)==sources,'Retained config/source identity map')
    manifest_raw=bundle.read('evidence/source/heldout/HELDOUT_SOURCE_MANIFEST.json',65536)
    need(sha(manifest_raw)==SOURCE_SHA,'Frozen entire new producer manifest')
    manifest=parse(manifest_raw)
    need(set(manifest)=={'schema','files','core_snapshot_sha256','core_manifest_sha256',
         'protocol_sha256','checkpoint_identities'}
         and manifest['schema']=='fixed-pair-eval-source-closure-v1'
         and manifest['core_snapshot_sha256']==SNAPSHOT_SHA and manifest['core_manifest_sha256']==CORE_SHA
         and manifest['protocol_sha256']==PROTOCOL_SHA and manifest['checkpoint_identities']==CHECKPOINTS,
         'Exact new source manifest authority')
    expected=dict(manifest['files'])
    expected['heldout/HELDOUT_SOURCE_MANIFEST.json']=identity(manifest_raw)
    need(sources==expected,'Exact new runtime namespace, no extra source')
    snap_raw=bundle.read('evidence/source/adapter/CORE_SOURCE_SNAPSHOT.json',65536)
    core_raw=bundle.read('evidence/source/core/SOURCE_MANIFEST.json',65536)
    need(sha(snap_raw)==SNAPSHOT_SHA and sha(core_raw)==CORE_SHA,'Original21-source closure unchanged')
    snapshot,core=parse(snap_raw),parse(core_raw)
    need(snapshot['files_count']==21 and type(snapshot['files_count']) is int
         and snapshot['bytes']==182756 and len(snapshot['files'])==21
         and core['files']==snapshot['files'] and core['schema']=='natural-phase-source-closure-v1'
         and core['environment']=={k:config['environment'][k] for k in ('python','packages')}
         and all(sources['core/'+n]==row for n,row in snapshot['files'].items()),
         'Complete original scientific source and environment composition')
    code=bundle.read('evidence/source/ENTRY.py',262144)
    need(identity(code)==build['entry'],'Externally frozen actual entry original')
    envelope=entry_envelope(code,entry_template,config,sources,bundle)
    exact_int(build['source_envelope_bytes'],envelope['source_envelope_bytes'],'Whole source envelope bytes')
    a=build['accounting']
    need(a['private_input_file_bytes']==sum(r['bytes'] for r in config['private_input_files'])
         and a['entry_source_bytes']==len(code) and a['embedded_configuration_bytes']==len(config_raw)
         and a['expanded_source_closure_bytes']==build['source_bytes']
         and a['source_envelope_bytes']==build['source_envelope_bytes']
         and a['source_file_count']==35,'Every directly observable accounting quantity')
    for name,limit in (('private_manifest_bytes',131072),('private_stored_bundle_header_bytes',2048),
                       ('private_stored_bundle_bytes',9437184)):
        need(type(a[name]) is int and 0<a[name]<=limit,'Native bounded accounting: '+name)
    expected_header=22+sum(76+2*len(n.encode()) for n in ('manifest.json',*INPUT_NAMES))
    need(a['private_stored_bundle_header_bytes']==expected_header
         and a['private_stored_bundle_bytes']==a['private_input_file_bytes']+
             a['private_manifest_bytes']+expected_header,'Exact original seekable native input ZIP header accounting')
    conservative=sum(a[k] for k in ('private_input_file_bytes','private_manifest_bytes',
        'private_stored_bundle_header_bytes','entry_source_bytes','embedded_configuration_bytes',
        'expanded_source_closure_bytes'))
    need(a['conservative_sum_excluding_duplicate_whole_input_zip']==conservative<=8388608
         and a['conservative_limit']==8388608 and a['conservative_headroom_bytes']==8388608-conservative
         and a['entry_already_contains_config_and_sources'] is True
         and a['conservative_sum_intentionally_double_counts_entry_components'] is True,
         'Separate native counters and explicitly conservative sum')
    need(build['mode']==MODE and build['arm']=='phase_trainable' and
         build['scientific_worker']=='heldout_worker.run'
         and build['original_actual_generator_source_unchanged'] is True
         and build['original_training_or_proposal_worker_run_called'] is False
         and build['environment_qualification']==config['environment']['qualification']
         and build['complete_checkpoint_bytes_reconstructed'] is True
         and all(build[k] is False for k in ('checkpoint_floats_decoded','bank_payload_semantics_read',
             'ML_imported','model_or_evaluation_executed','remote_write','process_request_created','execution_authorized')),
         'Source-only build scope and fixed eval worker')
    return config,dict(passed=True,source_files=35,source_bytes=build['source_bytes'],
        scientific_core_files=21,scientific_core_bytes=182756,entry_sha256=sha(code),
        config_sha256=sha(config_raw),build_sha256=sha(build_raw),entry_envelope=envelope,
        actual_instruction_stream_independently_observed=False,
        private_input_manifest_and_provider_input_zip_require_separate_native_gate=True)
