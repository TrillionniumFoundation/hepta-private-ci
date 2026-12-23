"""Synthetic complete-archive driver qualification; no natural outcomes or ML."""
import argparse
from copy import deepcopy
import json
import os
from pathlib import Path
import shutil
import sys
import time
import traceback
from types import SimpleNamespace
from unittest.mock import patch

import posterior_driver as driver
from posterior_driver_gate import verify_complete
from posterior_driver_sources import (ROOT,READER,BINDING,activate,admit,bootstrap_io,
    load_module,need,postcheck,read_file,sha)

HELPERS={'qualify_bundle.py':'689704926f60e243aa7f8669a76d59d73216d9f2be36c964b2f2297a00034d60',
    'qualify_bank_state.py':'c9822ec516f615b7bbbef9e43bd49813d1558dec3486f90524c25b4c566a3766',
    'qualify_codec_tree.py':'dfc6cce19345be9d8041cac270210daeee0910ebdeb3690e1435d90474473d2f'}


def write(path,raw):
    path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,'wb') as stream:
        need(stream.write(raw)==len(raw),'Complete synthetic original write')
        stream.flush();os.fsync(stream.fileno())


def rejected(function):
    try:
        function()
    except (ValueError,OSError):
        return
    raise AssertionError('Malformed synthetic driver interface must be rejected')


def changed(args,output,**kwargs):
    return SimpleNamespace(**{**vars(args),**kwargs,'output':output})


