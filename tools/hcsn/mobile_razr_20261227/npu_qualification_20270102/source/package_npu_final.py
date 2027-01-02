#!/usr/bin/env python3
"""Pack immutable final HOST sources and actual Android NPU evidence, no Phone calls."""
from pathlib import Path
import gzip,hashlib,io,json,os,re,stat,tarfile
ROOT=Path('/home/qq/hepta-razr-d1b5e200-npu-groups-r1')
OWN=Path('/home/qq/hepta-razr-7981e29f-npu-grouped-r1')
OUT=OWN/'final-publication-r1'
COMPARE=OWN/'ACTUAL-OLD11-GROUPED6-FULL.json'
COMPARE_SHA='6fe123692ad06aa98dbb61a957a0989a2bc12865185f81115e104415ff0700fb'
RUNS={
 'old11-smoke-original-false':(ROOT/'numeric032-7981e29f-old11-smoke-r1/RESULT.json','78f592a4c5d8ff29d8713753cddd8586d02c62f5b23f8b3a9d0a64bb34cb16af',False),
 'service-reset-readonly-refusal':(OWN/'completed-old11-smoke-service-r1/RESULT.json','a8083afec42cf7fa535d697bfcc9b2ed4c33afc80fe2f26e661f362e9f2c1f49',False),
 'old11-smoke-completed-after-add':(OWN/'completed-old11-smoke-service-add-r1/RESULT.json','6f9d6ebfa20de290b3c0ffa6b8c7bd968783dd84c549078ddbffd6e443055acc',True),
 'grouped6-smoke':(ROOT/'numeric032-7981e29f-grouped6-smoke-r1/RESULT.json','da4cc06f9e7fccd4a930cb56c2e764ba2a77c82956bbd37600f31ecae0a45485',True),
 'old11-full':(ROOT/'numeric032-7981e29f-old11-full-r1/RESULT.json','8a8a75e66deb0aaf4a857c6e1e928bae401aade38650bc43b336627419db3701',True),
 'grouped6-full':(ROOT/'numeric032-7981e29f-grouped6-full-r1/RESULT.json','6fb70f35f0c9be40920ea1fe9eb3c9c300ad3d73f5dcdf35ce2f7716de3beba6',True)}
SOURCE_PINS={
 'continue_test_v3_install_r2.py':'8036cba440038b40131c42346062e6a326577750f41f0e33b37354a72fc164ec',
 'continue_test_v3_install_r3.py':'ec8ffe0a7e2820e3e969d5488833e95f0ed73e30dd8b0d90519085649ed83882',
 'run_qualification_wait8.py':'86c9ba53e37456e7943efbc3758eda365ff57b320ea10743f7a117baf48e76c3',
 'restore_completed_numeric_service.py':'bd4eea310637e4b212046cdfe251c78cca147f394f8411642d3d1849904a034a',
 'continue_completed_service_add.py':'90151fc692d0e75cfc13c97221b0baedf9f22eac7671dcb6abd4a632533b8e05',
 'numeric_service_continuation.py':'b1186cb9869ce60761aa3ff147e40066886c74d94c69ffe6ebf1a53b7230dae7',
 'numeric_service_continuation_r2.py':'8707fa61ac7a85e4543ced6cdf780fc0adec4a4bce0a44c351f25f97fd98f5c6',
 'test_completed_service_recovery.py':'faaebb6162ab889f6831d2fb1138eb37726f858bc648f0d6c8c87f9b964304fe',
 'prepare032_authority.py':'400cfaaaec6aa61e363e0ae3c2a6fa1db6056658a8f71b4b4a781f4f178928bd',
 'phone_training_contract.py':'f4f4a671325c35a0e22e12a619839d12a68ba86ca80b2a761c58ab2b8f13a9a4',
 'test_phone_training_contract.py':'3b09c17da12ad7022a194601deb09015c188de7f05c6c9e1b786392d2658064a',
 'FEATURE_SCHEMA.json':'16901e412783c5808012a2100d2aee9d119e8cbbfa2a26fce77643b1b0bcb068',
 'ACTUAL_B1_CONTRACT_RESULT.json':'b68f8ebee4bff3a6b0e87d0cebddf11c502436b2c35284e7c5f4e89155d9364d'}
