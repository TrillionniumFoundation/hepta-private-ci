"""Create exact publication snapshots only; no candidate import or remote execution."""
from pathlib import Path
import ast, base64, gzip, hashlib, io, json, os, stat, warnings, zipfile

B = Path('/workspace/library-files/hepta_private_ci_29c21622_work')
O = Path(__file__).resolve().parent
V = 'experiments/multimodal_output_portfolio/continuation_actual_29c216_v51/'
CP = 'root_checkpoints/03_preference_and_execution/'
HEAD = '95e97db25a6b00ca74444da0ee01d5da1c8c63f5'
rows, refs, excluded, checks, source_checks = [], [], [], [], []
old_rows = json.loads((B/'repo_audit/v51_checkpoint02_candidate_v1/FINAL_CANDIDATE_ROWS.json').read_bytes())['files']
old_by_source = {x['source_path']: x for x in old_rows if x.get('source_path')}

def enc(x):
    return (json.dumps(x, ensure_ascii=False, sort_keys=True, indent=2) + '\n').encode()

def pin(raw):
    return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),
            'git_sha':hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()}

def chk(label, value):
    if value is not True: raise AssertionError(label)
    checks.append(label)

def token(s):
    return [s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns,s.st_mode]

def read(path):
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
    try:
        before=os.fstat(fd);chk('regular:'+str(path),stat.S_ISREG(before.st_mode))
        with os.fdopen(fd,'rb',closefd=False) as f: raw=f.read()
        after=os.fstat(fd)
    finally: os.close(fd)
    chk('stable_EOF:'+str(path),token(before)==token(after) and len(raw)==before.st_size)
    return raw,token(after)

def once(path,raw):
    path.parent.mkdir(parents=True,exist_ok=True)
    if path.exists(): chk('existing_snapshot_exact:'+str(path),path.read_bytes()==raw)
    else:
        with path.open('xb') as f: f.write(raw);f.flush();os.fsync(f.fileno())

def add(relative,raw,source=None,role='saved_original',source_stat=None):
    previous=old_by_source.get(str(source)) if source is not None else None
    if previous is not None and pin(raw)==previous['original']:
        refs.append({'requested_relative_path':relative,'source_path':str(source),
            'already_published_path':previous['publication_path'],'original':previous['original'],
            'stored':previous['stored'],'compression':previous['compression'],'base_head':HEAD,
            'reason':'Exact already-published checkpoint02 original; historical bytes retained.'})
        return
    original=O/'originals'/relative;once(original,raw)
    try: text=raw.decode('utf-8');text_ok='\0' not in text
    except UnicodeDecodeError: text,text_ok='',False
    lines=len(text.splitlines()) if text_ok else None
    compressed=text_ok and (lines>490 or len(raw)>65536)
    stored=gzip.compress(raw,compresslevel=9,mtime=0) if compressed else raw
    dest_relative=relative+'.gz' if compressed else relative
    dest=O/'publication_files'/dest_relative;once(dest,stored)
    chk('exact_roundtrip:'+relative,(gzip.decompress(stored) if compressed else stored)==raw)
    rows.append({'publication_path':V+dest_relative,'candidate_relative_path':dest_relative,
        'local_path':str(dest),'original_snapshot':str(original),'source_path':str(source) if source is not None else None,
        'source_stat':source_stat,'role':role,'original':pin(raw),'stored':pin(stored),'mode':'100644',
        'is_text':text_ok and not compressed,'original_text_lines':lines,
        'added_text_lines':lines if text_ok and not compressed else 0,
        'compression':'gzip_exact_roundtrip_mtime0' if compressed else None})

def file(source,relative,role='saved_original'):
    raw,st=read(source);add(relative,raw,source,role,st)

def selected(root_name,group,names):
    root=B/root_name
    for name in sorted(set(names)): file(root/name,CP+group+'/'+name)

def all_current(root_name,group,exclude):
    root=B/root_name
    for p in sorted(root.rglob('*')):
        if not p.is_file(): continue
        name=p.relative_to(root).as_posix();reason=exclude(name)
        if reason:
            raw,_=read(p);excluded.append({'source':str(p),**pin(raw),'reason':reason})
        else: file(p,CP+group+'/'+name)

