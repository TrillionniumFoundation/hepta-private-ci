"""Whole original-word accounting; delegates actual a16 math to the separate frozen gate."""
import os
from pathlib import Path
import stat
import zipfile

from once_inputs import NEW_SHA,canonical,identity,need,parse,put,read
from actual_input_binding import INPUT_SHA,STAGES

RAW_CAP=160*1024**2
FILE_CAP=512

def inventory(root,byte_cap=RAW_CAP,file_cap=FILE_CAP,excluded=()):
    root = Path(root)
    need(root.resolve()==root and stat.S_ISDIR(root.lstat().st_mode),'Canonical inventory root')
    result,total,dirs = {},0,0
    def fail(error):
        raise error
    for parent,children,names in os.walk(root,followlinks=False,onerror=fail):
        parent = Path(parent);dirs += 1
        need(dirs<=file_cap and stat.S_ISDIR(parent.lstat().st_mode),'Bounded regular directories')
        for child in children:
            need(stat.S_ISDIR((parent/child).lstat().st_mode),'No symbolic or special directory')
        for name in names:
            path = parent/name
            relative = path.relative_to(root).as_posix()
            if relative in excluded:
                continue
            raw,_ = read(path,byte_cap)
            result[relative] = identity(raw);total += len(raw)
            need(len(result)<=file_cap and total<=byte_cap,'Complete inventory bound; no truncation')
    return dict(files=result,bytes=total,file_count=len(result))



def driver_snapshot(root):
    found=inventory(root,128*1024**2,192)
    files=found['files']
    need(len(files)==139 and 'FINALIZATION_FAILURE.private.json' not in files,
         'Complete fixed five-graph original namespace; no failure override')
    def document(name,cap):
        raw,_=read(Path(root)/name,cap)
        need(identity(raw)==files[name],'Current complete driver metadata')
        return parse(raw)
    terminal=document('TERMINAL.private.json',65536)
    content=document('RESULT.private.json',4*1024**2)
    listing=document('OUTPUT_MANIFEST.json',4*1024**2)
    need(terminal['schema']=='a16-proposal-portfolio-driver-terminal-v1'
         and terminal['passed'] is True and terminal['finalization_complete'] is True
         and terminal['source_manifest_sha256']==NEW_SHA
         and terminal['input_specification_sha256']==INPUT_SHA
         and terminal['requires_actual_successful_process_exit'] is True,
         'Complete actual terminal, not a pending result')
    for key,name in (('content_record','RESULT.private.json'),('output_manifest','OUTPUT_MANIFEST.json')):
        need(terminal[key]==dict(name=name,**files[name]),'Terminal binds original full content and manifest')
    rows=listing['files']
    need(listing['all_attempts_complete_and_unchanged'] is True
         and listing['all_existing_directory_files_hashed'] is True
         and listing['absent_write_attempts']==[]
         and set(rows)==set(files)-{'OUTPUT_MANIFEST.json','TERMINAL.private.json'},
         'Entire bounded output manifest, not a selected subset')
    for name,row in rows.items():
        need({k:row[k] for k in ('bytes','sha256')}==files[name]
             and row['write_status']=='complete'
             and row['write_attempt']==dict(intended=files[name],created=True,durability_confirmed=True),
             'Every original output word and durable write attempt')
    need(content['schema']=='a16-proposal-portfolio-driver-content-v1'
         and content['passed'] is False and content['finalization_pending'] is True
         and content['arithmetic_completed'] is True and content['failures']==[]
         and content['mode']=='capability-train' and content['arm']=='phase_trainable'
         and content['source_manifest_sha256']==NEW_SHA
         and content['input_specification_sha256']==INPUT_SHA
         and content['expected_graphs']==5 and content['expected_solver_results']==10
         and content['source_and_inputs_fully_rechecked'] is True,'All fixed five actual graphs completed')
    progress=content['progress']
    need(progress['stage']=='complete' and progress['pending'] is None
         and all(progress[k]==v for k,v in dict(original_trees_preserved=40,typed_laws_preserved=40,
             fresh_posterior_graphs_built=5,solver_results_preserved=10,graphs_completed=5).items()),
         'Actual full schedule, no selected-candidate shortcut')
    need([g['prefix'] for g in content['graphs']]==['actual/'+s for s in STAGES]
         and all(g['counts']['source_trees']==8 and g['counts']['source_terminals']==584
                 and g['counts']['conditional_source_atoms']==648 and g['counts']['solver_requests']==2
                 for g in content['graphs']),'Ordered original stages and full finite-source topology')
    return dict(inventory=found,terminal=terminal,content=content,
                terminal_sha256=files['TERMINAL.private.json']['sha256'])