def need(value,message):
 if not value:raise RuntimeError(message)
def sha(raw):return hashlib.sha256(raw).hexdigest()
def encoded(value):return (json.dumps(value,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode()
blobs={};logical={};run_values={}
def add(path,category,expected=None):
 path=Path(path);s=path.lstat();need(path.is_absolute() and path.resolve()==path and stat.S_ISREG(s.st_mode) and s.st_nlink==1,'canonical immutable input')
 raw=path.read_bytes();t=path.lstat();need(all(getattr(s,k)==getattr(t,k) for k in ('st_dev','st_ino','st_size','st_mtime_ns','st_ctime_ns')),'input changed while read')
 digest=sha(raw);need(expected is None or digest==expected,'input hash mismatch: '+str(path));blobs.setdefault(digest,raw)
 logical[str(path)]={'original_path':str(path),'bytes':len(raw),'sha256':digest,'member':'blobs/'+digest,'category':category}
 return raw
def add_ref(ref,category):
 need(type(ref)is dict and set(ref)=={'path','bytes','sha256'},'exact evidence ref')
 raw=add(ref['path'],category,ref['sha256']);need(len(raw)==ref['bytes'],'exact evidence size');return raw
def access_record(ref):
 obj=json.loads(add_ref(ref,'accessibility-evidence'))
 for key in ('accessibility_dump','services_dump'):
  if key in obj:add_ref(obj[key],'accessibility-raw-dump')
 for key in ('initial_observation','final_observation'):
  if key in obj:access_record(obj[key])
 for r in obj.get('observations',[]):access_record(r)
 if 'exclusive_claim'in obj:add_ref(obj['exclusive_claim'],'once-only-claim')
 return obj

def collect():
 pair=json.loads(add(COMPARE,'final-comparison',COMPARE_SHA))
 need(pair['passed']is True and pair['full_suite_passed']is True and pair['events_compared']==1344
      and pair['scalars_compared']==595392 and pair['different_scalar_bits']==0
      and pair['metadata_mismatches']==0 and pair['pair_tolerance_violations']==0
      and pair['hmx_executed']is False,'exact final pair qualification')
 for ref in pair['inputs']:add_ref(ref,'full-numeric-replay-input')
 for binding in pair['ordinary_app_bindings'].values():
  for ref in binding['inputs']:add_ref(ref,'ordinary-app-invocation-binding')
 for label,(path,digest,passed) in RUNS.items():
  value=json.loads(add(path,'actual-run-result',digest));need(value['passed']is passed,'original result preserved');run_values[label]=value
  for key in ('invocation','operator_input'): 
   if key in value:add_ref(value[key],'invocation-or-operator-input')
  if 'operator_input'in value:
   cfg=json.loads(add_ref(value['operator_input'],'invocation-or-operator-input'))
   for key in ('actual032_authority','controller','guard','main_install_result','latest_release','signed_test_result','stage_result','staged_inputs'):
    if key in cfg:add_ref(cfg[key],'historical-admission-source-or-record')
  for key in ('accessibility_before','accessibility_recovery','service_restore_dispatch_observation'):
   if key in value:access_record(value[key])
  for ref in value.get('evidence_files',[]):
   if Path(ref['path']).name in ('RESULT.json','INSTRUMENTATION.json'):add_ref(ref,'native-or-wrapper-receipt')
  # Positive AM completion, strict original PID absence and actual settings/Binder
  # observations are retained. Unrelated census raw dumps remain externally pinned.
  for row in value['commands']:
   if re.match(r'^(am-instrument-once|completed-original-process-|finish-processes-|accessibility-|service-(?:reset|add|restore)-)',row['label']):
    for key in ('stdout','stderr'):
     if key in row:add_ref(row[key],'actual-command-evidence')
  for name in ('NATIVE-RESULT.json','accessibility-post-finish.json','service-reset-initial.json','SERVICE-ADD-INTENT.json','SERVICE-RESET-INTENT.json'):
   p=path.parent/name
   if p.is_file():add(p,'original-native-or-service-evidence')
 for name,digest in SOURCE_PINS.items():add(OWN/name,'reviewed-source-or-ABI-evidence',digest)
 add(OWN/'verify_existing032.py','historical-admission-helper')
 for sub,expected in [('instrumentation-owner-operator-source-r3','260f63fefe2a8a80ccb4d5e6e1b5b242efe7278f9c525c2d4cd88a998fa15219'),
                      ('instrumentation-owner-operator032-wireless-r1','2e2fd041820b41348fc80802d707eb8217d548b8782552338a50e2f3b16fa7e5')]:
  base=ROOT/sub;manifest=json.loads(add(base/'SOURCE-MANIFEST.json','frozen-source-manifest',expected))
  for row in manifest['sources']:
   p=Path(row['path']) if 'path'in row else base/row['name']
   if p.suffix=='.py':add(p,'original-frozen-host-source',row['sha256'])
 for folder,digest in [('test-v3-install032-7981e29f-once-r1','4ea07bfd7ede32d29f7152c45694d759db6e28bb4a509a004917ed2807672078'),
                       ('test-v3-install032-7981e29f-once-r2','0dfc23b725a80300a6eda5cf5cbb45dcc7f7debadcec0f9cea4ed3bba64d0f09'),
                       ('test-v3-install032-7981e29f-once-r3','782ea80a6ba6b2bdf9897cb2f6a66acf2f6469c047ba4e090c0378a50e4ca6f2')]:
  add(ROOT/folder/'RESULT.json','installation-history',digest)
 add(ROOT/'test-v3-install032-7981e29f-once-r1/install.stderr','original-android16-CLI-refusal','19e35c7465ba43c7c499ce999c08de9bb237934253f1951b26961c0a96e6001f')
 add(Path(__file__).resolve(),'bundle-builder-source')
 return pair

def publish():
 os.umask(0o077);need(Path(__file__).resolve().parent==OWN,'fixed owned builder directory')
 pair=collect();OUT.mkdir(mode=0o700,exist_ok=False)
 summary={'schema':'hepta.razr.grouped6-final-publication.v1','passed':True,'date':'2027-01-02',
  'scope':'HOST-orchestrated actual Android ordinary-App instrumentation numerical qualification',
  'device':{'serial':'ZY22LS7WZT','soc':'SM8750','android_major':16,'app_uid':10481,
            'boot_id':'bb5a93d4-42c9-4b5c-98fa-b56646967ade'},
  'main_apk_sha256':'7b12bdeb85afb65175d817ae82ad7d62e8986b5562f7be5f2f943a2102721905',
  'test_apk_sha256':'430a807ad913436c714d6af52b8a59f10882df5258074cc4577f6181e895d1f1',
  'native_profile':'QNN237-HTP-custom-scalar-FP32',
  'comparison':logical[str(COMPARE)],'events_per_full_leg':1344,'paired_scalars':595392,
  'different_scalar_bits':0,'metadata_mismatches':0,'pair_tolerance_violations':0,
  'graph_execute_calls':{'old11':14796,'grouped6':8071},
  'all_original_numeric_and_cleanup_gates_preserved':True,
  'observed_single_pair_timings':pair['timings'],'benchmark_repetitions':1,
  'statistical_speedup_claim':False,'hmx_execution_claim':False,'hardware_precision_measurement_claim':False,
  'production_grouped6_business_integration_claim':False,'foundation_model_training_executed':False,
  'new_external_model_used':False,'phone_operations_by_bundle_builder':0,
  'original_false_results_preserved':True,
  'initial_smoke_native_passed_but_outer_service_failed':True,
  'completed_leg_records_separate_numeric_deadline_and_service_recovery':True,
  'original_instrumentation_dump_subcommand_was_unsupported':True,
  'positive_exit_proof':'completed AM receipt plus strict actual original-PID absence',
  'latest_old11_smoke_service_state':'original canonical Moto+Hepta set restored with current Moto short alias retained',
  'original_duplicate_Moto_raw_alias_restored':False,
  'ABI_contract':{'legacy_gpu':'32 input / 64 F32 state / 28x33 head',
                  'leased_phone':'neutral32 input / 316 F64 state / 28x71 head',
                  'automatic_weight_or_state_exchange_allowed':False,
                  'actual_B1_independent_episodes':1,'actual_B1_heldout_episodes':0,
                  'full_weight_edit_request_refused_for_missing_independent_heldout':True},
  'external_dependencies_intentionally_not_copied':['QNN/NDK/JDK SDKs','main/test APKs',
      'vendor and custom DSP libraries','existing staged model/reference fixtures',
      'unrelated original census raw dumps'],
  'original_run_refs':{key:logical[str(value[0])] for key,value in RUNS.items()}}
 readme='''# razr HCSN grouped6 数值资格最终证据包

本包记录 032 主 APK 下，由 HOST 编排、在 Android 普通 App UID 10481 的 instrumentation 中真实执行的 QNN 2.37 HTP 数值测试。它不是业务 App 操作验收，也没有部署 grouped6 到 034 生产 owner，没有验证 HMX，没有训练或宣称完成 foundation model。

## 已验证结果

old11 与 grouped6 各完成 1,344 个原参考事件。原比较器检查 595,392 个成对标量，bit 差异、容差违规、metadata 差异均为 0；两份 NUMERIC.f64 内容 SHA 完全相同。所有 graphExecute/profileFree 数量、普通 App/JNI 身份、原始截止时间及最终资源释放回执通过。每次事件的物理图调用从 11 次降到 6 次；含 affine/warmup 的全量图调用分别为 14,796 和 8,071。

本次单对观测 p50 从 34.207344 ms 降为 21.755625 ms，p95 从 34.337031 ms 降为 21.855208 ms；事件总时长从 45.982830186 s 降为 29.246521467 s。仅有一个顺序执行的 pair，不作统计稳定加速或硬件 HMX 使用声明。此实现仍是已固定的 scalar FP32 HTP/DSP 路径。

## 服务与安装兼容性

保留所有最初 false 记录：Android 16 安装命令末尾独立 '-' 被拒绝；第二次安装在 HOST 锁竞争时还未触发 Phone；最终仅删该参数并有界等待原锁的 r3 安装成功。最初 old11 smoke 的 native 数值与资源释放通过，外层因 Hepta 服务 crashed/unbound 失败，原 false 未被改写，也未重跑该 smoke。

随后一次恢复在设置写入前因 fresh 设置已不同而拒绝，仍是 false、零设置写入。实际 fresh 只剩 Moto 短别名，Hepta 已 missing/clear；下一次只添加原 Hepta 一次，保留当前 Moto 拼写/顺序并核实实际 Binder，恢复原 canonical 服务集合。原始重复 Moto 别名没有被写回，raw 字节与 canonical 集合的差异在独立 completed-leg 报告中明确记录。

旧 `dumpsys activity instrumentation` 在本机返回 Unknown command 但退出码 0，不能作为退出证明。最终入口使用完整 AM 完成回执和严格完整 ps 原 PID 缺席；后续三轮原数值逻辑不变，服务恢复不会吞掉数值失败。crashed/enabled 使用已经独立审阅的一次 remove/add 流程，missing/clear 使用原有受限单 add 流程。

## 包结构和复核边界

`MANIFEST.json` 将每个原始绝对路径映射到 `blobs/<sha256>`。内容寻址去重使两个相同的 4.8 MB NUMERIC.f64 只保存一份。`SUMMARY.json` 给出机器可读范围和结果，`ACTUAL-OLD11-GROUPED6-FULL.json` 是未修改的原比较器产物。所有 blob 保持原字节，包括最初失败和最终成功报告；原结果中的绝对路径没有被改写。

为控制体积，不复制 SDK、APK、vendor/custom DSP 库和不相关 census 原始转储。这些依赖仍由原始报告和 SOURCE-MANIFEST 的路径/尺寸/SHA 固定。包包含完整 full 数值 trace、NUMERIC、native/wrapper/AM、服务与原进程退出原始观察，足以审阅本次结论；不要将 032 的旧 main APK pin 或旧操作授权迁移到 034。

`phone_training_contract.py` 是 HOST ABI/真实监督证据入口。它拒绝把 GPU state64 与 leased state316 互换，拒绝无真实效果标签、跨 episode 伪造 heldout，以及在唯一 B1 episode、零独立 heldout 条件下进行完整权重编辑。这里没有拟合、没有伪造新任务 label，也没有完整 recurrent state 训练证据。
'''.encode()
 manifest={'schema':'hepta.content-addressed-publication-manifest.v1','logical_files':sorted(logical.values(),key=lambda x:x['original_path']),
           'unique_blobs':len(blobs),'logical_files_count':len(logical),'logical_bytes':sum(x['bytes'] for x in logical.values()),
           'unique_blob_bytes':sum(map(len,blobs.values())),'content_deduplication':True,
           'original_absolute_paths_preserved_in_evidence':True}
 generated={'README.zh.md':readme,'SUMMARY.json':encoded(summary),'MANIFEST.json':encoded(manifest),
            'ACTUAL-OLD11-GROUPED6-FULL.json':COMPARE.read_bytes()}
 archive=OUT/'hepta_razr_npu_grouped6_final_20270102.tar.gz'
 with archive.open('xb') as raw:
  with gzip.GzipFile(filename='',mode='wb',fileobj=raw,mtime=0,compresslevel=9) as compressed:
   with tarfile.open(fileobj=compressed,mode='w|') as tar:
    for name,content in sorted({**generated,**{'blobs/'+k:v for k,v in blobs.items()}}.items()):
     member=tarfile.TarInfo(name);member.size=len(content);member.mode=0o600;member.mtime=0;member.uid=member.gid=0
     tar.addfile(member,io.BytesIO(content))
  raw.flush();os.fsync(raw.fileno())
 with tarfile.open(archive,'r:gz') as tar:
  members=tar.getmembers();need(len(members)==len(blobs)+len(generated),'archive member count')
  for member in members:
   need(member.isfile() and not member.name.startswith('/') and '..'not in member.name.split('/'),'regular bounded archive member')
   content=tar.extractfile(member).read()
   expected=member.name.split('/')[1] if member.name.startswith('blobs/') else sha(generated[member.name])
   need(sha(content)==expected,'archive byte-for-byte readback')
 raw=archive.read_bytes()
 result={'schema':'hepta.grouped6-publication-archive-result.v1','passed':True,'archive':{'path':str(archive),'bytes':len(raw),'sha256':sha(raw)},
         'comparison':{'path':str(COMPARE),'bytes':COMPARE.stat().st_size,'sha256':COMPARE_SHA},
         'logical_files':len(logical),'unique_blobs':len(blobs),'archive_readback_verified':True,
         'phone_operations':0,'original_files_modified_or_deleted':False,'GitHub_uploaded':False,'Library_uploaded':False,
         'scope':summary['scope'],'original_false_results_preserved':True,'summary_sha256':sha(generated['SUMMARY.json']),
         'manifest_sha256':sha(generated['MANIFEST.json'])}
 for name,content in [('ARCHIVE-RESULT.json',encoded(result)),('README.zh.md',readme),('SUMMARY.json',generated['SUMMARY.json'])]:
  with (OUT/name).open('xb') as f:f.write(content);f.flush();os.fsync(f.fileno())
 print(json.dumps(result,ensure_ascii=False,sort_keys=True),flush=True)

if __name__=='__main__':publish()