def source_bundle(source_name,delivery_name,group,manifest_sha):
    source,delivery=B/source_name,B/delivery_name
    mf_raw,_=read(source/'SOURCE_MANIFEST.json');mf=json.loads(mf_raw)
    chk('frozen_MF:'+source_name,pin(mf_raw)['sha256']==manifest_sha)
    member={'SOURCE_MANIFEST.json':mf_raw};asts=[]
    for name,expected in sorted(mf['files'].items()):
        raw,_=read(source/name)
        chk('payload_SHA:'+source_name+'/'+name,{k:pin(raw)[k] for k in ('bytes','sha256')}==expected)
        member[name]=raw
        if name.endswith('.py'):
            with warnings.catch_warnings(record=True) as caught:
                warnings.simplefilter('always');tree=ast.parse(raw,filename=name);compile(tree,name,'exec')
            chk('AST_warning_free:'+source_name+'/'+name,len(caught)==0)
            asts.append({'path':name,**pin(raw)})
    archive,_=read(delivery/'SOURCE_ORIGINALS.zip')
    with zipfile.ZipFile(io.BytesIO(archive)) as z:
        infos=z.infolist()
        chk('ZIP_namespace:'+source_name,len(infos)==len(member) and {i.filename for i in infos}==set(member))
        for info in infos:
            with z.open(info) as f: raw=f.read(info.file_size+1);end=f.read(1)
            chk('ZIP_complete_CRC_EOF:'+source_name+'/'+info.filename,
                end==b'' and len(raw)==info.file_size and raw==member[info.filename])
    source_checks.append({'source':source_name,'manifest':pin(mf_raw),'archive':pin(archive),
        'payloads':len(member)-1,'members':len(member),'AST':asts,'functions_executed':0})
    for name,raw in sorted(member.items()):
        q=Path(name)
        readable=name.endswith('.py') and not name.startswith(('dependencies/','provenance/','historical/'))
        readable|=len(q.parts)==1 and q.suffix in ('.md','.json')
        readable|=name.startswith('templates/')
        if readable: file(source/name,CP+group+'/readable/'+name,'complete_frozen_readable_source')
    file(delivery/'SOURCE_ORIGINALS.zip',CP+group+'/SOURCE_ORIGINALS.zip','whole_frozen_source_archive')
    for q in sorted(delivery.iterdir()):
        if not q.is_file() or q.name in ('SOURCE_ORIGINALS.zip','SOURCE_MANIFEST.json','SOURCE_PACKET.json','IMMUTABLE_BLOBS.json'): continue
        if q.name.endswith(('.py','.md','.patch')) or 'NORMAL' in q.name or q.name in ('HANDOFF.json','FREEZE_VALIDATION.json'):
            file(q,CP+group+'/delivery/'+q.name,'frozen_delivery_original')

def peer(name,group):
    for p in sorted((B/'repo_audit'/name).iterdir()):
        if p.is_file() and p.suffix in ('.json','.md','.zip','.py'):file(p,CP+group+'/'+p.name,'independent_peer_original')

all_current('root_preference_two_cut_execution_v1','01_preference/actual',
    lambda n:'Redundant upload ACK; complete final input/normal retained.' if '_WRITE_' in n else None)
source_bundle('runtime_hia/state_preference_two_cut_outer_v1','runtime_hia/state_preference_two_cut_outer_v1_delivery',
    '01_preference/source','8826d74d632c047107f61909e1ca0b78a9c287e5fed0712a2a5dead893918673')
peer('state_preference_two_cut_outer_peer_v1','01_preference/source_peer')
peer('preference_two_cut_actual_review_v1','01_preference/actual_interpretation')

f_names='''ACTUAL_BINDING.original.json ACTUAL_INPUTS_READ.original.json ACTUAL_LOGS01.original.json
ACTUAL_NORMAL_REQUEST.original.json ACTUAL_START.original.json ACTUAL_STATUS01.original.json
ACTUAL_STATUS02.original.json ACTUAL_STATUS03.original.json CONTROL_LOGS01.original.json
CONTROL_NORMAL_REQUEST.actual.json CONTROL_RESULT.original.json CONTROL_RESULT_READ.original.json
CONTROL_START.original.json CONTROL_STATUS01.original.json FORWARD_INTENT.json INSTALL_LOGS01.original.json
INSTALL_NORMAL_REQUEST.original.json INSTALL_RESULT.original.json INSTALL_START.original.json
INSTALL_STATUS01.original.json MAKE_FORWARD_LOGS01.original.json MAKE_FORWARD_NORMAL_REQUEST.actual.json
MAKE_FORWARD_START.original.json MAKE_FORWARD_STATUS01.original.json METADATA_CONTROL_READ.original.json
OBSERVATION.original.json OBSERVE_LOGS01.original.json OBSERVE_NORMAL_REQUEST.actual.json
OBSERVE_RESULT_READ.original.json OBSERVE_START.original.json OBSERVE_STATUS01.original.json
PLACEMENT_SELECTION.actual.json RELATED_PIDS.actual.json RESULT.json ROOT_EXECUTION_ADMISSION.json
ROOT_INSTALL_ACTUAL_REVIEW.json ROOT_INSTALL_SOURCE_REVIEW.json ROOT_PLACEMENT_REVIEW.json'''.split()
selected('root_fresh_encoder_placement_v2_execution','02_F_placement/actual',f_names)
source_bundle('runtime_hia/live_encoder_forward_placement_v2','runtime_hia/live_encoder_forward_placement_v2_delivery',
    '02_F_placement/source','ee4d9633a5504408e843b47915bc0b73a009027d7decd21b66a068ca851923c5')
peer('live_encoder_forward_placement_v2_peer_v1','02_F_placement/peer')