def verify_completed(root,snapshot,driver_stream,gate_stream,driver_state,gate_state):
    need(driver_state.get('actual_exit_code')==gate_state.get('actual_exit_code')==0
         and driver_state.get('leader_and_group_absent') is True
         and gate_state.get('leader_and_group_absent') is True
         and driver_state.get('timed_out') is False and gate_state.get('timed_out') is False,
         'Two actual separate successful original processes')
    driver_raw,_=read(driver_stream,1048576)
    gate_raw,_=read(gate_stream,4*1024**2)
    driver,gate=parse(driver_raw),parse(gate_raw)
    content=snapshot['content'];files=snapshot['inventory']['files']
    expected={k:content[k] for k in ('mode','arm','progress')}
    expected['passed']=True
    need(driver==expected,'Entire original driver stdout binds its complete retained content')
    need(gate['schema']=='a16-proposal-portfolio-complete-output-gate-v1'
         and gate['passed'] is True and gate['source_manifest_sha256']==NEW_SHA
         and gate['input_specification_sha256']==INPUT_SHA
         and gate['terminal_sha256']==snapshot['terminal_sha256']
         and type(gate['original_process_exit_code']) is int and gate['original_process_exit_code']==0
         and gate['complete_output_files']==139
         and gate['complete_output_bytes']==sum(v['bytes'] for v in files.values())
         and gate['graphs']==5 and gate['solver_requests']==10
         and len(gate['graph_checks'])==5
         and gate['original_full_a16_gate_rechecked'] is True
         and gate['independent_optimizer_or_original_science_reexecuted'] is False
         and gate['numeric_source_law_and_policy_arithmetic_rechecked'] is True,
         'Whole original independent-process gate output, with its exact scope')
    need(inventory(root,128*1024**2,192)['files']==files,
         'All current driver words unchanged after the independent gate')
    return dict(passed=True,complete_original_output_files=139,graphs=5,solver_requests=10,
        original_source_trees=40,source_leaves=2920,conditional_source_atoms=3240,
        actual_driver_process_exit_code=0,actual_gate_process_exit_code=0,
        driver_terminal_sha256=snapshot['terminal_sha256'],
        driver_stdout=identity(driver_raw),gate_stdout=identity(gate_raw),
        new_fixed_model_portfolio_arithmetic=True,original_ML_or_bank_reexecuted=False,
        independent_optimizer_reexecution=False,actor_table_deployed=False)
def archive_all(root):
    excluded=('ACTUAL_PORTFOLIO_ORIGINALS.private.zip','CONTROL_TERMINAL.json',
              'FINALIZATION_FAILURE.private.json','ARCHIVE_FAILURE.original.txt')
    current = inventory(root,excluded=excluded)
    raw = canonical(dict(schema='a16-actual-controller-original-files-v1',**current))
    item = put(root,'CONTROL_FILE_MANIFEST.json',raw)
    to_archive = dict(current['files'])
    to_archive['CONTROL_FILE_MANIFEST.json'] = {k:item[k] for k in ('bytes','sha256')}
    need(len(to_archive)<=FILE_CAP and sum(v['bytes'] for v in to_archive.values())<=RAW_CAP,
         'Final whole archive includes its manifest within the outer bound')
    path = root/'ACTUAL_PORTFOLIO_ORIGINALS.private.zip'
    with zipfile.ZipFile(path,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as archive:
        for name,expected in sorted(to_archive.items()):
            word,_ = read(root/name,RAW_CAP)
            need(identity(word)==expected,'Every complete original unchanged during packaging')
            archive.writestr(name,word)
    descriptor = os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)
    need(path.stat().st_size<=RAW_CAP,'Complete compressed outer artifact bound')
    with zipfile.ZipFile(path,'r') as archive:
        need(len(archive.namelist())==len(set(archive.namelist()))==len(to_archive)
             and set(archive.namelist())==set(to_archive) and archive.testzip() is None,
             'Complete original archive namespace and CRC')
        for name,expected in sorted(to_archive.items()):
            need(identity(archive.read(name))==expected,'Every complete original archived word')
    for name,expected in sorted(to_archive.items()):
        need(identity(read(root/name,RAW_CAP)[0])==expected,'All current raw originals remain identical after ZIP')
    final_inventory = inventory(root,excluded=excluded)
    need(final_inventory['files']==to_archive,
         'Entire final raw namespace equals the complete archived original set')
    return dict(archive=dict(name=path.name,**identity(read(path,RAW_CAP)[0])),
        manifest=item,files=len(to_archive),raw_bytes=sum(v['bytes'] for v in to_archive.values()),
        complete_CRC_and_every_member_SHA_checked=True,archive_fd_fsync_completed=True,
        entire_final_raw_namespace_reenumerated=True,
        input_directory_originals_retained=True,native_outer_process_logs_retained_separately=True)