def checks(root,rows,core_root,closure,words,modules):
    io=modules['io']
    def passed(name):
        rows.append(dict(case=name,passed=True))
    for name in ('audit_codec','audit_tree','audit_state','audit_bank'):
        load_module(name,READER/(name+'.py'),words['reader/'+name+'.py'])
    helper_raw={}
    for name in ('qualify_codec_tree.py','qualify_bank_state.py','qualify_bundle.py'):
        raw,_item=read_file(READER/name)
        need(sha(raw)==HELPERS[name],'Exact preserved stdlib synthetic fixture helper')
        helper_raw[name]=raw;write(root/'fixture_sources'/name,raw)
        load_module(name[:-3],READER/name,raw)
    fixture_module=load_module('qualify_law_driver',BINDING/'qualify_law_driver.py',words['binding/qualify_law_driver.py'])
    core_identity=id(modules['source'].typed)
    train,audit,files=fixture_module.fixture(root,'train',core_root)
    train=changed(train,root/'train_result',source_manifest_sha256=closure)
    result=driver.run(train)
    need(result['passed'] and result['progress']['typed_laws_written']==56,'All seven synthetic train batches')
    gate=verify_complete(train.output,closure,train.audit_sha256,train.archive_sha256,0)
    need(gate['batches']==7 and gate['original_terminal_projections']==4088,'Seven complete 584-leaf projections')
    need([b['selected_checkpoint_index'] for b in result['batches']]==[0,1,2,3,4,0,3],
         'The rejected fourth proposal is not the final retained checkpoint')
    for index,batch in enumerate(result['batches']):
        saved=io.parse((train.output/batch['typed_laws']['name']).read_bytes(),16*1024**2)
        for position,law in enumerate(saved['source_laws']):
            original=bytes.fromhex(law['source_and_typed_law']['original_tree_bytes']['exact_bytes_hex'])
            need(original==files[batch['prefix']+'/tree_%02d.json'%position],'Every original tree byte retained')
    write(root/'TRAIN_COMPLETE_GATE.json',io.canonical(gate))
    passed('all_seven_batches_56_original_trees_4088_leaf_projections_and_original_retained_model_chain')
    pilot,_pilot_audit,_pilot_files=fixture_module.fixture(root,'pilot',core_root)
    pilot=changed(pilot,root/'pilot_result',source_manifest_sha256=closure)
    pilot_result=driver.run(pilot)
    need(pilot_result['passed'] and pilot_result['progress']['typed_laws_written']==8
         and len(pilot_result['batches'])==1 and pilot_result['batches'][0]['prefix']=='pilot/train_actual',
         'Pilot remains exactly one original train batch')
    gate=verify_complete(pilot.output,closure,pilot.audit_sha256,pilot.archive_sha256,0)
    need(gate['original_terminal_projections']==584,'Complete pilot fixed-actor projection')
    write(root/'PILOT_COMPLETE_GATE.json',io.canonical(gate))
    passed('pilot_one_train_only_batch_one_checkpoint_and_same_original_typed_posterior_binding')
    for field in ('audit_sha256','archive_sha256','source_manifest_sha256'):
        output=root/('bad_'+field)
        failed=driver.run(changed(pilot,output,**{field:'0'*64}))
        need(not failed['passed'] and failed['progress']['typed_laws_written']==0
             and (output/'FAILURE_00_TRACEBACK.txt').exists() and (output/'OUTPUT_MANIFEST.json').exists(),
             'Wrong external identity rejects before semantic conversion and preserves its prefix')
        rejected(lambda output=output:verify_complete(output,closure,pilot.audit_sha256,pilot.archive_sha256,0))
    passed('all_three_external_pins_reject_before_conversion_with_complete_failed_prefixes')
    for name,mutate in (('checkpoint',lambda value:value['schedule']['checkpoints'][0].update(whole_sha256='0'*64)),
                        ('coverage',lambda value:value['schedule']['batches'].pop())):
        value=deepcopy(audit);mutate(value);raw=io.canonical(value)
        path=root/(name+'.synthetic.audit.json');write(path,raw)
        failed=driver.run(changed(train,root/('bad_'+name),audit=path,audit_sha256=sha(raw)))
        need(not failed['passed'] and failed['progress']['typed_laws_written']==0,
             'Incomplete batch coverage or wrong original checkpoint cannot be rebound')
    passed('missing_batch_and_substituted_checkpoint_reject_without_outcome_based_selection')
    original_write=io.PrivateOutput.write
    long_marker='SYNTHETIC_COMPLETE_POSTERIOR_FAILURE_'*700
    def interrupted(self,name,raw,cap=1048576):
        if name=='batches/batch_00/POSTERIOR.private.json':
            raise ExceptionGroup('synthetic conversion interruption',[ValueError(long_marker),RuntimeError('last child')])
        return original_write(self,name,raw,cap)
    output=root/'interrupted_conversion'
    with patch.object(io.PrivateOutput,'write',interrupted):
        failed=driver.run(changed(pilot,output))
    need(not failed['passed'] and failed['progress']['original_trees_written']==8
         and failed['progress']['typed_laws_written']==8 and failed['progress']['batches_completed']==0,
         'Exact completed raw-tree and typed-law prefix remains')
    trace=(output/'FAILURE_00_TRACEBACK.txt').read_text()
    need(long_marker in trace and 'last child' in trace and len(trace)>16384,'Full original exception group retained')
    need((output/'batches/batch_00/TYPED_LAWS.private.json').exists()
         and len(list((output/'batches/batch_00/original_trees').glob('tree_*.json')))==8,
         'No completed private original was pruned')
    rejected(lambda:verify_complete(output,closure,pilot.audit_sha256,pilot.archive_sha256,0))
    passed('complete_long_exception_group_and_eight_original_plus_typed_prefix_survive_conversion_failure')
    original_raw=pilot.audit.read_bytes();mutating=root/'mutable.synthetic.audit.json';write(mutating,original_raw)
    original_convert=driver.convert_batches
    def mutate_after(*args):
        value=original_convert(*args);mutating.write_bytes(original_raw+b'\n');return value
    with patch.object(driver,'convert_batches',mutate_after):
        failed=driver.run(changed(pilot,root/'changed_after',audit=mutating))
    need(not failed['passed'] and failed['progress']['typed_laws_written']==8
         and any(e['stage']=='final-original-audit' for e in failed['failures']),
         'Post-conversion input mutation must fail the complete terminal')
    need((root/'changed_after/original/AUDIT_RESULT.private.json').read_bytes()==original_raw,'Before mutation bytes retained')
    rejected(lambda:verify_complete(root/'changed_after',closure,pilot.audit_sha256,pilot.archive_sha256,0))
    passed('final_original_audit_mutation_rejects_after_preserving_full_before_bytes')
    original_json=io.PrivateOutput.json
    def terminal_failure(self,name,value,cap=1048576):
        item=original_json(self,name,value,cap)
        if name=='TERMINAL.private.json':
            raise OSError('synthetic error after complete terminal bytes were written')
        return item
    output=root/'terminal_failure'
    with patch.object(io.PrivateOutput,'json',terminal_failure):
        failed=driver.run(changed(pilot,output))
    need(not failed['passed'] and not failed['finalization_complete']
         and io.parse((output/'TERMINAL.private.json').read_bytes())['passed'] is True
         and (output/'FINALIZATION_FAILURE.private.json').exists(),'False override beats residual complete success bytes')
    rejected(lambda:verify_complete(output,closure,pilot.audit_sha256,pilot.archive_sha256,0))
    copied=root/'untracked_output';shutil.copytree(pilot.output,copied)
    write(copied/'untracked-prefix.bin',b'preserved synthetic extra')
    rejected(lambda:verify_complete(copied,closure,pilot.audit_sha256,pilot.archive_sha256,0))
    rejected(lambda:verify_complete(pilot.output,closure,pilot.audit_sha256,pilot.archive_sha256,1))
    rejected(lambda:driver.run(pilot))
    passed('full_terminal_gate_rejects_late_failure_untracked_prefix_bad_exit_and_existing_output')
    need(id(sys.modules['typed_law'])==core_identity and modules['constructor'].typed is modules['source'].typed,
         'The original posterior core type instance was never replaced')
    need(not any(name.split('.')[0] in {'torch','numpy','scipy','mpmath','transformers',
        'neural_media_model','neural_media_tree','neural_media_codecs','model_bridge','phase_initial'} for name in sys.modules),
        'No producer or ML implementation executed')
    for name,raw in helper_raw.items():
        need(read_file(READER/name)[0]==raw,'All synthetic fixture sources unchanged')
    passed('one_unchanged_posterior_owned_core_instance_and_stdlib_only_execution')


