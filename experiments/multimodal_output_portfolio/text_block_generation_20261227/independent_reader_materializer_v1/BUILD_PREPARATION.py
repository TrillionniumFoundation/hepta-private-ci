"""Build only the source-only materialization envelope and exact normal request."""
import ast,hashlib,json,zipfile,zlib
from pathlib import Path

HERE=Path(__file__).resolve().parent
FROZEN=HERE.parent/'runtime_hia_t_v3r2_readonly_v1'
REMOTE='/home/qian-qi/work/ndu-text-block-v3r2-readonly-29c21622-20261226-v1'
def ident(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def raw(name):return (FROZEN/name).read_bytes()
def put(name,value):
    path=HERE/name
    path.parent.mkdir(parents=True,exist_ok=True)
    value=value if type(value) is bytes else (json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
    with path.open('xb') as f:f.write(value)
    assert path.read_bytes()==value
    return {'path':str(path),**ident(value)}

packet_raw=raw('SOURCE_PACKET.json')
assert ident(packet_raw)=={'bytes':214355,'sha256':'5022becd071a2481fde39a52b049f57d37bfd8648b540f78a8460939cadf9c64'}
packet=json.loads(packet_raw);mf=json.loads(raw('source/SOURCE_MANIFEST.json'))
assert len(packet['files'])==26 and set(packet['files'])==set(mf['files'])|{'SOURCE_MANIFEST.json'}
source_pins={}
for name,text in packet['files'].items():
    b=text.encode();assert b==raw('source/'+name)
    if name!='SOURCE_MANIFEST.json':assert ident(b)==mf['files'][name]
    source_pins['source/'+name]=ident(b)
binding_raw=raw('metadata/INPUT_BINDING.template.json');binding=json.loads(binding_raw)
assert binding['execution_authorized'] is False
inputs={}
for name,pin in binding['inputs'].items():
    b=raw('prepared_inputs/'+name);assert ident(b)==pin
    inputs[name]=b.decode();source_pins['inputs/'+name]=pin
assert len(inputs)==15
payload={'schema':'ndu.T.readonly-materialization-payload.v1','destination_root':REMOTE,
    'source_packet_original':packet_raw.decode(),'prepared_inputs':inputs,
    'templates':{name:raw('metadata/'+name).decode() for name in
        ('INPUT_BINDING.template.json','NORMAL_REQUEST.template.json')}}
payload_raw=(json.dumps(payload,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
assert len(payload_raw)<=1<<20
payload_pin=put('MATERIALIZATION_PAYLOAD.json',payload_raw)
packed=zlib.compress(payload_raw,9);assert zlib.decompress(packed)==payload_raw and len(packed)<1<<20
packed_pin=put('MATERIALIZATION_PAYLOAD.zlib',packed)
preparer=(HERE/'PREPARE_SOURCE.py').read_bytes();tree=ast.parse(preparer)
compile(tree,str(HERE/'PREPARE_SOURCE.py'),'exec',dont_inherit=True)
imports=[]
for node in ast.walk(tree):
    if isinstance(node,ast.Import):imports.extend(x.name for x in node.names)
    elif isinstance(node,ast.ImportFrom):imports.append(node.module)
assert set(imports)=={'ast','hashlib','json','os','resource','stat','sys','time','traceback','zipfile','zlib','pathlib'}
assert not any(isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id in ('exec','eval','__import__') for n in ast.walk(tree))
preparer_pin={'path':str(HERE/'PREPARE_SOURCE.py'),**ident(preparer)}
request={'host':'rog','executable':'/usr/bin/python3.14',
    'args':['-I','-B','-S',REMOTE+'/PREPARE_SOURCE.py',REMOTE+'/MATERIALIZATION_PAYLOAD.zlib',packed_pin['sha256'],preparer_pin['sha256']],
    'cwd':REMOTE,'env':{'PYTHONDONTWRITEBYTECODE':'1','OMP_NUM_THREADS':'1','OPENBLAS_NUM_THREADS':'1','MKL_NUM_THREADS':'1'},
    'cpu_quota_percent':100,'memory_max_bytes':1<<30,'nice':15,'timeout_seconds':120,
    'idempotency_key':'ndu-text-block-v3r2-readonly-source-29c21622-20261226-v1'}
request_pin=put('NORMAL_STATIC_REQUEST.json',request)
uploads={'schema':'ndu.T.readonly-preparation-uploads.v1','host':'rog','create_only':True,
    'expected_version':'absent','files':[
        {'local_path':preparer_pin['path'],'remote_path':REMOTE+'/PREPARE_SOURCE.py',**ident(preparer)},
        {'local_path':packed_pin['path'],'remote_path':REMOTE+'/MATERIALIZATION_PAYLOAD.zlib',**ident(packed)},
        {'local_path':request_pin['path'],'remote_path':REMOTE+'/NORMAL_STATIC_REQUEST.json',
         **{k:request_pin[k] for k in ('bytes','sha256')}}],
    'normal_started':False,'consumer_started':False,'scientific_calls':0}
uploads_pin=put('UPLOADS.json',uploads)
member_pin=put('MATERIALIZED_FILES.json',{'source_files':26,'input_files':15,'files':source_pins})
static=put('LOCAL_STATIC_REVIEW.json',{'schema':'ndu.T.readonly-preparer-local-static.v1',
    'preparer':preparer_pin,'AST_compile_only':1,'consumer_AST_repeated':False,
    'preparer_imports':sorted(imports),'consumer_imports':0,'consumer_executions':0,'scientific_calls':0,
    'exact_source_originals_checked':26,'exact_input_originals_checked':15,
    'payload_roundtrip_exact':True,'original_reader_packet_and_directory_changed':False,
    'future_root_authorized_binding_not_written':True,
    'normal_limits':{'wall_seconds':120,'cpu_quota_percent':100,'memory_bytes':1<<30,'nice':15},
    'preparer_limits':{'work_seconds':90,'cpu_soft':30,'cpu_hard':35,'AS_bytes':512<<20,'FSIZE_bytes':8<<20,'NOFILE':64},
    'remote_preparation_executions':0})
readme='''# T V3r2 只读消费者：独立源码物化请求\n\n本目录只新增物化器、完整压缩输入和正式 normal 请求。已冻结的只读消费者 26 份源码与 15 份实际控制原文逐字不变。\n\n根代理先按 `UPLOADS.json` 用正常文件通道 create-only 写入三份文件并核完整 SHA，再审阅并启动 `NORMAL_STATIC_REQUEST.json`。本交付没有调用 START。若响应未知，只检查原 key 与固定 `preparation_v1/PROCESS.json`、`STATIC_HANDOFF.json`；不换 key，不覆盖已存在输出。\n\n物化器只使用标准库。它核既定 Python 文件，核压缩包、原消费者 packet、26 份源码与 15 份 normal/history 原文的完整身份；逐文件 create-only 写入并完整回读；对 18 个 Python 文件做 AST 与 compile，不 import 或执行它们。第二遍读取全部 41 个文件并保存身份。只有源码、历史 normal 控制和模板落盘，不读目标、模型、原科学 journal 或数值数组。\n\n固定 normal 上限 120 秒、1 CPU 配额、1 GiB，进程工作边界 90 秒、CPU 30/35 秒、AS 512 MiB；剩余时间用于失败控制与完整小档案封口。源码准备成功不等于只读验收成功，更不等于科学结果通过。`INPUT_BINDING.json` 和任何 `first_readback_v1` 目录都不由本物化器创建；后续只读实际仍由根发布后授权。\n\n固定目标根 `/home/qian-qi/work/ndu-text-block-v3r2-readonly-29c21622-20261226-v1`。除上传的 preparer/transport/request 外，`source`、`inputs`、`preparation_v1` 等目标必须不存在；只要已出现就拒绝。原科学目录和所有历史失败保持不变。正常终态和完整 stdout/stderr 需外部独立保存；`PROCESS` 明确只是封档前状态，最终同时核 `STATIC_HANDOFF`、完整 ZIP 和 normal 终态。\n'''
readme_pin=put('README_ZH.md',readme.encode())
packet_out={'schema':'ndu.T.readonly-preparation-source-only.v1','remote_root':REMOTE,
    'source_packet':{'path':str(FROZEN/'SOURCE_PACKET.json'),**ident(packet_raw)},
    'preparer':{'text':preparer.decode(),**ident(preparer)},'payload':{'text':payload_raw.decode(),**ident(payload_raw)},
    'normal_request':request,'materialized_files':source_pins,'source_only':True,
    'consumer_executions':0,'scientific_calls':0}
prep_packet=put('PREPARATION_PACKET.json',packet_out)
handoff={'schema':'ndu.T.readonly-preparation-ready.v1','status':'SOURCE_ONLY_READY_NOT_STARTED',
    'local_root':str(HERE),'remote_root':REMOTE,'preparer':preparer_pin,'payload':payload_pin,
    'compressed_payload':packed_pin,'normal_request':request_pin,'uploads':uploads_pin,
    'materialized_files':member_pin,'local_static':static,'complete_preparation_packet':prep_packet,
    'source_members':26,'input_members':15,'future_remote_AST_count':18,
    'original_consumer_manifest':ident(raw('source/SOURCE_MANIFEST.json')),
    'remote_controls':{'process':REMOTE+'/preparation_v1/PROCESS.json','report':REMOTE+'/preparation_v1/STATIC_REPORT.json',
      'after':REMOTE+'/preparation_v1/SOURCE_AND_INPUT_AFTER.json','handoff':REMOTE+'/STATIC_HANDOFF.json',
      'archive':REMOTE+'/preparation_v1.original.zip'},
    'normal_key':request['idempotency_key'],'normal_starts':0,'consumer_executions':0,'scientific_calls':0,
    'root_review_before_normal_start':True,'fixed_reader_source_changed':False}
put('READY_HANDOFF.json',handoff)
files={str(p.relative_to(HERE)):ident(p.read_bytes()) for p in sorted(HERE.rglob('*')) if p.is_file()}
manifest=put('FILE_MANIFEST.json',{'files':files});files['FILE_MANIFEST.json']={k:manifest[k] for k in ('bytes','sha256')}
archive=HERE/'SOURCE_ONLY_PREPARATION.zip'
with archive.open('xb') as stream:
    with zipfile.ZipFile(stream,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for name in files:z.writestr(name,(HERE/name).read_bytes())
with zipfile.ZipFile(archive) as z:
    assert len(z.infolist())==len(files) and set(z.namelist())==set(files)
    for name,pin in files.items():assert ident(z.read(name))==pin
put('ARCHIVE_REVIEW.json',{'path':str(archive),**ident(archive.read_bytes()),'members':len(files),'full_SHA_CRC_EOF':True})
print(json.dumps({'ready':ident((HERE/'READY_HANDOFF.json').read_bytes()),'preparer':preparer_pin,
                 'request':request_pin,'packet':prep_packet,'archive':ident(archive.read_bytes()),'members':len(files)},sort_keys=True))
