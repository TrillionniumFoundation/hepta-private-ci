"""Complete private output integrity gate; no model, codec or posterior replay."""
import argparse
import json
import os
from pathlib import Path
import stat

from posterior_driver_sources import (POSTERIOR_SHA,BINDING_SHA,CORE_SHA,READER_SHA,
    admit,bootstrap_io,digest,need,read_file,sha)

TRAIN=('train_initial','round_01/actual','round_02/actual','round_03/actual',
       'round_04/actual','eval_initial','eval_final')
PILOT=('pilot/train_actual',)


def verify_complete(root,source_sha,audit_sha,archive_sha,process_exit_code):
    need(type(process_exit_code) is int and process_exit_code==0,'Original process must have exited successfully')
    need(all(digest(v) for v in (source_sha,audit_sha,archive_sha)),'All external original identities are required')
    root=Path(root).absolute()
    need(root.resolve()==root and root.is_dir(),'Canonical retained output directory')
    need(not (root/'FINALIZATION_FAILURE.private.json').exists(),'Finalization failure overrides every success file')
    io,_bootstrap=bootstrap_io()
    source_words,source_ids,_paths,_manifests=admit(source_sha)
    def raw(name,cap=4*1024**2):
        need(type(name) is str and name.isascii() and not name.startswith('/') and '\\' not in name
             and all(p not in ('','.','..') for p in name.split('/')),'Safe retained output name')
        return read_file(root/name,cap)[0]
    def value(name,cap=4*1024**2):
        return io.parse(raw(name,cap),cap)
    def descriptor(item,name):
        need(type(item) is dict and set(item)=={'name','bytes','sha256'} and item['name']==name,
             'Exact named retained descriptor')
        body=raw(name,16*1024**2)
        need(type(item['bytes']) is int and item['bytes']==len(body) and item['sha256']==sha(body),
             'Retained descriptor agrees with actual original bytes')
        return body
    terminal=value('TERMINAL.private.json')
    need(terminal['schema']=='natural-posterior-driver-terminal-v1' and terminal['passed'] is True
         and terminal['finalization_complete'] is True
         and terminal['failure_override_must_be_absent']=='FINALIZATION_FAILURE.private.json'
         and terminal['all_current_files_in_manifest_except_manifest_and_this_terminal'] is True
         and terminal['private_originals_and_outputs'] is True,'Complete successful original terminal')
    result=io.parse(descriptor(terminal['content_record'],'RESULT.private.json'))
    manifest=io.parse(descriptor(terminal['output_manifest'],'OUTPUT_MANIFEST.json'))
    need(result['schema']=='natural-observable-posterior-original-driver-v1' and result['passed'] is False
         and result['conversion_passed'] is True and result['finalization_pending'] is True
         and result['failures']==[],'Content is pending until this separate complete terminal')
    identities={'driver_source_manifest_sha256':source_sha,'posterior_source_manifest_sha256':POSTERIOR_SHA,
        'binding_driver_source_manifest_sha256':BINDING_SHA,'frozen_core_source_manifest_sha256':CORE_SHA,
        'inherited_complete_reader_manifest_sha256':READER_SHA,'original_audit_sha256':audit_sha,
        'original_archive_sha256':archive_sha}
    need(all(result[key]==wanted for key,wanted in identities.items()),'Exact external source/audit/archive binding')
    need(all(result[key] is True for key in ('original_archive_unchanged','original_audit_unchanged',
        'all_source_identities_unchanged','observable_posterior_constructed','all_original_leaves_projected_exactly')),
        'All construction and final original identity checks completed')
    need(all(result[key] is False for key in ('science_or_ML_executed','natural_bank_read',
        'codec_interval_optimizer_reexecuted','production_Rust_consumer_executed','empirical_iid_samples_created',
        'numerical_Bellman_or_policy_optimization_executed','held_out_target_informed_model_is_deployed_control')),
        'No expanded scientific or deployment claim')
    need(manifest['schema']=='natural-model-law-driver-output-files-v2'
         and manifest['all_existing_directory_files_hashed'] is True
         and manifest['all_attempts_complete_and_unchanged'] is True
         and manifest['absent_write_attempts']==[],'Complete inherited create-only output inventory')
    actual={};directories=0
    def onerror(error):
        raise error
    for base,dirs,files in os.walk(root,followlinks=False,onerror=onerror):
        directories+=1;need(directories<=192,'Bounded complete output directories')
        for name in dirs:
            need(stat.S_ISDIR((Path(base)/name).lstat().st_mode),'No symlink output directory')
        for name in files:
            path=Path(base)/name;body,item=read_file(path,128*1024**2)
            actual[path.relative_to(root).as_posix()]={k:item[k] for k in ('bytes','sha256')}
            need(len(actual)<=192 and sum(v['bytes'] for v in actual.values())<=128*1024**2,'Complete actual output bound')
    expected=set(manifest['files'])|{'OUTPUT_MANIFEST.json','TERMINAL.private.json'}
    need(set(actual)==expected,'No hidden, untracked, missing or discarded output prefix')
    for name,item in manifest['files'].items():
        need(item['write_status']=='complete' and item['write_attempt']['durability_confirmed'] is True
             and actual[name]=={k:item[k] for k in ('bytes','sha256')}
             and item['write_attempt']['intended']==actual[name],'All retained files match confirmed write originals')
    need(manifest['actual_files']==len(manifest['files']) and manifest['actual_bytes']
         ==sum(actual[name]['bytes'] for name in manifest['files']),'Complete manifest counts and bytes')
    before=value('SOURCE_IDENTITIES_BEFORE.json');after=value('SOURCE_IDENTITIES_AFTER.json')
    need(before==after and set(before)==set(source_words),'Complete unchanged forty-file source closure')
    for name,word in source_words.items():
        need(raw('source/'+name,262144)==word and {k:before[name][k] for k in ('bytes','sha256')}
             ==dict(bytes=len(word),sha256=sha(word)),'Full frozen source snapshot matches the admitted closure')
    need(raw('bootstrap/law_driver_io.py',262144)==source_words['binding/law_driver_io.py']
         and raw('bootstrap/DRIVER_SOURCE_MANIFEST.json',65536)==source_words['binding/DRIVER_SOURCE_MANIFEST.json'],
         'Initial failure retainer is the exact frozen binding source')
    need(sha(raw('original/AUDIT_RESULT.private.json'))==audit_sha,'Preserved complete prior audit original')
    audit_before=value('INPUT_AUDIT_IDENTITY_BEFORE.json')
    need(audit_before==value('INPUT_AUDIT_IDENTITY_AFTER.json') and audit_before['sha256']==audit_sha,
         'Complete prior audit remains bound before and after')
    archive_after=value('INPUT_ARCHIVE_IDENTITY_AFTER.json')
    archive_before=value('INPUT_IDENTITIES_BEFORE.json')['archive']
    need(archive_after['sha256']==archive_before['sha256']==archive_sha
         and archive_after['bytes']==archive_before['bytes'] and archive_after['stat']==archive_before['stat']
         and archive_after['whole_sha256_rechecked'] is True,'Full input ZIP was rehashed unchanged by the original driver')
    mode=result['mode'];prefixes=PILOT if mode=='pilot' else TRAIN
    need(mode in ('pilot','train') and tuple(row['prefix'] for row in result['batches'])==prefixes,
         'All scheduled batches in original order')
    progress=result['progress']
    need(progress['stage']=='conversion-complete' and progress['pending'] is None
         and all(type(progress[k]) is int and progress[k]==v for k,v in
             {'batches_completed':len(prefixes),'original_trees_written':8*len(prefixes),
              'typed_laws_written':8*len(prefixes)}.items()),'Complete original conversion progress')
    for index,batch in enumerate(result['batches']):
        stem='batches/batch_%02d'%index
        need(value(stem+'/BINDING_AND_COVERAGE.private.json')==batch,'Complete retained batch binding')
        typed_file=io.parse(descriptor(batch['typed_laws'],stem+'/TYPED_LAWS.private.json'),16*1024**2)
        posterior=io.parse(descriptor(batch['posterior'],stem+'/POSTERIOR.private.json'),16*1024**2)['model']
        projection=io.parse(descriptor(batch['projection'],stem+'/FIXED_ACTOR_PROJECTION.private.json'),2*1024**2)
        need(typed_file['original_archive_sha256']==archive_sha and typed_file['original_audit_sha256']==audit_sha
             and typed_file['original_trees']==batch['original_trees'] and typed_file['batch_prefix']==batch['prefix'],
             'Typed laws bind the same complete input as public posteriors')
        laws=[item['source_and_typed_law'] for item in typed_file['source_laws']]
        need(len(laws)==8 and len(batch['original_trees'])==8 and laws==posterior['source_laws']
             and posterior['cohort']['source_bindings']==[law['source'] for law in laws],
             'All exact typed sources survive into the public posterior model')
        indices=range(8) if batch['prefix'].startswith('eval_') else range(8,16)
        for position,(law,context,original) in enumerate(zip(laws,indices,batch['original_trees'])):
            source=law['source'];name=stem+'/original_trees/tree_%02d.json'%position
            body=raw(name,131072)
            need(original['name']==name and original['bytes']==len(body) and original['sha256']==sha(body)
                 and bytes.fromhex(law['original_tree_bytes']['exact_bytes_hex'])==body,
                 'Each complete original tree is preserved without rewriting')
            need(source['original_archive_sha256']==archive_sha and source['original_audit_sha256']==audit_sha
                 and source['original_tree_sha256']==sha(body)
                 and type(source['context_index']) is int and source['context_index']==context
                 and source['generator_checkpoint_sha256']==batch['checkpoint']['descriptor']['sha256'],
                 'Original tree/context/checkpoint source is unchanged')
        need(projection['projection']==posterior['fixed_actor_projection']
             and projection['model_identity']==posterior['model_identity']==batch['model_identity']
             and projection['source_law_digests']==posterior['cohort']['law_digests']
             and len(projection['projection']['terminals'])==584 and projection['exact_mass_units']==8192,
             'One identical complete 584-leaf fixed-actor projection')
        need(batch['source_decision_occurrences']==72 and batch['source_conditional_atoms']==648
             and batch['original_terminal_leaves']==584 and batch['all_five_actions_retained'] is True,
             'Complete conditional and terminal source coverage')
    return dict(passed=True,mode=mode,arm=result['arm'],batches=len(prefixes),original_trees=8*len(prefixes),
        original_terminal_projections=584*len(prefixes),files=len(actual),bytes=sum(v['bytes'] for v in actual.values()),
        external_identities=identities,model_or_codec_or_posterior_reexecuted=False,
        scope='Output integrity and source binding; original process success is additionally required')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True);parser.add_argument('--source-manifest-sha256',required=True)
    parser.add_argument('--audit-sha256',required=True);parser.add_argument('--archive-sha256',required=True)
    parser.add_argument('--original-process-exit-code',type=int,required=True)
    args=parser.parse_args()
    print(json.dumps(verify_complete(args.output,args.source_manifest_sha256,args.audit_sha256,
        args.archive_sha256,args.original_process_exit_code),sort_keys=True))


if __name__=='__main__':
    main()