def inventory(root):
    files={}
    def onerror(error):
        raise error
    for base,dirs,names in os.walk(root,followlinks=False,onerror=onerror):
        for name in dirs:
            need(not (Path(base)/name).is_symlink(),'No symlink in complete synthetic evidence')
        for name in names:
            path=Path(base)/name;raw,item=read_file(path,128*1024**2)
            files[path.relative_to(root).as_posix()]={k:item[k] for k in ('bytes','sha256')}
            need(len(files)<=2048 and sum(v['bytes'] for v in files.values())<=512*1024**2,'Bounded complete qualification originals')
    return files


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True);parser.add_argument('--core-snapshot',type=Path,required=True)
    args=parser.parse_args();root=args.output.absolute()
    need(root.resolve()==root and not root.exists() and not root.is_relative_to(ROOT),'New private external qualification directory')
    root.mkdir(mode=0o700,parents=True);started=time.monotonic();rows=[]
    closure=sha(read_file(ROOT/'SOURCE_MANIFEST.json',65536)[0])
    words,identities,paths,_manifests=admit(closure)
    for name,raw in words.items():write(root/'source_snapshot'/name,raw)
    modules=activate(words);io=modules['io']
    result=dict(schema='natural-posterior-original-driver-synthetic-qualification-v1',passed=False,
        source_manifest_sha256=closure,checks=rows,real_natural_bank_or_outcomes_read=False,
        producer_or_ML_executed=False,original_audit_numeric_runtime_attestations_mocked=True,
        actual_full_Bundle_and_binding_and_posterior_and_output_gate_executed=True,
        new_scientific_training_or_quality_claimed=False)
    try:
        checks(root,rows,args.core_snapshot.absolute(),closure,words,modules)
        need(postcheck(paths,identities)==identities,'All qualification sources unchanged')
        result['passed']=True
    except BaseException as error:
        full=''.join(traceback.TracebackException.from_exception(error,capture_locals=False,
            max_group_width=sys.maxsize,max_group_depth=sys.maxsize).format())
        write(root/'QUALIFICATION_FAILURE_TRACEBACK.txt',full.encode());sys.stderr.write(full)
        result.update(error_type=type(error).__name__,error=str(error))
    listing=inventory(root);body=io.canonical(dict(schema='posterior-driver-complete-synthetic-originals-v1',files=listing))
    write(root/'FILE_MANIFEST.json',body)
    result.update(checks_completed=len(rows),wall_seconds=time.monotonic()-started,
        original_files=len(listing),original_bytes=sum(v['bytes'] for v in listing.values()),
        file_manifest=dict(bytes=len(body),sha256=sha(body)),requires_successful_process_exit=True)
    write(root/'QUALIFICATION.json',io.canonical(result))
    print(json.dumps({key:result[key] for key in ('passed','checks_completed','wall_seconds')},sort_keys=True))
    return 0 if result['passed'] else 1


if __name__=='__main__':
    raise SystemExit(main())
