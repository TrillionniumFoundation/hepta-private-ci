"""Read-only independent static archive, normal and frozen-byte verification."""
import base64
import hashlib
import json
import os
from pathlib import Path
import zipfile

ROOT=Path(__file__).resolve().parent
SOURCE=Path('/workspace/scratch/29c21622cfa1/ndu_modal4_prospective_bridge_v2')
DEPENDENCY=Path('/workspace/scratch/29c21622cfa1/ndu_four_modal_actuator_v2r2_recovery')
REMOTE='/home/qian-qi/work/ndu-modal4-prospective-bridge-source-29c21622-20261226-v2'
JOB='1a2b72bfd99-d253-3d1d9'
SOURCE_SHA='9e46e4fb0b15e9150cf598ce8e18d146ac605640be5c581b4f5fb689ac55f268'
CHECKS=[]


def pin(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def check(name,value):
    CHECKS.append({'name':name,'passed':bool(value)})
    if not value:raise ValueError(name)
def raw(name):return (ROOT/name).read_bytes()
def js(name):return json.loads(raw(name))
def tool(name):
    value=js(name);check('tool_ok:'+name,value.get('isError',False) is False)
    items=[c['text'] for c in value['content'] if c['type']=='text']
    check('one_tool_text:'+name,len(items)==1)
    return json.loads(items[0])
def save(path,data):
    with path.open('xb') as stream:stream.write(data);stream.flush();os.fsync(stream.fileno())


def main():
    req=js('OPERATOR_REQUEST.original.json');start=tool('OPERATOR_START.tool.json')
    status=tool('OPERATOR_STATUS.tool.json');logs=tool('OPERATOR_LOGS.tool.json')
    check('unique_normal_job',start['job']['id']==status['job_id']==logs['job_id']==JOB)
    check('new_unique_normal_start',start['launch']['ok'] is True and start['reused'] is False)
    for name in ('host','executable','args','cwd','idempotency_key'):
        check('normal_request_match:'+name,start['job'][name]==req[name])
    check('normal_terminal',status['state']=='succeeded' and status['exit_code']==0)
    for name in ('output_complete','output_durable','terminal_publication_confirmed'):
        check('normal_complete:'+name,status[name] is True)
    for name in ('automatic_retry','timed_out','cancelled'):
        check('normal_not:'+name,status[name] is False)
    check('fixed_key',req['idempotency_key']=='ndu-modal4-prospective-bridge-sourceprep-first-29c21622-20261226-v2')
    check('fixed_resource_limits',req['timeout_seconds']==120 and req['memory_max_bytes']==512<<20 and req['cpu_quota_percent']==100 and req['nice']==15)
    streams={}
    for name,size in [('stdout',647),('stderr',0)]:
        s=logs[name];data=bytes.fromhex(s['bytes_hex'])
        check('normal_full_stream:'+name,s['offset']==0 and s['next_offset']==s['size']==len(data)==size and s['eof'] is True and s['text'].encode()==data)
        check('normal_durable_stream:'+name,status['log_bytes'][name]=={'seen':size,'stored':size} and status['log_synced'][name] is True and status['log_errors'][name] is None and status['log_truncated'][name] is False)
        save(ROOT/('normal_'+name+'.original'),data);streams[name]=pin(data)
    receipt=js('RECEIPT.original.json');wire=tool('RECEIPT.tool.json');receiptbytes=base64.b64decode(wire['data_base64'],validate=True)
    check('receipt_tool_original',receiptbytes==raw('RECEIPT.original.json') and pin(receiptbytes)['sha256']==wire['chunk_sha256'] and wire['eof'] is True)
    check('receipt_matches_normal_stdout',json.loads(bytes.fromhex(logs['stdout']['bytes_hex']))==receipt)
    check('receipt_success',receipt['passed'] is True and receipt['error'] is None and receipt['finalization_errors']==[] and receipt['scientific_calls']==0)
    archive=raw('STATIC.original.zip')
    check('whole_archive_identity',pin(archive)=={k:receipt['archive'][k] for k in ('bytes','sha256')})
    versions=[];offset=0
    for n in range(2):
        v=tool('transport/ARCHIVE_%03d.tool.json'%n);chunk=base64.b64decode(v['data_base64'],validate=True)
        check('chunk_sha:%d'%n,pin(chunk)['sha256']==v['chunk_sha256'])
        check('chunk_offset:%d'%n,v['offset']==offset and v['next_offset']==offset+len(chunk) and v['size']==len(archive))
        check('chunk_original:%d'%n,archive[offset:v['next_offset']]==chunk)
        versions.append(v['version']);offset=v['next_offset']
    check('all_chunks_same_version',len(set(versions))==1 and offset==len(archive) and v['eof'] is True)
    with zipfile.ZipFile(ROOT/'STATIC.original.zip') as z:
        names=z.namelist();check('archive_members_unique',len(names)==len(set(names))==receipt['archive']['members']==26)
        mfraw=z.read('source_preparation_v1/FILE_MANIFEST.json');mf=json.loads(mfraw)['files']
        expected=dict(mf,**{'source_preparation_v1/FILE_MANIFEST.json':pin(mfraw)})
        check('archive_exact_manifest',set(names)==set(expected))
        members={}
        for info in z.infolist():
            check('safe_member:'+info.filename,not info.is_dir() and not info.flag_bits&1 and not info.filename.startswith('/') and '..' not in Path(info.filename).parts)
            data=z.read(info.filename)
            check('member_SHA_CRC_EOF:'+info.filename,pin(data)==expected[info.filename] and info.file_size==len(data))
            members[info.filename]=data
    installed=js('INSTALL_MANIFEST.json')
    check('installed16',len(installed)==16)
    for name,expected in installed.items():
        check('installed_original:'+name,pin(members[name])==expected and members[name]==(SOURCE/name).read_bytes())
    smf=json.loads(members['SOURCE_MANIFEST.json'])['files']
    check('source_manifest_original',pin(members['SOURCE_MANIFEST.json'])['sha256']==SOURCE_SHA and len(smf)==12)
    for name,p in smf.items():check('source_member:'+name,pin(members[name])==p)
    before=json.loads(members['source_preparation_v1/SOURCE_BEFORE.json']);after=json.loads(members['source_preparation_v1/SOURCE_AFTER.json'])
    check('source_before_after',after['unchanged'] is True and before=={k:v for k,v in after.items() if k!='unchanged'})
    check('source_before_matches_manifest',before['source']==smf and before['all_installed_originals']==installed)
    deps=before['dependencies'];refs=json.loads(members['DEPENDENCY_REFERENCES.json'])
    for folder,name,key in [('source','SOURCE_MANIFEST.json','source'),('execution','EXECUTOR_MANIFEST.json','executor')]:
        m=(DEPENDENCY/folder/name).read_bytes();check('dependency_manifest:'+key,pin(m)==refs[key+'_manifest'])
        files=json.loads(m)['files'];check('dependency_full_map:'+key,files==deps[key+'_files']==refs[key+'_files'])
        for relative,p in files.items():check('dependency_source_identity:'+folder+'/'+relative,pin((DEPENDENCY/folder/relative).read_bytes())==p)
    ast_report=json.loads(members['source_preparation_v1/AST_COMPILE_ONLY.json'])
    check('exact7_AST',ast_report['count']==len(ast_report['files'])==7 and ast_report['candidate_imports']==ast_report['candidate_functions_called']==0)
    for row in ast_report['files']:
        check('remote_AST_record:'+row['name'],row['AST'] is True and row['compile_only'] is True and row['import_or_execute'] is False and pin(members[row['name']])=={k:row[k] for k in ('bytes','sha256')})
    check('actual_preparation_script',members['source_preparation_v1/PREPARE_SOURCE_ONLY.py']==raw('PREPARE_SOURCE_ONLY.py')==req['args'][3].encode())
    check('actual_stdin_transport',members['source_preparation_v1/INPUT.transport.original.json']==raw('INPUT.transport.original.json')==req['stdin'].encode())
    check('actual_plan',members['source_preparation_v1/PLAN.json']==raw('PLAN.json'))
    env=json.loads(members['source_preparation_v1/ENVIRONMENT_BEFORE.json']);check('actual_job_environment',env['normal_job_id']==JOB and env['candidate_imports']==env['scientific_calls']==0 and len(env['affinity'])==1)
    result=json.loads(members['source_preparation_v1/RESULT.json']);process=json.loads(members['source_preparation_v1/PROCESS.json'])
    check('result_success',result['passed'] is True and result['source_manifest_sha256']==SOURCE_SHA and result['source_members']==12 and result['python_AST_compile_only']==7)
    check('process_success',process['passed_before_archive'] is True and process['error'] is None and process['errors']==[])
    for k in ('candidate_imports','candidate_functions_called','checkpoint_export','seven_video_access','new_target_source_reads','old_source_output_mutations','Git_writes'):
        check('zero_operation:'+k,result[k]==0)
    check('no_science_authority',result['science_authorization'] is False and result['actual_B_export_pins_unfilled'] is True)
    readback=ROOT/'readback';readback.mkdir(exist_ok=False)
    paths={}
    for name,data in members.items():
        if name.startswith('source_preparation_v1/') and name.endswith('.json') and name!='source_preparation_v1/INPUT.transport.original.json':
            p=readback/Path(name).name;save(p,data);paths[name]={'path':str(p),**pin(data)}
    report={'schema':'repo-audit.modal4-prospective-sourceprep-independent-readback.v2','passed':True,'checks':len(CHECKS),
        'job_id':JOB,'normal_streams':streams,'remote_root':REMOTE,'source_manifest_sha256':SOURCE_SHA,
        'whole_static_archive':{'path':str(ROOT/'STATIC.original.zip'),**pin(archive),'members':26},
        'installed_originals':installed,'readback_paths':paths,'receipt':{'path':str(ROOT/'RECEIPT.original.json'),**pin(receiptbytes)},
        'new_scientific_or_target_calls':0,'items':CHECKS}
    data=(json.dumps(report,sort_keys=True,indent=2)+'\n').encode();save(ROOT/'INDEPENDENT_READBACK.json',data)
    print(json.dumps({'passed':True,'checks':len(CHECKS),'report':pin(data),'process_usage':{k:process[k] for k in ('work_seconds','user_cpu_seconds','system_cpu_seconds','max_rss_kib')}},sort_keys=True))


if __name__=='__main__':main()
