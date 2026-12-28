"""Explicit scalar/code publication allowlist; no model or scientific execution."""
from pathlib import Path
import hashlib,json

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
OUT=HERE/'public'
VALUE=ROOT/'owner_inputs/b49_fixed177_value_preparation'

def add(source,name):
    raw=source.read_bytes()
    if source.is_symlink() or len(raw)>1<<20:raise ValueError('unexpected publication input')
    target=OUT/name;target.parent.mkdir(parents=True,exist_ok=True)
    with target.open('xb') as f:f.write(raw)
def main():
    OUT.mkdir(exist_ok=False)
    names=['Hepta_B49_Fixed177_Value_Comparison_20261221_4f65_ZH.md','Hepta_B49_Fixed177_Value_Comparison_20261221_4f65.svg','Hepta_B49_Fixed177_Value_Comparison_20261221_4f65.png','REPORT_FACTS.json','LIBRARY_RETENTION.json','PRIVATE_PACKAGE_RESULT_V1.json']
    for n in names:add(HERE/n,n)
    for n in ['build_b49_value_figures.py','B49_VALUE_FIGURE_DATA.json','FIGURE_RENDER_RECEIPT.json','prepare_report_facts.py','write_b49_value_report.py','report_body_ZH.md','FACT_EXTRACTION_RECEIPT.json']:
        add(HERE/n,'plots_and_report_source/'+n)
    for n in ['PROTOCOL_FROZEN.json','METHOD_FOR_REVIEW_ZH.md','BELIEF_VALUE_GEOMETRY_ZH.md','FOUR_CASE_DIAGNOSTIC_METHOD.json','HIDDEN_CAPTURE_AMENDMENT_ZH.md','BP4_R3_REPRESENTATION_COMPARISON.json','ROOT_FINAL_ADMISSION.json','IDENTITY_AMENDMENT_FROZEN.json','REUSED_SOURCE_PROVENANCE.json','REUSED_SOURCE_PROVENANCE_V2.json','PREPARATION_RECEIPT.json','PREPARATION_V2_RECEIPT.json']:
        add(VALUE/n,n)
    protocol=json.loads((VALUE/'PROTOCOL_FROZEN.json').read_bytes())
    for n,pin in protocol['source_pins'].items():
        src=Path(pin['path']);b=src.read_bytes()
        assert len(b)==pin['bytes'] and hashlib.sha256(b).hexdigest()==pin['sha256']
        add(src,'source/'+n)
    for n in ['prepare_contract.py','check_controls_and_summaries.py','diagnose_saved_cases_once.py','qualify_model_context_once.py','qualify_model_context_v2_once.py']:
        add(VALUE/n,'preparation_source/'+n)
    for n in ['identity_v1/RESULT.json','identity_v2/RESULT.json','control_preflight_v1/RESULT.json','control_preflight_v2/RESULT.json']:
        add(VALUE/n,'preparation_receipts/'+n)
    rev=ROOT/'research_literature/b49_fixed177_protocol_review'
    for n in ['INDEPENDENT_REVIEW_V2.json','INDEPENDENT_EXECUTION_REVIEW.json','REVIEW_C4F6_ZH.md','PARENT_SCHEMA_PURE_RESULT.json','check_parent_schema_pure.py','PIN_REVIEW_C4F6.json','PIN_REVIEW_B0F1.json','postexecution/PRECLAIM_FAILED_V1_TOOL_RECEIPT.json','postexecution/revision_v2/PROTOCOL_FROZEN.json','postexecution/revision_v2/review_saved_value_once.py','postexecution/revision_v2/independent_value_checks.py','postexecution/revision_v2/independent_summary.py','postexecution/revision_v2/execution_v1/RESULT.json']:
        add(rev/n,'independent_value_review/'+n)
    for n in ['frozen_value_core.py','joint_deploy.py','joint_task.py','legacy_task.py']:
        add(rev/n,'upstream_source/'+n)
    identity=ROOT/'pocket4_audit/b49_fixed177_identity_review'
    for n in ['REPORT_ZH.md','review_model_identity.py','execution_v1/INDEPENDENT_REVIEW.json']:
        add(identity/n,'independent_identity_review/'+n)
    four=ROOT/'pocket4_audit/b49_four_case_review'
    for n in ['GZIP_WORLD_READ_ONLY.diff','review_saved_four.py','execution_v1/INDEPENDENT_REVIEW.json','execution_v1/VERIFIER_V1.py','execution_v2/INDEPENDENT_REVIEW.json','execution_v2/VERIFIER_V2.py']:
        add(four/n,'independent_four_case_review/'+n)
    aux=ROOT/'neuron_audit/belief_geometry_aux_review'
    for n in ['INDEPENDENT_MATH_REVIEW_ZH.md','SOURCE_BINDING.json']:
        add(aux/n,'independent_geometry_review/'+n)
    add(ROOT/'owner_inputs/completed_torch_cache_release_20261221/RELEASE_RECEIPT.json','REGENERABLE_TORCH_CACHE_RELEASE_RECEIPT.json')
    add(HERE/'presentation_revisions/private_plan_metadata_failure_v2.json','publication_failures/private_plan_metadata_failure_v2.json')
    readme='''# B49 完整三臂固定177价值比较：完成，两个编辑末点仍拒绝

直接参数程序在完全相同的2271行区间目标上，比真实 Adam1000 得到低23.418%的存储后损失；原保护失败却为55与50，均未获准晋级。此次固定三份既存末点运行完整 Actor、两条冻结律和完整有限图价值：Direct 相对BP4的根均值下降，BP根均值略升，但两者都保留大量逐根/逐状态损失。

完成230952个完整Actor状态、1062个精确DP、461904次状态更新；基线同次捕获76984条H48，不加额外前向。独立后验核所有保存argmax、Bellman等式、三pair七来源分层和7082528个非B输出字。四个已曝光病例另有独立后验；原失败和修复版本在私包完整保留。

本目录只发布原字源码/协议、标量、图、数学范围和无权重审查。完整模型、H48、逐状态原始输出、原输入和全部审查原件在LIBRARY_RETENTION.json所列唯一私包。包含3071个原文件；大型可再生安装依赖不重复打包。

研究范围：全部177世界已曝光，无新OOS或盲样本；这里是固定有限图任务价值，不能当作真实交易收益。两个提交分支不等同于交易Call/Put。没有新参数搜索、重复训练、部署、原生owner晋级或main合并。

报告见 Hepta_B49_Fixed177_Value_Comparison_20261221_4f65_ZH.md；图与标量同目录。plots_and_report_source 只读保存标量即可画图。历史科学源码保留旧路径/唯一key供审查，不应再次消费旧key；任何新科学重演须另冻结输入、环境、预算与审查。

![B49 stored proxy loss, full value, regressions and WAIT boundary](Hepta_B49_Fixed177_Value_Comparison_20261221_4f65.png)
'''
    (OUT/'README.md').write_text(readme)
    add(Path(__file__),'publication_source/prepare_publication_once.py')
    files=[]
    for p in sorted(OUT.rglob('*')):
        if not p.is_file():continue
        b=p.read_bytes();name=str(p.relative_to(OUT))
        if p.suffix not in ['.py','.json','.md','.svg','.png','.diff']:raise ValueError('unapproved publication suffix')
        files.append({'path':name,'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest(),'git_blob_sha1':hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()})
    manifest={'schema':'hepta.b49-fixed177.publication-whitelist.v1','files':files,'file_count':len(files),'total_bytes':sum(x['bytes'] for x in files),'private_weights_and_H48_published':False,'private_per_state_scientific_outputs_published':False,'both_candidates_rejected':True,'new_scientific_calls':0,'repository':'TrillionniumFoundation/hepta-private-ci','branch':'research/wsp-b49-matched-ready-20261221-4f65','parent_observed':'c1c6e7c7af9ef8d42796aff7fd420640620d586f','destination':'qualification/wsp_b49_fixed177_value_20261221_4f65'}
    raw=(json.dumps(manifest,sort_keys=True,indent=2)+'\n').encode()
    (OUT/'PUBLICATION_MANIFEST.json').write_bytes(raw)
    (HERE/'PUBLICATION_MANIFEST.json').write_bytes(raw)
    print(json.dumps({'files_before_manifest':len(files),'bytes_before_manifest':manifest['total_bytes'],'manifest_sha256':hashlib.sha256(raw).hexdigest(),'new_scientific_calls':0}))

if __name__=='__main__':main()
