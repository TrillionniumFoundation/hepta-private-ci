"""Archive the completed task and explicit public scalar/source allowlist."""
from pathlib import Path
import hashlib
import json
import shutil
import zipfile

R=Path(__file__).resolve().parents[1]
WORK=R.parent
OUT=WORK/'b49_matched_deliverables'

def pin(p):
    b=p.read_bytes();return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def save(p,o):
    with p.open('x') as f:json.dump(o,f,sort_keys=True,indent=2);f.write('\n')

def main():
    OUT.mkdir()
    review=WORK/'pocket4_audit/b49_matched_protocol_review'
    aux=WORK/'neuron_audit/b49_math_aux_review'
    reviewed=json.loads((review/'INDEPENDENT_EXECUTION_REVIEW.json').read_bytes())
    if reviewed['status']!='PASS' or reviewed['both_candidates_rejected'] is not True:raise ValueError('wrong posterior state')
    public=OUT/'public';shutil.copytree(R/'publication_admitted',public)
    names=['SCALAR_COMPARISON.json','EXECUTION_ARTIFACT_MANIFEST.json','SCIENCE_LAUNCH_INTENT.json',
        'GIT_PREREGISTRATION_RECEIPT.json','Hepta_B49_Matched_Interval_Actual_20261221_4f65_ZH.md',
        'preparation_scripts/summarize_completed.py','preparation_scripts/package_actual.py']
    for n in names:
        d=public/n;d.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(R/n,d)
    for n in ['INDEPENDENT_EXECUTION_REVIEW.json','POST_EXECUTION_REPORT_ZH.md',
              'postexecution/PROTOCOL_FROZEN.json','postexecution/verify_saved_endpoints.py','postexecution/execution_v1/RESULT.json']:
        d=public/'independent_review'/n;d.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(review/n,d)
    (public/'README.md').write_text('''# B49真正同目标对照：已完成，两个候选均拒绝\n\n唯一科学key已终态并通过独立后验。直接臂J=6.1745825691e-6，低于BP1000的8.0626802203e-6；动作正确数却为2218对2222，均低于baseline2267。直接臂55个保护状态失败，BP50个；两者原盒/full196 R4通过也不能覆盖质量拒绝。\n\n本次1次Clarabel（33迭代）、1000次真实反传、2个唯一末点、6864次原头评价。parent+children CPU21.063454秒，至父回执wall22.311974秒，另有准备/安装/独审成本。不重跑、不部署、不改标签/预算，不称OOS/NDU提升或作者GPT搜索复现。\n\n完整解释见Hepta_B49_Matched_Interval_Actual_20261221_4f65_ZH.md，机器可读结果见SCALAR_COMPARISON.json。执行前协议在474d1741588c9faebf4e96bdcb40ab94a37d657b预先提交。旧待审版本和两项控制链修订保留，最终使用PROTOCOL_FROZEN.json；历史协议不适用于当前源码。\n\nGit只保留源码/协议/身份/标量与无权重审查。实际checkpoint、H、逐样本输出和完整审查原件在Library私包，入口见LIBRARY_RETENTION.json。约893MB安装闭包保存逐文件身份和官方来源，未重复打包为运行环境镜像。\n''')
    pubfiles=[{'path':str(p.relative_to(public)),**pin(p)} for p in sorted(public.rglob('*'))
              if p.is_file() and p.name!='PUBLICATION_MANIFEST.json']
    (public/'PUBLICATION_MANIFEST.json').write_text(json.dumps({'status':'COMPLETE_BOTH_PROTECTION_REJECTED',
        'files':pubfiles,'checkpoint_or_row_features_public':False,'preregistered_commit':'474d1741588c9faebf4e96bdcb40ab94a37d657b'},sort_keys=True,indent=2)+'\n')
    report=OUT/'Hepta_B49_Matched_Interval_Actual_20261221_4f65_ZH.md'
    shutil.copyfile(R/report.name,report)
    private=[]
    directories=['source','inputs','common_inputs','common_inputs_v2','qualification','execution_v1',
        'preparation_revisions','preparation_scripts','historical_environment','library_inputs']
    paths=[p for p in R.iterdir() if p.is_file()]
    paths += [p for name in directories for p in (R/name).rglob('*') if p.is_file()]
    paths += [p for p in (R/'dependencies').iterdir() if p.is_file()]
    for p in sorted(set(paths)):
        name=str(p.relative_to(R))
        if '__pycache__' in p.parts or p.suffix=='.pyc' or name=='library_inputs/MATERIALIZE_TRANSFER.private.json':continue
        private.append(('task/'+name,p))
    for label,base in [('independent_review',review),('geometry_aux_review',aux)]:
        private += [(label+'/'+str(p.relative_to(base)),p) for p in sorted(base.rglob('*'))
                    if p.is_file() and '__pycache__' not in p.parts and p.suffix!='.pyc']
    manifest={'scientific_key':'wsp4f65-b49-matched-interval-20261221-v1',
        'files':[{'path':n,**pin(p)} for n,p in private],
        'excludes':['installed dependency binaries and downloaded wheels','expired materialize signed transfer token','runtime pycache'],
        'original_private_input_zip_included_byte_exact':True,'whole_machine_environment_image':False,
        'scientific_execution_repeated_for_packaging':False}
    save(OUT/'PRIVATE_PACKAGE_MANIFEST.json',manifest)
    archive=OUT/'Hepta_B49_Matched_Interval_Actual_20261221_4f65.private.zip'
    with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for n,p in private:z.write(p,n)
        z.write(OUT/'PRIVATE_PACKAGE_MANIFEST.json','PRIVATE_PACKAGE_MANIFEST.json')
    with zipfile.ZipFile(archive) as z:
        if z.testzip() is not None:raise ValueError('zip CRC failure')
        for item in manifest['files']:
            b=z.read(item['path'])
            if len(b)!=item['bytes'] or hashlib.sha256(b).hexdigest()!=item['sha256']:raise ValueError('zip member changed')
    result={'archive':{'path':str(archive),**pin(archive)},'report':{'path':str(report),**pin(report)},
        'private_files':len(private),'public_files_before_Library_pointer':len(pubfiles)+1,
        'whole_archive_CRC_and_member_SHA_readback':True,'new_scientific_calls':0}
    save(OUT/'PACKAGE_READBACK.json',result);print(json.dumps(result,sort_keys=True))

if __name__=='__main__':main()
