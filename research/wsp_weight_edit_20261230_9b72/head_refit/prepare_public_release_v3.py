"""Publication-scope correction only. Never load a model or derive terminal Y."""
import copy
import hashlib
import json
from pathlib import Path
import re

B=Path(__file__).resolve().parent
OLD=B/'public_release_v2'
OUT=B/'public_release_v3'
PATH_PATTERN=re.compile(r'/(?:home|workspace|tmp|opt)/[^\s\"\'`,\]\)}]+')
EXCLUDE={'IMAGE_ANCHORS.extracted.public.json','evaluation/RESULT.original.json','prepare_public_release.py','PUBLICATION_MANIFEST.json','README_ZH.md'}
def digest(x):return hashlib.sha256(x).hexdigest()
def encode(x):return (json.dumps(x,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
def pin(raw):return {'bytes':len(raw),'sha256':digest(raw)}
def projected_name(name):
    p=Path(name);stem=p.name.removesuffix('.json')
    for tail in ('.declared.public','.original','.public'):
        if stem.endswith(tail):stem=stem[:-len(tail)];break
    return str(p.with_name(stem+'.public_projection.json'))
def has_path(x):
    if isinstance(x,str):return bool(PATH_PATTERN.search(x))
    if isinstance(x,dict):return any(has_path(k) or has_path(v) for k,v in x.items())
    if isinstance(x,list):return any(has_path(v) for v in x)
    return False

def main():
    assert not OUT.exists(),'Create-only publication correction'
    old_manifest_raw=(OLD/'PUBLICATION_MANIFEST.json').read_bytes()
    old_manifest=json.loads(old_manifest_raw)
    original_records={r['path']:r for r in old_manifest['files']}
    for name,r in original_records.items():assert pin((OLD/name).read_bytes())=={k:r[k] for k in ('bytes','sha256')}
    locators={};private_paths={};records=[];projection_files=[]
    OUT.mkdir()
    def save(name,raw,source_name=None,source_raw=None,kind='byte_identical',changes=None):
        dest=OUT/name;dest.parent.mkdir(parents=True,exist_ok=True)
        with dest.open('xb') as f:f.write(raw)
        record={'path':name,**pin(raw),'publication_kind':kind}
        if source_name is not None:
            record['source_role']=source_name;record['retained_original']=pin(source_raw)
        if changes:record['changes']=changes
        records.append(record)
    def transform(x,source_name,source_pin,pointer='',parent=None):
        if isinstance(x,dict):
            assert not any(PATH_PATTERN.search(k) for k in x),'Private path dictionary key requires explicit treatment'
            return {k:transform(v,source_name,source_pin,pointer+'/'+k,x) for k,v in x.items()}
        if isinstance(x,list):return [transform(v,source_name,source_pin,pointer+'/'+str(i),parent) for i,v in enumerate(x)]
        if not isinstance(x,str):return x
        def replace(match):
            raw=match.group(0);ident='private-locator:'+digest(raw.encode())[:20]
            assert ident not in private_paths or private_paths[ident]==raw
            private_paths[ident]=raw
            row=locators.setdefault(ident,{'locator':ident,'basename':Path(raw).name,'uses':[],'declared_file_pins':[]})
            role=(parent or {}).get('label',(parent or {}).get('relative_path',pointer))
            if not isinstance(role,str):role=pointer
            if PATH_PATTERN.search(role):role=pointer
            use={'source_document_role':source_name,'source_document_sha256':source_pin['sha256'],'field':pointer,'declared_role':role}
            if use not in row['uses']:row['uses'].append(use)
            if isinstance(parent,dict) and isinstance(parent.get('sha256'),str):
                p={k:parent[k] for k in ('bytes','sha256') if k in parent}
                if p not in row['declared_file_pins']:row['declared_file_pins'].append(p)
            return ident+'['+Path(raw).name+']'
        return PATH_PATTERN.sub(replace,x)
    for name,old_record in original_records.items():
        if name in EXCLUDE:continue
        raw=(OLD/name).read_bytes()
        if name.endswith('.json'):
            d=json.loads(raw)
            if has_path(d):
                changed=transform(d,name,pin(raw))
                changed['_public_projection']={'original':pin(raw),'original_document_role':name,
                    'not_original_execution_bytes':True,'original_schema_retained_for_content_interpretation':True,
                    'changed_fields':'Absolute private path strings replaced by locator tokens. Original source/file SHA and numeric scientific values retained.',
                    'original_frozen_protocol_or_result_not_modified':True,'executable_as_original_contract':False}
                target=projected_name(name);save(target,encode(changed),name,raw,'public_projection',['private path strings'])
                projection_files.append({'source_role':name,'public_path':target,'original':pin(raw)})
            else:save(name,raw,name,raw)
        elif name=='G_RESULTS_ZH.md':
            text=raw.decode()
            text=text.replace('发布目录保留冻结源、协议、原结果、全部身份列表和比较；私有 CURRENT、24 个参数 payload、capture、PCM、音频/parquet 与含管理 nonce 的执行收据不入 Git。原件在保管位置保留，没有清理或覆盖。',
                '本公开目录使用明确标记的协议、输入清单和结果投影：删除真实 speech Y 与 image Y 向量，将绝对私有路径改为 basename/角色/原 SHA locator。140组汇总、逐样本MSE、全部比较、计数、generation及50+51输入身份仍保留。原始完整记录、Y向量及原ARM仅保管于私有证据与由root保存的Library证据ZIP；本目录不含这些原件。科学源和冻结协议的原SHA不改，投影另有独立SHA，不能冒充原执行文件。')
            text += '\n## 8. v3 发布范围修订\n\n独立审计在受授权的完整私有原件上完成。这里公布的是已完成审计的结果及明确投影，并非将私有输入重新公开。公共包没有原Y或image向量，不能单凭公开文件独立重算原F；需取得受授权原件。不能通过公开MSE或其他统计重构未获准公开的终值数据。原public_release_v2仅作本地历史保留，不是本次Git发布输入。详见PUBLICATION_SCOPE_CORRECTION.public.json与PRIVATE_LOCATORS.public.json。此次仅修订发布范围，没有新评分、梯度、参数选择或科学重跑。\n'
            save(name,text.encode(),name,raw,'publication_documentation_projection',['publication-scope explanation; no scientific finding changed'])
        else:save(name,raw,name,raw)
    raw=(OLD/'evaluation/RESULT.original.json').read_bytes();result=json.loads(raw);projected=copy.deepcopy(result)
    removed=0
    for arm in projected['arms']:
        for group in arm['splits'].values():
            for method in group['methods']:
                words=method.pop('Y');assert len(words)==64
                removed+=len(words)
                method['private_Y_omitted']={'count':64,'dtype':'float64','sha256':method['identities']['y']['sha256'],
                    'source':'Retained private original result; not reconstructed or published.'}
    assert removed==8960
    projected=transform(projected,'evaluation/RESULT.original.json',pin(raw))
    projected['_public_projection']={'original':pin(raw),'original_document_role':'evaluation/RESULT.original.json',
        'not_original_execution_bytes':True,'raw_speech_Y_words_removed':8960,'raw_image_Y_words_in_original_result':0,
        'per_row_MSE_retained':True,'all_140_method_summaries_retained':True,'all_comparisons_counts_generations_and_50_plus_51_identities_retained':True,
        'private_original_required_for_independent_F_recomputation':True,'original_frozen_result_not_modified':True,'scientific_reexecutions':0}
    save('evaluation/RESULT.public_projection.json',encode(projected),'evaluation/RESULT.original.json',raw,'public_projection',['140 raw Y vectors omitted','absolute private paths replaced where present'])
    projection_files.append({'source_role':'evaluation/RESULT.original.json','public_path':'evaluation/RESULT.public_projection.json','original':pin(raw)})
    # Verify projection preservation structurally, without recalculating any model or terminal.
    for a0,a1 in zip(result['arms'],projected['arms']):
        for split,g0 in a0['splits'].items():
            for m0,m1 in zip(g0['methods'],a1['splits'][split]['methods']):
                assert {k:v for k,v in m0.items() if k!='Y'}=={k:v for k,v in m1.items() if k!='private_Y_omitted'}
    for k in ('counts','original_identities_before','original_identities_after','additional_identities_before','additional_identities_after'):
        assert result[k]==projected[k]
    for k in ('original_identities_before','additional_identities_before'):assert len(projected[k])==(50 if k.startswith('original') else 51)
    locator_doc={'schema':'hepta.head-refit.private-locator-map.public.v1','locators':list(locators.values()),
        'absolute_private_paths_published':False,'role_and_original_document_SHA_preserved':True,
        'file_SHA_available_only_where_declared_in_original_metadata':True,
        'directory_locator_does_not_claim_a_file_content_hash':True}
    save('PRIVATE_LOCATORS.public.json',encode(locator_doc),kind='public_locator_metadata')
    correction={'schema':'hepta.head-refit.publication-scope-correction.v3',
        'prior_package_manifest':pin(old_manifest_raw),'prior_package_status':'local historical draft; not authorized publication input',
        'excluded_private_data':[
            {'source_role':'IMAGE_ANCHORS.extracted.public.json',**pin((OLD/'IMAGE_ANCHORS.extracted.public.json').read_bytes()),'image_Y_words':768,'replacement':'Source report pins and hashes only; original vectors retained privately.'},
            {'source_role':'evaluation/RESULT.original.json',**pin(raw),'speech_Y_words':8960,'replacement':'evaluation/RESULT.public_projection.json'}],
        'excluded_helper':'prepare_public_release.py generated the now-private image extraction; corrected v3 builder replaces it.',
        'projected_documents':projection_files,'raw_Y_values_or_encoded_raw_vectors_published':False,
        'private_originals_for_root_Library_evidence_zip':True,'independent_scientific_audit_performed_on_private_originals':True,
        'public_without_original_Y_cannot_independently_recompute_F':True,'no_reconstruction_of_unpublished_data':True,
        'frozen_original_sources_protocols_results_unchanged':True,'new_scientific_execution':False,
        'new_model_forwards':0,'new_gradients':0,'new_hyperparameter_selection':0}
    save('PUBLICATION_SCOPE_CORRECTION.public.json',encode(correction),kind='publication_scope_correction')
    readme='''# G：末层修复负结果的公开投影（v3）

先读 [G_RESULTS_ZH.md](G_RESULTS_ZH.md)。direct在全部16个非TRAIN组合中输给静音与常量；24次写回和恢复、2080批回放已完成，未采用候选。此包仅修订发布范围，不重做科学。

## 私有原件与公共投影

原image_Y/speech_Y向量、原ARM及完整G执行记录留在私有证据，由root另存受授权Library证据ZIP。公开包不包含原Y、image向量、checkpoint、payload、capture、PCM、音频/parquet或管理nonce。逐样本MSE按本次允许范围保留。

[RESULT.public_projection.json](evaluation/RESULT.public_projection.json)保留全部140组汇总、MSE、对比、计数、generation、50+51原身份和原结果SHA，删除8960个speech Y。12个image边际768个Y没有公开替代向量。公共包没有原Y，不能独立重算原F；需取得受授权原件。不得借公开MSE或统计重构未公开终值。

绝对私有路径在JSON中替换为非可执行locator，basename、角色、原文件SHA（原声明中存在时）和原文档SHA映射保留于 [PRIVATE_LOCATORS.public.json](PRIVATE_LOCATORS.public.json)。目录locator没有凭空编造内容SHA。带public_projection文件名及_public_projection字段的文件均非原执行字节；其原协议/源/result SHA仍指原件，发布投影另有SHA，不能冒充冻结科学契约。

科学.py源按原字节保留，允许含部署路径参数字符串；运行它们需要受授权原件。特别是review_head_eval.py的完整独审已在私有原件上完成，其已完成审计结果保留；不要把公共投影当作可通过原SHA门槛的执行输入。旧idempotency key不可重放。

全部140组CSV、20行direct比较、四份完整数值诊断、旧v1/新v2资格和最终推导/独审保留。qualification_v1的类型边界在任何真实求解前修复；真实求解仅用v2。原E标量224批计划未执行；G是独立一次TRAIN求解与一次2080批实际回放。

## 来源与暴露边界

external_preparation包括代码、固定41tap FIR系数、资格、源/成员元数据及准备结果；不含音频数据或transcript。来源：LibriSpeech dummy revision 5be91486e11a2d616f4ec5db8d3fd248585ac07a，https://huggingface.co/datasets/hf-internal-testing/librispeech_asr_dummy 。LibriSpeech由Vassil Panayotov、Guoguo Chen、Daniel Povey、Sanjeev Khudanpur发布，CC BY 4.0，https://www.openslr.org/12 。固定64条同speaker1272，当前checkpoint谱系未见，项目历史核对不完整；不能称无条件pristine总体测试。

## 证据目录

- [全部140行](evaluation/G_QUALITY_140_ROWS.csv)、[direct20行](evaluation/G_DIRECT_COMPARISON_20_ROWS.csv)。
- [已完成的原件独立审计](evaluation/INDEPENDENT_RESULT_REVIEW.public.json)。
- [费用](COST_LEDGER.public.json)、[修订历史](FAILURE_AND_REVISION_HISTORY.public.json)。
- [本次发布范围修正](PUBLICATION_SCOPE_CORRECTION.public.json)、[发布清单](PUBLICATION_MANIFEST.json)。

旧public_release_v2仅本地历史保留，不能作为本次Git发布输入。v3清单对每项公开文件记录原角色、原SHA及公开SHA；被排除私有文件只列原件pin。没有修改冻结科学源/协议/原结果，没有新增前向、梯度或参数选择。
'''
    save('README_ZH.md',readme.encode(),kind='publication_documentation_projection')
    builder=Path(__file__).read_bytes()
    save('prepare_public_release_v3.py',builder,'publication_scope_correction_builder',builder)
    # Public manifest contains roles and hashes, never private absolute paths.
    manifest={'schema':'hepta.head-refit.publication-manifest.v3','prior_v2_manifest':pin(old_manifest_raw),
        'files':records,'file_count_excluding_manifest':len(records),'bytes_excluding_manifest':sum(r['bytes'] for r in records),
        'scope':'Explicit result/protocol/input projections plus exact scientific source and public aggregate evidence.',
        'all_140_method_summaries_preserved':True,'all_51_additional_and_50_original_identity_records_preserved':True,
        'raw_Y_vectors_published':False,'private_absolute_paths_in_metadata_published':False,
        'exact_scientific_source_copies_may_retain_deployment_path_parameter_strings':True,
        'frozen_originals_unchanged':True,'private_originals_required_to_recompute_F':True,'new_science_calls':0}
    save('PUBLICATION_MANIFEST.json',encode(manifest),kind='publication_manifest')
    # Schema/custody checks only. No terminal or quality recomputation.
    for record in records:
        p=OUT/record['path'];assert pin(p.read_bytes())=={k:record[k] for k in ('bytes','sha256')}
        if p.suffix=='.json':
            d=json.loads(p.read_bytes());assert not has_path(d),record['path']
            def no_raw_y(x):
                if isinstance(x,dict):
                    for k,v in x.items():
                        assert not (k in ('Y','image_Y','speech_Y','continuation') and isinstance(v,(dict,list))),record['path']
                        no_raw_y(v)
                elif isinstance(x,list):
                    for v in x:no_raw_y(v)
            no_raw_y(d)
    assert not (OUT/'evaluation/RESULT.original.json').exists() and not (OUT/'IMAGE_ANCHORS.extracted.public.json').exists()
    # Preserve a private inventory for the parent's separately authorized Library evidence ZIP.
    private_items=[]
    for item in projection_files:
        p=OLD/item['source_role']
        private_items.append({'role':item['source_role'],'local_path':str(p),'original':pin(p.read_bytes())})
    p=OLD/'IMAGE_ANCHORS.extracted.public.json';private_items.append({'role':'private_image_Y_extraction','local_path':str(p),'original':pin(p.read_bytes())})
    source_dir=Path('/workspace/scratch/c072924da547/research/speech_constant_decoder_feasibility/upstream_results')
    declarations=json.loads((B/'STAGE_A_INPUTS.json').read_bytes())
    for arm in declarations['arms']:
        declaration=arm['arm_record'];p=source_dir/Path(declaration['relative_path']).name;raw_arm=p.read_bytes()
        assert pin(raw_arm)=={k:declaration[k] for k in ('bytes','sha256')}
        private_items.append({'role':'original_ARM/'+arm['arm'],'local_path':str(p),'original':pin(raw_arm)})
    private_inventory={'schema':'hepta.head-refit.private-publication-evidence-inventory.v1','files':private_items,
        'private_locator_to_actual_path':private_paths,'public_git_eligible':False,'science_reexecuted':False,
        'purpose':'Only for root private Library evidence packaging. Never copy this inventory into the public package.'}
    with (B/'PRIVATE_EVIDENCE_INVENTORY.v3.private.json').open('xb') as f:f.write(encode(private_inventory))
    print(json.dumps({'directory':str(OUT),'files':len(list(OUT.rglob('*'))),'regular_files':len([p for p in OUT.rglob('*') if p.is_file()]),
        'bytes':sum(p.stat().st_size for p in OUT.rglob('*') if p.is_file()),'manifest':pin((OUT/'PUBLICATION_MANIFEST.json').read_bytes()),
        'projection_files':len(projection_files),'private_locator_count':len(locators),'private_inventory':'PRIVATE_EVIDENCE_INVENTORY.v3.private.json',
        'raw_Y_vectors_published':False,'private_metadata_paths_published':False,'new_scientific_calls':0}))
if __name__=='__main__':main()