j_names='''OBSERVE_CURRENT_ENVIRONMENT_R2.py prepare_observer_r2.py OBSERVER_R1_TO_R2.patch
ROOT_OBSERVER_R2_REVIEW.json ENVIRONMENT_R2_NORMAL_REQUEST.json ENVIRONMENT_R2_START.original.json
ENVIRONMENT_R2_STATUS_01.original.json ENVIRONMENT_R2_STATUS_02.original.json ENVIRONMENT_R2_STATUS03.original.json
ENVIRONMENT_R2_RESULT.original.json ENVIRONMENT_R2_RECORDS_READ.original.json ROOT_CONTINUATION_SCOPE.actual.json
ROOT_ACTUAL_LAUNCH_ADMISSION.json CURRENT_RESOURCES.actual.json OBSERVE_RESOURCES_BEFORE_ACTUAL.py
RESOURCE_NORMAL_REQUEST.json RESOURCE_START.original.json RESOURCE_STATUS01.original.json RESOURCE_LOGS01.original.json
ROOT_REVIEW.actual.json METADATA_NORMAL_REQUEST.json METADATA_START.original.json METADATA_STATUS01.original.json
METADATA_LOGS01.original.json METADATA_FILES_READ.original.json metadata_actual_decoded/NORMAL_REQUEST.json
metadata_actual_decoded/ROOT_REVIEW.json metadata_actual_decoded/ROOT_BINDING.json
ACTUAL_NORMAL_REQUEST.original.json ACTUAL_START.original.json ACTUAL_STATUS01.original.json'''.split()
j_names+=['ENVIRONMENT_R2_LOGS_%02d.original.json'%i for i in range(1,7)]+['ENVIRONMENT_R2_LOGS07.original.json']
j_names+=['environment_r2_records/%04d.json'%i for i in range(1,15)]
selected('root_iterative_J_data_execution_v1','03_iterative_J/current_and_start',j_names)
all_current('root_iterative_J_saved_reader_v1r1_execution','03_iterative_J/saved_reader_install',lambda n:None)
source_bundle('ndu_theory/ndu_iterative_J_saved_reader_v1r1','ndu_theory/ndu_iterative_J_saved_reader_v1r1_delivery',
    '03_iterative_J/saved_reader_source','7fee4124ee5f06a442522cd622e5b3a4d30409fa674b4fc795dbc7228f07c182')
peer('iterative_J_saved_reader_v1r1_peer_v1','03_iterative_J/saved_reader_peer')

selected('root_full94_execution_v1','04_original_FULL94',[
    'SCIENCE_START.original.json','finalized_originals/NORMAL_REQUEST.json','finalized_originals/ROOT_BINDING.json',
    'TERMINAL_FILES_INFO01.original.json','TERMINAL_PREFIX_READ.original.json',
    'terminal_decoded/FAILED_PREFIX.json','terminal_decoded/PROCESS.json'])
selected('root_cached_full94_execution_v1','04_original_FULL94',[
    'ORIGINAL_FULL94_STATUS13.original.json','ORIGINAL_FULL94_LOGS01.original.json'])

source_bundle('ndu_theory/joint_allocation_exact_v1','ndu_theory/joint_allocation_exact_v1_delivery',
    '05_exact_allocation/source','bb681ca6819e71fb28cc6064ae03a733222fc16c2dd41cd5cc5eaff0c15536a0')
peer('joint_allocation_exact_peer_v1','05_exact_allocation/peer')
selected('root_joint_allocation_exact_execution_v1','05_exact_allocation/actual',[
    'INSTALL_LOGS01.original.json','INSTALL_NORMAL_REQUEST.original.json','INSTALL_RESULT.original.json',
    'INSTALL_RESULT_READ.original.json','INSTALL_START.original.json','INSTALL_STATUS01.original.json',
    'ROOT_INSTALL_ACTUAL_REVIEW.json','ROOT_INSTALL_SOURCE_REVIEW.json','ROOT_EXECUTION_ADMISSION.json',
    'ACTUAL_NORMAL_REQUEST.original.json','ACTUAL_START.original.json'])

chk('unique_publication_paths',len({x['publication_path'] for x in rows})==len(rows))
once(O/'SNAPSHOT_ROWS_PHASE1.json',enc({'schema':'repo_audit.v51.checkpoint03.phase1.v1','base_head':HEAD,
    'publication_prefix':V+CP,'files':rows,'already_published_references':refs,'excluded':excluded,
    'source_archives':source_checks,'checks':checks,'candidate_frozen':False,
    'pending':'Only fixed QP terminal handoff; later non-QP outcomes excluded.'}))
print(json.dumps({'snapshotted_files':len(rows),'already_published_references':len(refs),
    'excluded':len(excluded),'metadata_checks':len(checks),'source_archives':len(source_checks),
    'stored_bytes':sum(x['stored']['bytes'] for x in rows),'frozen':False},sort_keys=True))
