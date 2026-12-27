"""Snapshot completed scale evidence; never train or open record arrays."""
import csv,hashlib,json,runpy,shutil,tarfile
from pathlib import Path
ROOT=Path('/home/alex/hcsn_stem49878/prediction_residual_results')
SOURCE=Path('/home/alex/hcsn_stem49878/prediction_residual_scale_extension_v1')
def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def read(p):
    return json.loads(Path(p).read_text())
def save(stage,files,report,readme):
    out=ROOT/stage
    if out.exists():raise FileExistsError(str(out))
    out.mkdir()
    for name,path in files.items():shutil.copyfile(path,out/name)
    (out/'STAGE_REPORT.json').write_text(json.dumps(report,indent=2,ensure_ascii=False,allow_nan=False)+'\n')
    (out/'README_ZH.md').write_text(readme+'\n')
    src=out/'source';src.mkdir()
    for name in ('aggregate_scale_v2.py','initial_reference.py','pilot_resource.py','PROTOCOL_ZH.md','stage_scale_receipts.py'):
        shutil.copyfile(SOURCE/name,src/name)
    manifest=dict(schema='hepta.hcsn.scale-evidence-snapshot.v1',complete_scope=report['complete_scope'],raw_records_or_features_included=False,
        files=[dict(path=str(p.relative_to(out)),sha256=sha(p),bytes=p.stat().st_size) for p in sorted(out.rglob('*')) if p.is_file()])
    (out/'SOURCE_MANIFEST.json').write_text(json.dumps(manifest,indent=2,ensure_ascii=False)+'\n')
    archive=out.with_suffix('.tar.gz')
    with tarfile.open(archive,'w:gz') as stream:stream.add(out,arcname=out.name)
    return dict(directory=str(out),manifest_sha256=sha(out/'SOURCE_MANIFEST.json'),archive=str(archive),archive_sha256=sha(archive),archive_bytes=archive.stat().st_size,files=len(manifest['files']))
def run():
    assert sha(SOURCE/'aggregate_scale_v2.py')=='3a56ad7e5e647b6af7da1838054d5e7a7ad0d8f0e07388d27d5e1ae1e22a162a'
    helper=runpy.run_path(str(SOURCE/'aggregate_scale_v2.py'))
    result,files=helper['phase'](ROOT/'paired_0p5b_selected64_v1','0.5B')
    result['complete_scope']='Complete 0.5B residual all and exact-step0 pair, full 135-dev GPU qualification; not yet full three-scale comparison.'
    a=result['development_metrics']['all_residual'];b=result['development_metrics']['initial_body_residual']
    text=('# 0.5B 残差双体完整阶段快照\n\n完整 5404 窗口、两组 TRAIN 时间折选参和真实权重已完成，全部135个dev窗口GPU重跑通过，隐藏特征/decoder误差均为0。仅两组 Prediction 的8196个元素分别改变，各自246个其他张量逐位保持。\n\n'
        f"已编辑主体标准化MSE {a['mse']:.12f}，原始MSE {a['raw_mse']:.12f} bp²；初始化主体分别 {b['mse']:.12f} / {b['raw_mse']:.12f}。两组均由TRAIN时间折选ridge1，主体稳定增益未成立。\n\n"
        '完整24候选、基线、MAE、逐坐标、实际成本及所有模型路径/SHA在STAGE_REPORT.json及原始收据内。dev仅用于本阶段选择后的评价；上游父checkpoint曾用dev选择，CV共享父归一化/表示，因此为conditional retrospective。未读取test或其他未来评分。此快照不是整个三尺度阶段的完成声明。\n')
    outputs=[save('delivery_stage_500m_v1',files,result,text)]
    root=ROOT/'paired_1b_selected64_v1';folder=root/'fit/all'
    selection,report,material=map(read,[folder/'selection.json',folder/'report.json',folder/'materialization.json'])
    assert report['selection_sha256']==sha(folder/'selection.json') and report['patch_sha256']==sha(folder/'head_patch.npz')
    assert selection['selected']==report['selected']==material['selected']=='ridge:1'
    assert material['verification_windows']==8 and material['reloaded_runtime_hidden_max_abs_difference']==0
    assert material['non_prediction_tensors_bitwise_unchanged']==310
    assert not selection['external_development_used_for_selection'] and not selection['external_test_used']
    files={name:root/name for name in ('plan.json','features_all.json','pilot_all.json')}
    files.update({stem+'_all.json':folder/(stem+'.json') for stem in ('selection','report','materialization')})
    files['head_patch_all.npz']=folder/'head_patch.npz'
    result=dict(complete_scope='1B all arm complete fit and materialization with 8-window GPU reload qualification only.',
        paired_initial_arm_complete=False,full_135_dev_gpu_profile_complete=False,artifact=material['artifact'],
        selected=selection['selected'],offline_dev_metrics=report['external_development']['metrics']['selected_fp32_readout'],
        feature_seconds=report['feature_seconds'],fit_seconds=report['elapsed_fit_and_evaluate_seconds'],
        experimental_selection_frozen=True,external_test_used=False)
    text=('# 1B 已编辑主体：阶段性实物证据\n\n完整5404窗口和TRAIN时间折拟合已完成，ridge1头已写入真实1B模型。10244个预测头元素改变，310个其他张量逐位保持；8窗口GPU重载隐藏特征误差0，零残差精确persistence。\n\n'
        '本快照仅是all主体的中间交付。匹配初始化主体尚在采集，完整135窗口GPU/CPU数值profile尚未完成，因此不宣称双体实验闭合。离线dev误差明确标为CPU，不冒充最终GPU指标。没有用dev/test选残差超参数，也未读取其他未来评分。\n')
    outputs.append(save('delivery_stage_1b_all_v1',files,result,text))
    print(json.dumps(outputs),flush=True)
if __name__=='__main__':run()
