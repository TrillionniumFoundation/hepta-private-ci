"""Source/input bytes only. Creates one inspectable plan; never dispatches it."""
from pathlib import Path
import ast,base64,hashlib,json,os

HERE=Path(__file__).resolve().parent
REMOTE='/home/qian-qi/.local/hepta-research-wsp601614-row-reduction-v97'
KEY='wsp601614-v97-saved-array-exact-row-reduction-once'
SOURCE_NAMES=('evidence_packets.py','independent_row_verify.py','reduction_common.py',
    'reduction_entry.py','reduction_owner.py','reduction_reference.py','saved_array_inputs.py')
INPUT_NAMES=('SAVED_GZIP_ARRAY_PAGES.packet','JOINT_ACTUAL_PROBLEM.original.json','ORIGINAL_INPUT_CONTEXT.json')

def encoded(x):return (json.dumps(x,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def write(name,b):
    p=HERE/'frozen'/name
    fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,'wb') as f:f.write(b);f.flush();os.fsync(f.fileno())
    assert p.read_bytes()==b
    return pin(b)

def main():
    sources={};source_bytes={};imports={}
    for name in SOURCE_NAMES:
        raw=(HERE/name).read_bytes();tree=ast.parse(raw,filename=name)
        assert 0<len(raw)<=65536
        sources[name]=pin(raw);source_bytes[name]=raw
        imports[name]=[ast.unparse(n) for n in ast.walk(tree) if isinstance(n,(ast.Import,ast.ImportFrom))]
    preparation=json.loads((HERE/'inputs/PREPARATION_RESULT.json').read_bytes())
    assert preparation['completed'] and preparation['F64_decodes']==0 and preparation['scientific_calls']==0
    inputs=[];input_bytes={}
    for name in INPUT_NAMES:
        raw=(HERE/'inputs'/name).read_bytes();identity=next(x for x in preparation['inputs'] if x['name']==name)
        assert pin(raw)=={k:identity[k] for k in ('bytes','sha256')}
        inputs.append(identity);input_bytes[name]=raw
    assert sum(x['bytes'] for x in inputs)==3967189
    profile={'schema':'after-only-exact-row-cpu-60-v97','CPU':[45,46],
        'AS':[1073741824,1073741824],'FSIZE':[4194304,4194304],
        'NOFILE':[64,64],'CORE':[0,0],'wall_seconds':60,'affinity_count':1,'minimum_nice':15}
    artifacts=['EVIDENCE_PART_%02d.bin'%i for i in range(28)]+['EVIDENCE_INDEX.json','RESULT.json',
        'host-input-attestation.json','host-process-resources.json']
    manifest={'schema':'after-only-exact-row-carrier-v97','execution_id':KEY,
        'source_root':REMOTE+'/source','input_root':REMOTE+'/inputs','execution_root':REMOTE+'/run',
        'sources':sources,'inputs':inputs,'profile':profile,'artifact_names':artifacts,
        'artifact_aggregate_bytes':33554432,'new_solver_calls':0,'new_model_calls':0,
        'interpreter':{'path':'/usr/bin/python3.14','bytes':7477160,
            'sha256':'52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41'},
        'original_archive':{'bytes':9603105,
            'sha256':'72778fd948d05d81345954d8428b1580b4b48bf56ba567bb639d63e1c62cdac8'},
        'original_problem':next(x for x in inputs if x['name']=='JOINT_ACTUAL_PROBLEM.original.json'),
        'scope':'saved binary64 exact fixed-tau row equivalence only, no solver/Actor/candidate',
        'cooperative_CPU_seconds':40,'cooperative_owner_wall_seconds':55,
        'small_result_reserve_CPU_seconds':44,'small_result_reserve_owner_wall_seconds':58}
    raw_manifest=encoded(manifest);identity=pin(raw_manifest)
    payloads={('source/'+name):raw for name,raw in source_bytes.items()}
    payloads['MANIFEST.json']=raw_manifest
    literal={name:{**pin(raw),'base64':base64.b64encode(raw).decode()} for name,raw in payloads.items()}
    stage="""import resource,signal
resource.setrlimit(resource.RLIMIT_CPU,(3,4))
resource.setrlimit(resource.RLIMIT_AS,(134217728,134217728))
resource.setrlimit(resource.RLIMIT_FSIZE,(1048576,1048576))
resource.setrlimit(resource.RLIMIT_NOFILE,(32,32))
signal.alarm(12)
import base64,hashlib,json,os,stat
from pathlib import Path
ROOT=Path(%r)
FILES=%r
def require(ok,message):
 if not ok:raise ValueError(message)
for parent in (Path('/home'),Path('/home/qian-qi'),Path('/home/qian-qi/.local')):
 require(parent.resolve(strict=True)==parent,'canonical stage ancestor')
 st=parent.stat();require(stat.S_ISDIR(st.st_mode) and not st.st_mode&0o022,'safe normal ancestor')
require(ROOT.parent.stat().st_uid==os.geteuid(),'owned normal parent')
decoded={}
for name,item in FILES.items():
 raw=base64.b64decode(item['base64'],validate=True)
 require(len(raw)==item['bytes']<=65536 and hashlib.sha256(raw).hexdigest()==item['sha256'],'frozen payload')
 decoded[name]=raw
ROOT.mkdir(mode=0o700,exist_ok=False)
for name in ('source','inputs'):(ROOT/name).mkdir(mode=0o700)
observed=[]
for name,raw in decoded.items():
 path=ROOT/name;fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
 with os.fdopen(fd,'wb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
 require(path.read_bytes()==raw,'full source readback')
 observed.append({'name':name,'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()})
fd=os.open(ROOT,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
os.fsync(fd);os.close(fd)
print(json.dumps({'created_only':str(ROOT),'files':observed,'input_files_not_uploaded':3,'solver_calls':0,'model_calls':0},sort_keys=True))
"""%(REMOTE,literal)
    stage_request={'host':'rog','executable':'/usr/bin/python3.14','args':['-I','-S','-B','-'],
        'stdin':stage,'cwd':'/home/qian-qi','timeout_seconds':30,'cpu_quota_percent':100,
        'memory_max_bytes':268435456,'nice':15,'idempotency_key':KEY+'-stage'}
    execution={'host':'rog','executable':manifest['interpreter']['path'],
        'args':['-I','-S','-B',REMOTE+'/source/reduction_owner.py',REMOTE+'/MANIFEST.json',identity['sha256']],
        'cwd':'/home/qian-qi','timeout_seconds':75,'cpu_quota_percent':100,
        'memory_max_bytes':1073741824,'nice':15,'idempotency_key':KEY+'-execute'}
    uploads=[]
    for number,name in enumerate(INPUT_NAMES):
        raw=input_bytes[name];upload_id=KEY+'-input-'+str(number)
        for offset in range(0,len(raw),262144):
            chunk=raw[offset:offset+262144]
            uploads.append({'tool':'binary_upload','request_without_data_base64':{
                'host':'rog','action':'chunk','path':REMOTE+'/inputs/'+name,'upload_id':upload_id,
                'expected_version':'absent','offset':offset},
                'data_base64_source':{'local_path':str(HERE/'inputs'/name),'offset':offset,**pin(chunk)}})
        uploads.append({'tool':'binary_upload','request':{'host':'rog','action':'commit',
            'path':REMOTE+'/inputs/'+name,'upload_id':upload_id,'expected_version':'absent',
            'size':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}})
    readbacks=[{'request':{'host':'rog','path':REMOTE+'/'+name},**pin(raw)} for name,raw in payloads.items()]
    readbacks += [{'request':{'host':'rog','path':REMOTE+'/inputs/'+name},**pin(raw)} for name,raw in input_bytes.items()]
    (HERE/'frozen').mkdir(mode=0o700,exist_ok=False)
    files={}
    for name,raw in [('MANIFEST.json',raw_manifest),('STAGE_SOURCE.py',stage.encode()),
        ('STAGE_REQUEST_FROZEN.json',encoded(stage_request)),('EXECUTION_REQUEST_FROZEN.json',encoded(execution)),
        ('TRANSPORT_PLAN.json',encoded({'uploads':uploads,'full_sha_readbacks':readbacks,
            'unknown_calls':'observe original identity; no replay','new_scientific_calls':0})),
        ('IMPORT_CLOSURE_AST.json',encoded({'sources':sources,'imports':imports,'syntax_only':True,
            'scientific_modules_executed':0,'input_arrays_decoded':0}))]:
        files[name]=write(name,raw)
    tracked=dict(sources)
    for name in ('freeze_execution.py','PROTOCOL_ZH.md','reduction_reference.diff','prepare_saved_byte_packet.py'):
        tracked[name]=pin((HERE/name).read_bytes())
    tracked['inputs/PREPARATION_RESULT.json']=pin((HERE/'inputs/PREPARATION_RESULT.json').read_bytes())
    freeze={'schema':'v97-source-only-execution-freeze','files':tracked,'frozen_controls':files,
        'inputs':inputs,'actual_execution_started':False,'solver_calls':0,'model_calls':0,
        'byte_preparation_already_complete_no_repeat':True}
    freeze_pin=write('SOURCE_FREEZE.json',encoded(freeze))
    print(json.dumps({'manifest':identity,'execution_request':files['EXECUTION_REQUEST_FROZEN.json'],
        'source_freeze':freeze_pin,'upload_requests':len(uploads),'full_sha_readbacks':len(readbacks),
        'scientific_calls':0},sort_keys=True))

if __name__=='__main__':main()
