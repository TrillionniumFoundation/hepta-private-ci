"""Pure saved-JSON/source review. No remote calls, service changes, or execution."""
import hashlib,json,zipfile
from pathlib import Path

ROOT=Path(__file__).resolve().parent
SAVED=ROOT.parent/'runtime_hia_t_v3r2_readonly_v1/prepared_inputs'
def identity(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def write(name,value):
    path=ROOT/name;path.parent.mkdir(parents=True,exist_ok=True)
    b=value if type(value) is bytes else (json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
    with path.open('xb') as f:f.write(b)
    assert path.read_bytes()==b
    return {'path':str(path),**identity(b)}
def tool(name):
    value=json.loads((SAVED/name).read_bytes())
    assert value['isError'] is False
    return json.loads(value['content'][0]['text'])

originals={}
for path in sorted(SAVED.iterdir()):
    if path.is_file():originals[path.name]=write('actual_originals/'+path.name,path.read_bytes())
first=tool('INITIAL_NORMAL_START.tool.json');reuse=tool('SAME_KEY_RECONCILIATION.tool.json')
retired=tool('RETIRE_UNKNOWN.tool.json');new=tool('NORMAL_START.tool.json');status=tool('NORMAL_STATUS.tool.json')
logs=tool('NORMAL_LOGS.tool.json');health=tool('HISTORICAL_HOST_HEALTH.tool.json')
request=json.loads((SAVED/'INITIAL_NORMAL_REQUEST.json').read_bytes())
recovery=json.loads((SAVED/'NORMAL_REQUEST.json').read_bytes())
checks=[]
def check(name,test):
    checks.append({'check':name,'passed':bool(test)})
    assert test,name
check('initial outcome remains unknown',first['launch']['state']=='launch_unknown' and first['launch']['outcome']=='unknown'
      and first['launch']['automatic_retry'] is False and first['reused'] is False)
check('same key observed, never relaunched',reuse['reused'] is True and reuse['retried_launch'] is False
      and reuse['launch'] is None and reuse['job']['id']==first['job']['id'])
check('formal fence does not rewrite history',retired['state']=='retired_unobserved'
      and retired['future_original_launch_fenced'] is True and retired['historical_execution_outcome']=='unknown'
      and retired['current_process_quiescence_verified'] is False and retired['business_effects_reverted'] is False)
check('only idempotency key changed',set(request)==set(recovery)
      and [k for k in request if request[k]!=recovery[k]]==['idempotency_key']
      and recovery['idempotency_key']==request['idempotency_key']+'-launch-recovery-1')
check('same full request digest preserved',first['job']['request_digest']==reuse['job']['request_digest']==retired['request_digest']==new['job']['request_digest'])
fields=('args','cpu_quota_percent','cwd','env','executable','host','memory_max_bytes','nice','stdin','timeout_seconds')
canonical=json.dumps({k:request.get(k) for k in fields},separators=(',',':'),ensure_ascii=False).encode()
check('pinned Rust request binding digest independently reconstructed',hashlib.sha256(canonical).hexdigest()==first['job']['request_digest'])
check('recovery actual normal succeeded',new['reused'] is False and new['launch']['ok'] is True
      and new['launch']['backend']=='systemd' and status['job_id']==new['job']['id']
      and status['state']=='succeeded' and status['exit_code']==0)
check('recovery complete durable normal',all(status[k] is True for k in ('output_complete','output_durable','terminal_publication_confirmed'))
      and all(status[k] is False for k in ('automatic_retry','cancelled','timed_out')))
for stream in ('stdout','stderr'):
    row=logs[stream];raw=bytes.fromhex(row['bytes_hex'])
    check('complete '+stream,row['offset']==0 and row['next_offset']==row['size']==len(raw)
          and row['eof'] is True and row['text'].encode()==raw
          and status['log_bytes'][stream]=={'seen':len(raw),'stored':len(raw)}
          and status['log_synced'][stream] is True and status['log_errors'][stream] is None
          and status['log_truncated'][stream] is False)
check('observed health is a separate successful fixed SSH measurement',health['authenticated'] is True
      and health['reachable'] is True and health['status']=='healthy')
check('actual retirement is fresh v1',retired['schema']=='hepta.process-retire-unobserved-result.v1'
      and retired['reused_retirement'] is False)

def directory(name):
    value=json.loads((ROOT/'evidence'/name).read_bytes())
    return json.loads(value['structuredContent']['content'])
old={r['name']:r for r in directory('launch_directory.tool.json')}
current={r['name']:r for r in directory('launch_current_runtime_directory.tool.json')}
sources={}
for name in ('jobs.rs','ssh.rs','launch_retirement.py'):
    raw=(ROOT/'source'/name).read_bytes();oid=hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()
    check('full immutable source '+name,oid==old[name]['sha']==current[name]['sha']
          and len(raw)==old[name]['size']==current[name]['size'])
    sources[name]={**identity(raw),'git_blob':oid,'repository_path':old[name]['path'],
        'read_commit':'22478bbaadce72f3bcc2335bd575e14779ab392c',
        'same_blob_at_main_observed':'ba4ff924efcf02d166394bf6da010631de2f4eac'}
doc=(ROOT/'source/PROCESS_RETIREMENT_COMPATIBILITY.md').read_bytes()
sources['PROCESS_RETIREMENT_COMPATIBILITY.md']={**identity(doc),'read_commit':'22478bbaadce72f3bcc2335bd575e14779ab392c',
    'scope':'repository documentation, not a live installed-service measurement'}

flow=[
 {'stage':'local intent','source':'jobs.rs','function':'start_job_with_policy','lines':[4773,4925],
  'finding':'The durable local identity and full request digest are published before the remote launch call.'},
 {'stage':'operator launch','source':'jobs.rs','function':'launch_record_with_entry','lines':[4414,4512],
  'finding':'The normal operator path uses the fixed helper with a separate 20-second deadline; scientific timeout is a different field.'},
 {'stage':'SSH and JSON','source':'ssh.rs','function':'run_python_json_with_entry / decode_python_json','lines':[567,660],
  'finding':'Configured SSH and a single deadline cover preparation, queueing, transport, helper exit and JSON decode; helper failure details are available in the resulting error.'},
 {'stage':'private remote directory','source':'jobs.rs','function':'PRIVATE_DIRECTORY_CODE / START_CODE','lines':[2420,2530,2581,2655],
  'finding':'Strict private directory traversal and launch lock precede request/runner/backend staging. File API or health success does not test this entire path.'},
 {'stage':'outcome retention','source':'jobs.rs','function':'preserve_launch_outcome','lines':[4275,4319],
  'finding':'Both invalid ACK values and all errors collapse to a generic unknown; original transport or ACK details are not retained in this returned outcome.'},
 {'stage':'same key','source':'jobs.rs','function':'reconcile_retry_allowed / start_job_with_policy','lines':[4344,4360,4809,4868],
  'finding':'Ordinary uncertain operator reuse is observation only; it does not silently submit a replacement.'},
 {'stage':'retirement version','source':'jobs.rs','function':'retain_retirement_outcome','lines':[5199,5240],
  'finding':'This repository version accepts v1 only as reused retirement, and uses v2 for fresh management publications. The actual fresh-v1 ACK therefore cannot identify this version as the deployed service.'}
]
write('SOURCE_BINDINGS.json',sources)
write('SAVED_EVIDENCE_CHECKS.json',{'passed':True,'checks':checks,'new_remote_calls':0,'new_scientific_calls':0})
write('LAUNCH_CHAIN_MAP.json',{'source_scope':'pinned repository, not attested installed service','stages':flow})
contract={'schema':'hepta.launch-diagnostic-proposal.v1','implementation_status':'design_only_not_applied',
 'prerequisite':'Bind the actual installed controller and compiled helper source before applying a production change.',
 'proposed_fields':{'original_job_id':'same existing identity','original_request_digest':'same complete digest',
   'observed_stage':['ssh_prepare','ssh_spawn','ssh_io','helper_exit','json_decode','ack_validation','outcome_publication','unknown'],
   'evidence':'full bounded original transport result or error/ACK artifact, plus bytes/SHA; preserve actual partial extent on interruption',
   'installed_sources':'controller binary/source and compiled helper identity actually observed',
   'logical_outcome':'launch_unknown until positive trusted launch or terminal evidence',
   'automatic_retry':False},
 'unchanged_requirements':['No new key automatically','No credential or SSH policy changes','No weakened private-directory/ACK gate',
   'No false historical no-execution inference','Do not replace returned originals with only a diagnostic label'],
 'not_requested_or_performed':['service modification','runtime rebuild or restart','new launch probe','replay scientific job']}
write('DIAGNOSTIC_CONTRACT.json',contract)
report={'schema':'hepta.saved-launch-channel-readonly-review.v1','status':'DIAGNOSTIC_COMPLETE_SPECIFIC_FIRST_CAUSE_UNDETERMINED',
 'actual_initial_job':first['job']['id'],'actual_recovery_job':new['job']['id'],
 'observed_request_digest':first['job']['request_digest'],'observed_fence':{'bytes':retired['fence_bytes'],'sha256':retired['fence_sha256']},
 'observed_recovery_status':status,'originals':originals,'source_bindings':sources,
 'checks_passed':len(checks),'certain_source_observability_gap':'Generic unknown conflates invalid ACK and transport/helper/JSON errors and drops original detailed outcome at preserve_launch_outcome.',
 'specific_initial_cause':None,'live_installed_source_identity':None,
 'deployment_identity_limit':'Actual fresh v1 retirement is inconsistent with assuming the currently read fresh-v2 API as the live implementation; legacy helper hash names a qualified fence consumer and not necessarily the historically executed helper.',
 'legacy_fixture_read':{'status':'Git API 404 retained','executed':False,'no_guess_or_alternate_source_substitution':True},
 'not_inferred':['The original job never executed','The host was unreachable','An authentication failure',
    'A confirmed private-directory permission error','A confirmed 20-second timeout','Current repository main CI passed',
    'A production patch is already installed'],
 'read_only_scope':{'scientific_replays':0,'service_edits':0,'process_starts':0,'credential_reads':0,'private_target_reads':0},
 'current_T_execution_blocked_by_this_review':False}
write('REPORT.json',report)
text='''# T 启动通道：保存证据与源码审阅\n\n## 结论\n\n当前 T 恢复请求已经正常成功。首个请求仍为历史执行未知；已保存证据不能定位它在 SSH、远端解释器、目录建立、helper 返回或 ACK 校验的哪个阶段发生了问题。可以确定一个源码层诊断缺口：所读 `preserve_launch_outcome` 将无效 ACK 和所有错误统一保存为 `Remote launch outcome unavailable`，未在该结果保留上游具体错误或原 ACK。\n\n## 已观察事实\n\n旧 job `1a2b66a4196-d253-3b4ec` 有本地 durable 身份；首次结果为 `launch_unknown`。同 key 的后续调用 reused=true、retried_launch=false；当次 status/read 报它的远端 job 目录缺失。与此同时 host_health 的固定 SSH 测量成功。这些事实只说明那些观察的结果，不能证明历史未执行。\n\n正式 retire-unobserved 返回 future_original_launch_fenced=true，并明确 historical_execution_outcome=unknown、current_process_quiescence_verified=false、business_effects_reverted=false。随后唯一显式恢复将 key 加 `-launch-recovery-1`；全部其余请求字段逐字相同，完整请求 digest 也相同。新 job `1a2b66db5fe-d253-3b5a2` 获 systemd 正 ACK，终态 succeeded/exit0，完整且 durable 的 stdout/stderr 为 170/0 B。这里没有为诊断新增 START 或读取任何目标。\n\n## 源码说明与适用范围\n\n已逐字读取 pinned `jobs.rs`、`ssh.rs`、`launch_retirement.py` 及 retirement 兼容说明。三份实现的 Git blob 在 read commit `22478bbaadce72f3bcc2335bd575e14779ab392c` 与本次观察到的 main `ba4ff924efcf02d166394bf6da010631de2f4eac` 相同；这只核了这些源文件，不是全仓 CI，也不是线上部署证明。\n\n正常路径先保存本地身份，再进行远端 launch。operator helper 有独立 20 秒 deadline，覆盖编码、排队和 SSH；它不是科学进程的 360 秒工作预算。远端固定 helper 在 request/runner/backend 之前严格验证 state/jobs/job 私有目录并取得 launch lock。单独文件 API 或 host_health 成功不能证明这整个路径成功。缺目录与 helper 在创建目录前失败相容，但也不能排除证据未覆盖的其他历史情形。\n\n另有明确版本边界：实际收到的是 fresh v1 retirement ACK，而所读源码只接受 reused v1、对 fresh 发布使用 v2。兼容文档也明确旧 helper hash 标的是被资格覆盖的消费者，而不是不确定历史 job 的创建 helper。因此不把当前 Git 源直接等同于实际服务，也不据此把已收到的旧版管理回执改判失败。文档提到的旧 fixture 本次 API 返回 404，原错误保留，没有从猜测路径替代。\n\n## 最小后续诊断合同\n\n无需为已完成的 T 再跑启动探测。若以后修正常启动可观测性，先取得实际部署身份；在现有一次调用中保存原 transport result/error 或 ACK 的受界完整原件及具体阶段，再继续给出保守的 unknown。保持原 request/job、严格私有目录和 ACK 准入，不自动换 key，不修改凭据/SSH 设置，不把目录缺失转成“从未执行”。`DIAGNOSTIC_CONTRACT.json` 只是建议，未应用任何生产改动。\n\n所有具体代码范围、完整源身份和实际控制原件见 `SOURCE_BINDINGS.json`、`LAUNCH_CHAIN_MAP.json`、`actual_originals/` 与 `SAVED_EVIDENCE_CHECKS.json`。本审阅不阻塞已成功恢复的 T 或其独立只读验收。\n'''
write('README_ZH.md',text.encode())
allfiles={str(p.relative_to(ROOT)):identity(p.read_bytes()) for p in sorted(ROOT.rglob('*')) if p.is_file()}
write('FILE_MANIFEST.json',{'files':allfiles})
allfiles['FILE_MANIFEST.json']=identity((ROOT/'FILE_MANIFEST.json').read_bytes())
archive=ROOT/'LAUNCH_CHANNEL_REVIEW.zip'
with archive.open('xb') as stream:
    with zipfile.ZipFile(stream,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for name in allfiles:z.writestr(name,(ROOT/name).read_bytes())
with zipfile.ZipFile(archive) as z:
    assert len(z.infolist())==len(allfiles)
    for name,pin in allfiles.items():assert identity(z.read(name))==pin
write('HANDOFF.json',{'schema':'hepta.saved-launch-review-handoff.v1','root':str(ROOT),
    'report':{'path':str(ROOT/'REPORT.json'),**identity((ROOT/'REPORT.json').read_bytes())},
    'archive':{'path':str(archive),**identity(archive.read_bytes()),'members':len(allfiles),'all_SHA_CRC_EOF':True},
    'checks_passed':len(checks),'specific_first_cause_unproved':True,'new_science_or_start_or_service_edits':0})
print(json.dumps({'handoff':identity((ROOT/'HANDOFF.json').read_bytes()),'report':identity((ROOT/'REPORT.json').read_bytes()),
                 'archive':identity(archive.read_bytes()),'members':len(allfiles),'checks_passed':len(checks)},sort_keys=True))
