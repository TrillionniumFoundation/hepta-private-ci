"""Preserve the completed one-shot necessary-outer diagnosis; no solver calls."""
from pathlib import Path
from fractions import Fraction
import hashlib,json,os,resource,signal,time,zipfile

START=time.monotonic(); CPU=time.process_time()
resource.setrlimit(resource.RLIMIT_CPU,(20,20))
resource.setrlimit(resource.RLIMIT_AS,(536870912,536870912))
signal.signal(signal.SIGALRM,lambda *_:(_ for _ in ()).throw(TimeoutError('preservation wall30')))
signal.alarm(30)
ROOT=Path(__file__).parent
EXEC=Path('/tmp/wsp601614-closed2272-independent-outer-lp-execution-20261218-v1')
def sha(raw): return hashlib.sha256(raw).hexdigest()
def rawwrite(path,raw):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('xb') as f: f.write(raw); f.flush(); os.fsync(f.fileno())
def encoded(obj): return (json.dumps(obj,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
def write(path,obj): rawwrite(path,encoded(obj))
def pin(path):
    raw=path.read_bytes(); return {'path':str(path),'bytes':len(raw),'sha256':sha(raw)}
def fr(obj): return Fraction(int(obj['numerator']),int(obj['denominator']))

P=json.loads((ROOT/'PROTOCOL_FROZEN.json').read_bytes())
Q=EXEC/'output'
result=json.loads((Q/'RESULT.json').read_bytes())
certificate=json.loads((Q/'EXACT_SEPARATION_CERTIFICATE.json').read_bytes())
receipt=json.loads((EXEC/'EXECUTION_RECEIPT.json').read_bytes())
manifest=json.loads((Q/'OUTPUT_MANIFEST.json').read_bytes())
assert result['counts']['new_LP_solver_calls']==result['counts']['completed_LP_returns']==1
assert result['counts']['new_QP_solver_calls']==result['counts']['new_Actor']==0
assert result['status']=='FIXED_LABELS_F32_WITHIN_ORIGINAL_RADIUS_INFEASIBLE_PROVED'
assert receipt['exit_code']==0 and receipt['error'] is None
assert certificate['fixed_labels_F32_original_radius_infeasible_proved']
assert fr(certificate['exact_separation_margin'])>0
assert len(certificate['positive_indices'])==len(certificate['positive_weights'])==99
for item in manifest['files']:
    raw=(Q/item['path']).read_bytes()
    assert (len(raw),sha(raw))==(item['bytes'],item['sha256'])
for name in ('FROZEN_SOURCE_LIBRARY_RECEIPT.json','REVIEWED_LAUNCH_LIBRARY_RECEIPT.json'):
    r=json.loads((ROOT/name).read_bytes())
    s=r['response']['structuredContent']; path=Path(r['request']['file'])
    assert s['status']=='succeeded' and path.stat().st_size==s['file_size_bytes']
    os.setxattr(path,'user.library-file-id',s['library_file_id'].encode())
    os.setxattr(path,'user.library-file-version',str(s['current_version_number']).encode())
    assert os.getxattr(path,'user.library-file-id').decode()==s['library_file_id']

cost={
 'schema':'hepta.closed2272-independent-outer-observed-cost.v1',
 'counts':result['counts'], 'LP_return_status':result['LP_return']['status'],
 'LP_iterations':result['LP_return']['nit'],
 'LP_run_wall_seconds':result['LP_return']['wall_seconds'],
 'phase_I_objective_is_not_the_proof':True,
 'worker_CPU_at_result_seconds':result['CPU_seconds'],
 'worker_wall_at_result_seconds':result['wall_seconds'],
 'child_total_CPU_seconds':receipt['child_CPU_seconds'],
 'child_total_wall_seconds':receipt['wall_seconds'],
 'child_maxrss_KiB':receipt['child_maxrss_KiB'],
 'supervisor_CPU_seconds':receipt['supervisor_CPU_seconds'],
 'exact_positive_support_count':len(certificate['positive_indices']),
 'exact_separation_margin':certificate['exact_separation_margin'],
 'separation_margin_decimal_display_only':float(fr(certificate['exact_separation_margin'])),
 'normal_is_not_claimed_exact_zero':any(fr(v)!=0 for v in certificate['summed_normal']),
 'no_model_parameter_selected_or_written':True,
 'no_feasible_primal_model_used':True,
 'prior_QP_kSolveError_and_prior_conditional_LP_zero_unchanged':True,
 'scope':certificate['scope'],
 'independent_root_verification_pending_at_preservation':True,
 'no_automatic_retry_or_additional_multiplier_search':True,
}
write(ROOT/'RESULT_COST_AND_SCOPE.json',cost)
readme='''# 新 2272 固定标签：实际 F32 在原 R4 预算内不可实现\n\n本次是独立冻结的必要外域诊断（协议 7315651d…55c783）。原凸 QP 的 kSolveError、其未执行的条件 LP 与旧 2241 证明保持原样。唯一 HiGHS-ds Phase-I 调用正常返回，596 次迭代，LP 用时 1.1373 秒。LP 目标值本身不作为不可行证明。\n\n从这一次返回的边际量按预先固定规则取非负权重，原始 Fraction 系统的 99 个正支持给出 B−upper(ρ||Aᵀλ||)>0。精确正分离量保存在原证书，十进制显示约 0.012739。该证据排除了同时满足新 2272 固定标签、原 H/B/终端及完整 196 头参数到 R 的 L2≤4 预算的实际有限 F32 Q147。它没有排除其它共同安全策略、改变 Belief 或状态表示、其它半径，或全局根价值修复。法向量很小但不是精确零，不能据此宣布无界实数问题不可能。\n\n实际 child CPU 10.956838 秒，墙钟 12.259109 秒，RSS 171944 KiB；新 Actor、head forward、value/Boolean DP、梯度、native、世界和 checkpoint 全为 0，原 BP4 保持。所有目标均已曝光，不构成泛化结果。\n\n完整私有归档保存原 19 输入、完整源/协议/双审、必要系统、实际 LP 数值模型、返回边际量、原始回执与失败来源。公开载荷排除模型/H/数值 NPZ；独立根验证在本次归档时尚待完成，不能把后续复核写成启动前资格。\n'''
rawwrite(ROOT/'RESULT_README_ZH.md',readme.encode())

public=ROOT/'public_result'; public.mkdir()
public_files=[]
def copy_public(name,raw):
    rawwrite(public/name,raw)
    public_files.append({'path':name,'bytes':len(raw),'sha256':sha(raw)})
frozen=json.loads((ROOT/'FROZEN_BUNDLE_MANIFEST.json').read_bytes())
for item in frozen['files']:
    raw=(ROOT/item['path']).read_bytes()
    assert (len(raw),sha(raw))==(item['bytes'],item['sha256'])
    copy_public('frozen/'+item['path'],raw)
controls=('FROZEN_BUNDLE_MANIFEST.json','ROOT_EXECUTION_REVIEW.json','HIA_STATIC_REVIEW.json',
 'EXECUTION_ACCEPTANCE.json','UNIQUE_SCIENTIFIC_REQUEST.json','UNIQUE_LAUNCH_TOOL_RECEIPT.json',
 'FROZEN_SOURCE_LIBRARY_RECEIPT.json','REVIEWED_LAUNCH_LIBRARY_RECEIPT.json',
 'LIBRARY_XATTR_VERIFICATION.json','REVIEWED_LAUNCH_MANIFEST.json','RESULT_COST_AND_SCOPE.json',
 'RESULT_README_ZH.md','preserve_completed.py')
for name in controls: copy_public(name,(ROOT/name).read_bytes())
for path in sorted(EXEC.rglob('*')):
    if path.is_file() and path.suffix!='.npz':
        copy_public('execution/'+str(path.relative_to(EXEC)),path.read_bytes())
write(ROOT/'PUBLIC_FILES_BEFORE_LIBRARY.json',{'files':public_files,
 'private_models_H_numerical_input_and_raw_marginals_npz_excluded':True})

entries={}
for item in frozen['files']: entries['preparation/'+item['path']]=(ROOT/item['path']).read_bytes()
for name in controls: entries['control/'+name]=(ROOT/name).read_bytes()
for path in sorted(EXEC.rglob('*')):
    if path.is_file(): entries['execution/'+str(path.relative_to(EXEC))]=path.read_bytes()
for name,item in P['inputs'].items():
    raw=Path(item['path']).read_bytes()
    assert (len(raw),sha(raw))==(item['bytes'],item['sha256'])
    entries['private_inputs/'+name+'/'+Path(item['path']).name]=raw
allmanifest={'schema':'hepta.closed2272-independent-outer-complete-evidence.v1',
 'files':[{'path':name,'bytes':len(raw),'sha256':sha(raw)} for name,raw in sorted(entries.items())],
 'new_scientific_calls_in_preservation':0,
 'original_protocol_sha256':sha((ROOT/'PROTOCOL_FROZEN.json').read_bytes())}
entries['ALL_EVIDENCE_MANIFEST.json']=encoded(allmanifest)
archive=ROOT/'Hepta_Closed2272_Independent_Necessary_Outer_Proof_Complete_Evidence_20261218.private.zip'
with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
    for name,raw in sorted(entries.items()):
        info=zipfile.ZipInfo(name,(2026,12,18,0,0,0))
        info.compress_type=zipfile.ZIP_DEFLATED;info.external_attr=0o600<<16
        z.writestr(info,raw)
with zipfile.ZipFile(archive) as z:
    assert set(z.namelist())==set(entries)
    for name,raw in entries.items(): assert z.read(name)==raw
signal.alarm(0)
answer={'archive':pin(archive),'archive_contents':len(entries)-1,
 'original_output_files_verified':len(manifest['files']),
 'public_contents_before_Library_receipt':len(public_files),'public_directory':str(public),
 'CPU_seconds':time.process_time()-CPU,'wall_seconds':time.monotonic()-START,'new_science':0}
write(ROOT/'COMPLETE_ARCHIVE_RECEIPT.json',answer)
print(json.dumps(answer,sort_keys=True))
