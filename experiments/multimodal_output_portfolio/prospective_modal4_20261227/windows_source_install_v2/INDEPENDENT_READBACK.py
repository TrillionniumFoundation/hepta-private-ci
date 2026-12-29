"""Local-only complete original-byte verification of the one source-only job."""
from pathlib import Path
import base64
import hashlib
import json
import os
import stat
import zipfile
import zlib

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT.parent/'ndu_modal4_prospective_pipeline_v2'
REMOTE = '/home/qian-qi/HeptaRuntimeTasks/ndu-modal4-prospective-windows-29c21622-20261226-v2'
SM = 'afc89ebf1ae501a0c40b4511f447f6c080801fa7907629ef1c0c566e2a632003'
JOB = '1a2b741b1e4-d253-3d494'
CHECKS = []


def identity(data):
    return {'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()}


def need(condition, label):
    CHECKS.append({'check':label,'passed':bool(condition)})
    if not condition:
        raise ValueError(label)


def tool(path):
    obj=json.loads(Path(path).read_bytes())
    need(obj.get('isError') is not True,'tool success '+Path(path).name)
    texts=[x['text'] for x in obj['content'] if x.get('type')=='text']
    need(len(texts)==1,'one original tool text '+Path(path).name)
    return json.loads(texts[0])


def write(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('xb') as f:
        f.write(data);f.flush();os.fsync(f.fileno())
    need(path.read_bytes()==data,'local full original readback '+path.name)
    return {'path':str(path),**identity(data)}


def save(path,value):
    return write(path,(json.dumps(value,sort_keys=True,indent=2,ensure_ascii=False)+'\n').encode())


def main():
    request=json.loads((ROOT/'OPERATOR_REQUEST.original.json').read_bytes())
    start=tool(ROOT/'OPERATOR_START.tool.json');status=tool(ROOT/'OPERATOR_STATUS.tool.json');logs=tool(ROOT/'OPERATOR_LOGS.tool.json')
    need(start['job']['id']==status['job_id']==logs['job_id']==JOB,'same one actual job')
    need(start['reused'] is False and start['launch']['ok'] is True,'unique first actual launch')
    for key in ('host','executable','cwd','args','idempotency_key'):
        need(request[key]==start['job'][key],'request/start '+key)
    need(request['host']=='desktop' and request['idempotency_key']=='ndu-prospective-seven-sourceprep-first-29c21622-20261226-v2','host and fixed original key')
    need(request['timeout_seconds']==180 and request['memory_max_bytes']==536870912 and request['cpu_quota_percent']==100 and request['nice']==15,'fixed source-only resources')
    need(request['args'][:4]==['-I','-B','-S','-c'] and request['args'][4].encode()==(ROOT/'PREPARE_SOURCE_ONLY.py').read_bytes(),'exact isolated stdlib installer')
    need(request['stdin'].encode()==(ROOT/'INPUT.transport.original.json').read_bytes(),'exact once-transported source package')
    need(status['state']=='succeeded' and status['exit_code']==0,'normal succeeded0')
    for key in ('output_complete','output_durable','terminal_publication_confirmed'):
        need(status[key] is True,'normal '+key)
    for key in ('automatic_retry','cancelled','timed_out'):
        need(status[key] is False,'no '+key)
    rawstreams={}
    for stream,size in (('stdout',655),('stderr',0)):
        value=logs[stream];raw=bytes.fromhex(value['bytes_hex'])
        need(value['offset']==0 and value['eof'] is True and value['next_offset']==value['size']==len(raw)==size,'full original stream '+stream)
        need(value['text'].encode()==raw and status['log_bytes'][stream]=={'seen':size,'stored':size},'raw text and normal counters '+stream)
        need(status['log_errors'][stream] is None and status['log_synced'][stream] is True and status['log_truncated'][stream] is False,'durable stream '+stream)
        write(ROOT/('normal_'+stream+'.original'),raw);rawstreams[stream]=raw
    batches=tool(ROOT/'CONTROLS_READBACK.tool.json')
    need(batches['truncated'] is False and len(batches['files'])==9,'nine complete direct control originals')
    controls={}
    for entry in batches['files']:
        raw=entry['text'].encode()
        need(entry['eof'] is True and identity(raw)=={'bytes':entry['size'],'sha256':entry['sha256']},'direct original complete identity '+entry['path'])
        name=Path(entry['path']).name
        need(name not in controls,'unique direct control name '+name)
        controls[name]=raw
        write(ROOT/'readback'/name,raw)
    receipt=json.loads(controls['source_preparation_v1.RECEIPT.json'])
    need(json.loads(rawstreams['stdout'])==receipt,'normal full receipt matches direct file')
    need(receipt['passed'] is True and receipt['error'] is None and receipt['finalization_errors']==[] and receipt['scientific_calls']==0,'successful complete receipt zero science')
    archive=receipt['archive']
    need(archive['bytes']==437955 and archive['members']==71 and archive['sha256']=='f6f62008d9ddf9d1f6fd4f57c668386b436bdc759c9f321ee7dba41be29dcb34','fixed actual archive identity')
    offset=0;version=None;parts=[];transport=[]
    for index in range(7):
        chunk=tool(ROOT/('ARCHIVE_CHUNK_%02d.tool.json'%index))
        raw=base64.b64decode(chunk['data_base64'],validate=True)
        if version is None:version=chunk['version']
        need(chunk['version']==version and chunk['path']==archive['path'] and chunk['size']==archive['bytes'],'stable whole-file version and path chunk%d'%index)
        need(chunk['offset']==offset and chunk['next_offset']==offset+len(raw) and chunk['chunk_sha256']==identity(raw)['sha256'],'exact lossless chunk%d'%index)
        need(chunk['eof'] is (index==6),'exact final EOF chunk%d'%index)
        offset+=len(raw);parts.append(raw)
        transport.append({k:v for k,v in chunk.items() if k!='data_base64'})
    zipped=b''.join(parts)
    need(identity(zipped)=={k:archive[k] for k in ('bytes','sha256')},'whole static ZIP identity')
    write(ROOT/'STATIC.original.zip',zipped)
    installed=json.loads((ROOT/'INSTALL_MANIFEST.json').read_bytes())['files']
    source=json.loads((SOURCE/'SOURCE_MANIFEST.json').read_bytes())['files']
    need(len(installed)==61 and len(source)==25,'exact61 installed and25 frozen sources')
    with zipfile.ZipFile(ROOT/'STATIC.original.zip') as z:
        mfname='source_preparation_v1/FILE_MANIFEST.json'
        mfraw=z.read(mfname);mf=json.loads(mfraw)['files']
        need(mfraw==controls['FILE_MANIFEST.json'],'full manifest direct/ZIP equality')
        need(len(z.infolist())==71 and len(set(z.namelist()))==71 and set(z.namelist())==set(mf)|{mfname},'all71 unique members exact complete set')
        for info in z.infolist():
            raw=z.read(info.filename)
            need(not info.is_dir() and not info.filename.startswith('/') and '..' not in Path(info.filename).parts,'safe regular member '+info.filename)
            need(stat.S_ISREG(info.external_attr>>16) and len(raw)==info.file_size and zlib.crc32(raw)&0xffffffff==info.CRC,'full member CRC EOF and type '+info.filename)
            if info.filename!=mfname:need(identity(raw)==mf[info.filename],'full member SHA '+info.filename)
            if info.filename in installed:
                need(identity(raw)==installed[info.filename] and raw==(SOURCE/info.filename).read_bytes(),'exact installed original '+info.filename)
            if info.filename in source:need(identity(raw)==source[info.filename],'exact frozen source '+info.filename)
            if info.filename.startswith('source_preparation_v1/'):
                name=Path(info.filename).name
                if name in controls:need(raw==controls[name],'archive/direct original '+name)
        for name in ('PREPARE_SOURCE_ONLY.py','INPUT.transport.original.json','PLAN.json'):
            need(z.read('source_preparation_v1/'+name)==(ROOT/name).read_bytes(),'request/archive sourceprep '+name)
        need(identity(z.read('SOURCE_MANIFEST.json'))['sha256']==SM,'frozen source manifest full SHA')
    result=json.loads(controls['RESULT.json']);before=json.loads(controls['SOURCE_BEFORE.json']);after=json.loads(controls['SOURCE_AFTER.json']);process=json.loads(controls['PROCESS.json']);asts=json.loads(controls['AST_COMPILE_ONLY.json']);env=json.loads(controls['ENVIRONMENT_BEFORE.json'])
    need(result['passed'] is True and result['source_manifest_sha256']==SM and result['source_members']==25 and result['installed_originals']==61 and result['python_AST_compile_only']==16,'actual exact source installation/AST result')
    for key in ('candidate_imports','candidate_functions_called','select_HEAD_window_collect_calls','CSV_media_target_encoder_model_native_reads_or_calls','old_codec_environment_mutations','old_source_output_mutations','Git_writes'):
        need(result[key]==0,'zero forbidden scope '+key)
    need(result['science_authorization'] is False and result['actual_scientific_publications_still_unfilled'] is True,'no scientific admission fabricated')
    need(after['unchanged'] is True and {k:v for k,v in after.items() if k!='unchanged'}==before,'all source and existing environment before-after identical')
    need(before['source']==source and before['all_installed_originals']==installed,'complete installed original set')
    projection=json.loads((SOURCE/'metadata/CODEC_ENVIRONMENT_PROJECTION.json').read_bytes())
    pins={'original_environment':projection['source'],'python':projection['python']};pins.update({'module:'+k:v for k,v in projection['module_files'].items()})
    need(len(pins)==6 and before['dependencies']['fixed_files']=={k:{a:v[a] for a in ('path','bytes','sha256')} for k,v in pins.items()},'six exact existing codec file identities')
    need(before['dependencies']['read_only'] is True and before['dependencies']['candidate_or_av_numpy_imports']==0 and before['dependencies']['new_environment_installation_or_full_runtime_admission'] is False,'metadata-only existing codec verification')
    need(env['normal_job_id']==JOB and env['python']==request['executable'] and env['candidate_imports']==env['scientific_calls']==0,'actual process environment and job')
    pyfiles={n for n in source if n.endswith('.py')}
    need(asts['count']==16 and len(asts['files'])==16 and {x['name'] for x in asts['files']}==pyfiles,'exact16 AST/compile source names')
    for item in asts['files']:
        need(item['AST'] is True and item['compile_only'] is True and item['import_or_execute'] is False and {k:item[k] for k in ('bytes','sha256')}==source[item['name']],'AST exact source '+item['name'])
    need(process['passed_before_archive'] is True and process['error'] is None and process['errors']==[] and process['installed_prefix']==installed,'process full successful retained prefix')
    need(process['work_seconds']<=120 and receipt['total_seconds']<=180,'actual bounded work and finalization')
    report={'schema':'repo-audit.prospective-windows-sourceprep-readback.v2','passed':True,'checks_passed':len(CHECKS),'checks':CHECKS,'normal_job':JOB,'normal_log_bytes':{'stdout':655,'stderr':0},'source_manifest_sha256':SM,'installed_originals':61,'source_members':25,'AST_compile_only':16,'existing_environment_metadata_files':6,'archive':archive,'transport_chunks':transport,'work_seconds':process['work_seconds'],'total_seconds':receipt['total_seconds'],'no_candidate_imports_or_scientific_calls':True,'independent_complete_zip_SHA_CRC_EOF_and_installed_source_byte_checks':True}
    save(ROOT/'INDEPENDENT_READBACK.json',report)
    print(json.dumps({'passed':True,'checks_passed':report['checks_passed'],'job':JOB,'archive':archive,'work_seconds':process['work_seconds']},sort_keys=True))


if __name__=='__main__':
    main()
