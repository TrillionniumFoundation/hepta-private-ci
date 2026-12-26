"""Metadata-only storage addendum; no model import, graph, or scientific launch."""
from pathlib import Path
import copy,hashlib,json

def pin(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def identity(path):return {'local_path':str(path.resolve()),**pin(path.read_bytes())}
def write(path,obj):
    with path.open('xb') as f:f.write(json.dumps(obj,sort_keys=True,indent=2).encode()+b'\n')

def main():
    here=Path(__file__).resolve().parent;original=here/'PROTOCOL.json';raw=original.read_bytes()
    assert pin(raw)['sha256']=='8dfc2f101e180eb71d4dd74ba598621f6183ded5576f6e1d010cfb82dde7cd9f'
    before=json.loads(raw);failure=json.loads((here/'PRELAUNCH_FAILURE_R1.json').read_bytes())
    assert failure['exit_code']==1 and failure['scientific_children_spawned']==0
    assert not Path(before['local_execution_identity']['run_root']).exists()
    run_root=Path('/tmp/e044-terminal48-storage-r2');assert not run_root.exists()
    key='e044-v7-terminal-development-local-storage-r2'
    argv=['/opt/codex/runtimes/codex-primary-runtime/dependencies/python/bin/python3',
          str(here/'run_local_diagnostic.py'),'--protocol',str(here/'PROTOCOL_STORAGE_R2.json'),
          '--authority',str(here/'AUTHORITY_STORAGE_R2.json')]
    addendum={'schema':'hepta-terminal48-storage-only-execution-addendum-r2',
        'original_protocol':identity(original),'original_publication_commit':'1072968eeecc3e8b850efd4ffe71e345740023f0',
        'original_prelaunch_failure':identity(here/'PRELAUNCH_FAILURE_R1.json'),
        'storage_preflight':identity(here/'STORAGE_PREFLIGHT_R2.json'),
        'human_addendum':identity(here/'STORAGE_ADDENDUM_R2.zh.md'),
        'prepare_source':identity(Path(__file__)),
        'original_science_dispatch':'none; known synchronous pre-root storage refusal',
        'request_key':key,'run_root':str(run_root),'driver_source_changes':0,'exact_argv':argv,
        'preserve_all_17_source_pins':True,'preserve_all_input_and_math_and_resource_caps':True,
        'storage_type':'tmpfs; explicitly non-durable until verified Library persistence',
        'prelaunch_intent':'workspace O_EXCL and fsync before the only dispatch, with exact argv and protocol/authority identities',
        'workspace_mirror_max_bytes':256<<10,
        'workspace_mirror_names':['START.json','PIPELINE_RESULT.json','*/COORDINATOR_RECEIPT.json'],
        'end_of_run':'retain all success/failure bytes, archive with member hashes and save Library immediately; require file ID before claiming durable delivery',
        'on_pre_archive_tmpfs_loss':'UNKNOWN and missing originals; never replay science',
        'original_r1_relaunch_allowed':False,'new_scientific_execution_started':False}
    ap=here/'STORAGE_ADDENDUM_R2.json';write(ap,addendum)
    after=copy.deepcopy(before);after['local_execution_identity']['request_key']=key
    after['local_execution_identity']['run_root']=str(run_root)
    after['storage_execution_addendum']=identity(ap)
    strip=copy.deepcopy(after);strip.pop('storage_execution_addendum')
    strip['local_execution_identity']=copy.deepcopy(before['local_execution_identity'])
    assert strip==before and after['sources']==before['sources'] and after['caps']==before['caps']
    pp=here/'PROTOCOL_STORAGE_R2.json';write(pp,after)
    names=['PRELAUNCH_FAILURE_R1.json','STORAGE_PREFLIGHT_R2.json','STORAGE_ADDENDUM_R2.zh.md',
           'prepare_storage_r2.py','STORAGE_ADDENDUM_R2.json','PROTOCOL_STORAGE_R2.json']
    prefix='research/wsp_continuation_20261226_e044/terminal_offset_development_v7/storage_r2/'
    report={'schema':'hepta-terminal48-storage-addendum-publication-map',
        'protocol':identity(pp),'files':[{'repository_path':prefix+n,**identity(here/n)} for n in names],
        'source_diff_count':0,'new_Actor_graph_fit':0,'old_run_root_exists':False,'new_run_root_exists':False}
    mp=here/'STORAGE_PUBLICATION_MAP_R2.json';write(mp,report)
    print(json.dumps({'protocol':identity(pp),'map':identity(mp),'files':len(names),'new_science':0}))

if __name__=='__main__':main()
