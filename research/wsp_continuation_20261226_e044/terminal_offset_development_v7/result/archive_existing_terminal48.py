"""Package existing bytes only; no model/graph imports or scientific replay."""
from pathlib import Path
import hashlib,json,os,time,zipfile

def pin(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def main():
    start=time.process_time();here=Path(__file__).resolve().parent
    protocol_path=here/'PROTOCOL_STORAGE_R2.json';protocol=json.loads(protocol_path.read_bytes())
    root=Path(protocol['local_execution_identity']['run_root'])
    pipeline=json.loads((root/'PIPELINE_RESULT.json').read_bytes())
    assert pipeline['request_key']==protocol['local_execution_identity']['request_key']
    entries={};origins={}
    def add(name,path):
        raw=path.read_bytes();assert name not in entries;entries[name]=raw;origins[name]=str(path)
    for path in sorted(root.rglob('*')):
        if path.is_file():add('run/'+str(path.relative_to(root)),path)
    for name,row in protocol['sources'].items():
        path=Path(row['local_path']);raw=path.read_bytes()
        assert pin(raw)=={k:row[k] for k in ('bytes','sha256')}
        add('frozen_source/'+name,path)
    for name,row in protocol['inputs'].items():
        path=Path(row['local_path']);raw=path.read_bytes()
        assert pin(raw)=={k:row[k] for k in ('bytes','sha256')}
        add('private_inputs/'+name,path)
    names=['PROTOCOL.json','PROTOCOL_STORAGE_R2.json','PUBLICATION_MAP.json',
        'STORAGE_ADDENDUM_R2.json','STORAGE_ADDENDUM_R2.zh.md','STORAGE_PUBLICATION_MAP_R2.json',
        'prepare_storage_r2.py','PRELAUNCH_FAILURE_R1.json','STORAGE_PREFLIGHT_R2.json',
        'AUTHORITY.json','AUTHORITY_STORAGE_R2.json','LAUNCH_INTENT_STORAGE_R2.json',
        'LAUNCH_TOOL_STORAGE_R2.json','TERMINAL_TOOL_STORAGE_R2.json',
        'LOCAL_EXECUTION_PREFLIGHT.json','LOCAL_PREFLIGHT_FAILURE_001.json','EXISTING_RATIONAL_LENGTHS.json',
        'DEVELOPMENT_DIAGNOSTIC_DRAFT.zh.md','MECHANISM_DRAFT.zh.md','ROOT_THEORY_SECTIONS_1_4_REVIEW.json',
        'prepare_diagnostic_draft.py','DEVELOPMENT_DIAGNOSTIC_DRAFT.json','archive_existing_terminal48.py']
    for name in names:add('control/'+name,here/name)
    review=here.parent/'wsp_literature_review_r2'/'terminal48_static_review'
    if review.exists():
        for path in sorted(review.iterdir()):
            if path.is_file() and path.suffix in ('.json','.md'):add('independent_static_review/'+path.name,path)
    readme=('Terminal48 development diagnostic: existing 32 TRAIN + 16 selection publics only.\n'
        'All three fixed eta programs retained; no fit, new public draw, parameter edit, or production adoption.\n'
        'This is a decoder mechanism diagnostic, not a new generalization or market-profit experiment.\n'
        'The original r1 controller refused storage before any science; r2 uses its published storage-only addendum.\n'
        'The scientific sources, inputs, exact bridge, and resource caps are retained.\n'
        'run/ contains every existing output/log/control byte, including failures if any.\n'
        'private_inputs/ includes the fit-only E6 container, all old publics and baseline PMFs, and old compile/seal identities.\n'
        'frozen_source/ includes all 17 pinned files. Absolute protocol paths are original observed locations.\n'
        'Do not rerun original request keys; any future research execution needs a separate explicit protocol.\n'
        'Pipeline status: '+pipeline['status']+'\n')
    entries['README.txt']=readme.encode();origins['README.txt']='generated packaging description, no scientific recomputation'
    manifest={'schema':'hepta-terminal48-complete-existing-evidence-archive','request_key':pipeline['request_key'],
        'pipeline_status':pipeline['status'],'protocol':pin(protocol_path.read_bytes()),
        'members':{name:{**pin(raw),'original_path':origins[name]} for name,raw in sorted(entries.items())},
        'scientific_source_count':len(protocol['sources']),'private_input_count':len(protocol['inputs']),
        'new_Actor_graph_fit_during_packaging':0,'source_namespace':'run plus frozen source, exact old private inputs, control, static review'}
    entries['MANIFEST.json']=json.dumps(manifest,sort_keys=True,indent=2).encode()+b'\n'
    outdir=Path('/tmp/e044-terminal48-delivery');outdir.mkdir(mode=0o700,exist_ok=True)
    target=outdir/'Hepta_WSP_Terminal48_Development_20261226.private.zip'
    with zipfile.ZipFile(target,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for name,raw in sorted(entries.items()):
            info=zipfile.ZipInfo(name,date_time=(2026,12,26,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED
            info.external_attr=0o600<<16;z.writestr(info,raw)
    with zipfile.ZipFile(target) as z:
        assert set(z.namelist())==set(entries)
        for name,raw in entries.items():assert z.read(name)==raw
        assert json.loads(z.read('MANIFEST.json'))==manifest
    fd=os.open(target,os.O_RDONLY);os.fsync(fd);os.close(fd)
    receipt={'schema':'hepta-terminal48-archive-members-verified','archive':{'local_path':str(target),**pin(target.read_bytes())},
        'members_including_manifest':len(entries),'all_uncompressed_bytes':sum(map(len,entries.values())),
        'every_member_byte_equal':True,'manifest_entries':len(manifest['members']),
        'pipeline_status':pipeline['status'],'packaging_CPU_seconds':time.process_time()-start,
        'new_Actor_graph_fit':0,'Library_saved':False,'storage_scope':'tmpfs copy only until a successful Library receipt'}
    with (here/'ARCHIVE_VERIFIED_STORAGE_R2.json').open('xb') as f:
        f.write(json.dumps(receipt,sort_keys=True,indent=2).encode()+b'\n');f.flush();os.fsync(f.fileno())
    print(json.dumps(receipt))

if __name__=='__main__':main()
