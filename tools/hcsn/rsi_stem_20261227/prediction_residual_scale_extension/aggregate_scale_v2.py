"""Reporting-only aggregation of immutable receipts; no record or test access."""
import argparse,csv,hashlib,json,shutil
from pathlib import Path
ARMS=('all','initial_body')
COORDS=('bid','ask','mid','spread')
def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def read(path):
    return json.loads(Path(path).read_text())
def compare(a,b):
    result={k:dict(absolute_difference=a[k]-b[k],relative_change_percent=100*(a[k]/b[k]-1)) for k in ('mse','raw_mse','mae')}
    result['coordinate_relative_change_percent']={k:100*(x/y-1) for k,x,y in zip(COORDS,a['per_coordinate_mse'],b['per_coordinate_mse'])}
    return result
def phase(root,label):
    plan=read(root/'plan.json');runtime=read(root/'runtime_verification.json')
    assert not plan['external_test_included'] and plan['retrospective_only']
    assert runtime['plan_sha256']==digest(root/'plan.json') and not runtime['external_test_used'] and not runtime['external_development_used_for_selection']
    width,layers=plan['config']['width'],plan['config']['layers']
    assert plan['config']['bias']
    params=(plan['config']['input_dim']+1)*width+4*layers*width*(width+1)+sum(x['dim'] for x in plan['config']['heads'].values())*(width+1)
    reference={'checkpoint_steps':plan['parent_steps']['initial_body'],'body_and_input_exact_step0':True}
    files={'plan.json':root/'plan.json','runtime_verification.json':root/'runtime_verification.json'}
    if label!='0.1B':
        reference=read(root/'bases/initial_body.manifest.json')
        assert reference['artifact']==plan['bases']['initial_body']
        assert reference['actual_parameters']==params and reference['reference_training_steps']==0 and reference['exposure_matches_comparison_parent']
        files['initial_body.manifest.json']=root/'bases/initial_body.manifest.json'
        files['pilot_all.json']=root/'pilot_all.json'
    metrics={};rankings=[];materials={};selections={};costs={}
    for arm in ARMS:
        folder=root/'fit'/arm
        selection,report,material=map(read,[folder/'selection.json',folder/'report.json',folder/'materialization.json'])
        index=read(root/('features_'+arm+'.json'));profile=runtime['arms'][arm]
        for stem in ('selection','report','materialization'):
            files[stem+'_'+arm+'.json']=folder/(stem+'.json')
        files['features_'+arm+'.json']=root/('features_'+arm+'.json')
        files['head_patch_'+arm+'.npz']=folder/'head_patch.npz'
        assert selection['plan_sha256']==digest(root/'plan.json')==index['plan_sha256']
        assert index['complete'] and selection['base_checkpoint']==plan['bases'][arm]==report['base_checkpoint']
        assert report['selection_sha256']==digest(folder/'selection.json') and report['patch_sha256']==digest(folder/'head_patch.npz')
        assert selection['feature_index_sha256']==digest(root/('features_'+arm+'.json'))
        assert not selection['external_development_used_for_selection'] and not selection['external_test_used'] and not report['external_test_used']
        assert len({selection['selected'],report['selected'],material['selected'],profile['selected']})==1 and material['artifact']==profile['artifact']
        assert profile['hidden_vs_collection_max_abs']==0 and profile['decoder_formula_max_abs']<=1e-12
        assert material['non_prediction_tensors_bitwise_unchanged']==2+8*layers+4
        expected={'heads.prediction.weight':4*width,'heads.prediction.bias':4}
        assert set(material['changes'])==set(expected)
        for name,change in material['changes'].items():
            assert change['elements']==expected[name] and change['after_dtype']=='torch.float32' and 0<=change['changed_numeric_elements']<=change['elements']
        for partition in ('train','development'):
            offset=0
            for chunk in index['chunks']:
                if chunk['partition']==partition:
                    assert chunk['start']==offset and chunk['parent_checkpoint_sha256']==plan['bases'][arm]['sha256']
                    offset=chunk['stop']
            assert offset==plan['partitions'][partition]['windows']
        metrics[arm+'_residual']=profile['actual_runtime_metrics']
        metrics[arm+'_old_level_head']=report['external_development']['metrics']['parent_level_head']
        if arm=='all':
            metrics['persistence']=report['external_development']['metrics']['zero_residual_persistence']
            metrics['training_mean']=report['external_development']['metrics']['training_mean_residual']
        selections[arm]=selection;materials[arm]=material
        costs[arm]=dict(feature_seconds=index['feature_seconds'],fit_seconds=report['elapsed_fit_and_evaluate_seconds'],feature_chunks=len(index['chunks']),feature_cache_bytes=sum(x['bytes'] for x in index['chunks']),collected_windows=sum(x['stop']-x['start'] for x in index['chunks']),full_dev_gpu_seconds=profile['verification_forward_seconds'])
    raw=read(root/'raw_input_baseline/report.json');rawsel=read(root/'raw_input_baseline/selection.json')
    assert raw['selection_sha256']==digest(root/'raw_input_baseline/selection.json')
    assert not rawsel['external_development_used_for_selection'] and not rawsel['external_test_used']
    metrics['raw_input8']=raw['metrics']['development'];selections['raw_input8']=rawsel
    files['raw_report.json']=root/'raw_input_baseline/report.json';files['raw_selection.json']=root/'raw_input_baseline/selection.json'
    for arm,selection in selections.items():
        scores=selection['candidate_scores']
        assert len(scores)==8 and min(scores,key=lambda k:scores[k]['mse'])==selection['selected']
        for rank,(candidate,row) in enumerate(sorted(scores.items(),key=lambda item:item[1]['mse']),1):
            rankings.append(dict(scale=label,arm=arm,rank=rank,candidate=candidate,selected=candidate==selection['selected'],cv_mse=row['mse'],validation_transition_presentations=row['rows'],**{'fold_'+str(i+1)+'_mse':fold['scores'][candidate] for i,fold in enumerate(selection['folds'])}))
    result=dict(scale=label,actual_parameters=params,width=width,layers=layers,plan=plan,reference=reference,
        selections={arm:x['selected'] for arm,x in selections.items()},candidate_rankings=rankings,
        selected_cv_mse={arm:x['candidate_scores'][x['selected']]['mse'] for arm,x in selections.items()},
        development_metrics=metrics,materializations=materials,costs=costs,raw_baseline_seconds=raw['seconds'],
        finish_seconds=runtime['total_materialization_and_verification_seconds'],runtime_numeric_profile=runtime,
        comparisons={key:compare(metrics[a],metrics[b]) for key,a,b in [
            ('all_vs_persistence','all_residual','persistence'),('initial_vs_persistence','initial_body_residual','persistence'),
            ('all_vs_initial','all_residual','initial_body_residual'),('all_vs_input8','all_residual','raw_input8')]},
        source_bindings={name:dict(path=str(path),sha256=digest(path),bytes=path.stat().st_size) for name,path in files.items()})
    return result,files

def run(args):
    base=Path(args.base)
    names={'0.1B':'paired_0p1b_step64_v1','0.5B':'paired_0p5b_selected64_v1','1B':'paired_1b_selected64_v1'}
    phases={};inputs={}
    for label,name in names.items():
        phases[label],inputs[label]=phase(base/name,label)
    reference=phases['0.1B']['plan']
    for label,item in phases.items():
        plan=item['plan']
        for key in ('dataset_sha256','normalization_digest','phase_sources','folds','parent_exposed_windows','parent_exposed_unique_pairs','target','decoder'):
            assert plan[key]==reference[key],key
        for partition in ('train','development'):
            for key in ('sha256','windows','transition_presentations','unique_timestamp_pairs'):
                assert plan['partitions'][partition][key]==reference['partitions'][partition][key]
        for method in ('persistence','training_mean','raw_input8'):
            for metric in ('mse','raw_mse','mae'):
                assert abs(item['development_metrics'][method][metric]-phases['0.1B']['development_metrics'][method][metric])<=1e-12
        if label!='0.1B':
            assert item['reference']['comparison_parent']['sha256']==reference['bases']['all']['sha256']
    count_root=base/'selected64_parent_net_changes_v1';summary=read(count_root/'SUMMARY.json');counts={}
    for binding in summary['results']:
        path=count_root/Path(binding['path']).name
        assert digest(path)==binding['sha256']
        value=read(path);label=value['scale'];plan=phases[label]['plan']
        assert value['parent']==plan['bases']['all'] and value['reference']==plan['bases']['initial_body']
        assert value['selected_parent_steps']==64 and value['reference_counted_sections_are_exact_step0']
        assert value['plan_sha256']==phases[label]['source_bindings']['plan.json']['sha256']
        assert value['source_sha256']==summary['source_sha256'] and value['no_dataset_or_labels_read'] and not value['gpu_used']
        for field in ('elements','changed_numeric_elements','tensors'):
            assert value['sections']['combined'][field]==sum(value['sections'][k][field] for k in ('blocks','input_projection'))
        for field in ('elements','changed_numeric_elements'):
            assert value['sections']['combined'][field]==sum(row[field] for row in value['tensors'])
        counts[label]=dict(receipt_sha256=binding['sha256'],source_sha256=value['source_sha256'],sections=value['sections'],reference_checkpoint_steps=value['reference_checkpoint_steps'],selected_parent_steps=64,counted_reference_sections_are_exact_step0=True,elapsed_seconds=value['elapsed_seconds'])
    assert set(counts)==set(phases)
    lag_root=base/'independent_lag_history_v1';lag_selection=read(lag_root/'selection.json');lag_report=read(lag_root/'report.json')
    assert digest(lag_root/'selection.json')==lag_report['selection_sha256'] and lag_selection['normalization_digest']==reference['normalization_digest']
    raw=read(base/names['0.1B']/'raw_input_baseline/selection.json')
    for candidate,row in raw['candidate_scores'].items():
        assert abs(lag_selection['candidate_scores']['current8/'+candidate]['mse']-row['mse'])<=1e-12
    lag_rows=[dict(rank=i,candidate=candidate,selected=candidate==lag_selection['selected'],cv_mse=row['mse'],validation_transition_presentations=row['rows']) for i,(candidate,row) in enumerate(sorted(lag_selection['candidate_scores'].items(),key=lambda item:item[1]['mse']),1)]
    result=dict(schema='hepta.hcsn.prediction-residual.scale-comparison.v2',source_sha256=digest(__file__),phases=phases,selected64_parent_numeric_net_changes=counts,
        cross_scale_vs_100m={label:{arm:compare(x['development_metrics'][arm+'_residual'],phases['0.1B']['development_metrics'][arm+'_residual']) for arm in ARMS} for label,x in phases.items() if label!='0.1B'},
        metric_units=dict(mse='mean squared parent TRAIN standard deviations',mae='mean parent TRAIN standard deviations',raw_mse='mean basis points squared'),
        selection_scope=dict(residual_family_and_alpha_use_train_only_temporal_cv=True,outer_development_used_for_residual_selection=False,upstream_parent_checkpoint_development_selection=True,development_is_wholly_untouched_pipeline_holdout=False,cv_is_conditional_on_shared_parent_normalization_and_body=True,external_test_read=False),
        exploratory_lag_control=dict(selection=lag_selection,report=lag_report,head=dict(path=str(lag_root/'head.npz'),sha256=digest(lag_root/'head.npz')),comparisons_hcsn_all_vs_lag={label:compare(x['development_metrics']['all_residual'],lag_report['metrics']['development']) for label,x in phases.items()},scope='Post-earlier-dev exploratory diagnostic, excluded from frozen scale candidate selection.'),
        claims=dict(generic_foundation_capability_established=False,hcsn_architecture_uniqueness_established=False,robust_scale_law_established=False,robust_learned_body_advantage_established=False),
        limitations=['Single seed and correlated retrospective windows; no significance claim.','Events and parent exposure matched, historical compute and numeric edit coverage not matched.','100M reference old heads trained head-only64; larger old heads are step0.','Width and depth vary together.','Observed transitions only t=0..22; final-event extrapolation not validated.','Cold state per 24-event window; continuous cross-window anchor/state not evaluated.','Whole-source byte hash verification does not decode test arrays.','Lag baseline exploratory; no matched random MLP or other recurrent architecture control.','Stage timers omit checkpoint/interpreter/device startup; not controlled speed benchmarks.'],
        reporting_recovery='New reporting-only helper after local environment resets; numerical experiment sources, plans, selections and weights unchanged.')
    output=Path(args.output)
    if output.exists():
        raise FileExistsError(str(output))
    output.mkdir(parents=True)
    for label,files in inputs.items():
        folder=output/label.replace('.','p');folder.mkdir()
        for name,path in files.items():
            shutil.copyfile(path,folder/name)
    count_destination=output/'parent_net_changes';count_destination.mkdir()
    for path in count_root.glob('*.json'):
        shutil.copyfile(path,count_destination/path.name)
    lag_destination=output/'lag_history';lag_destination.mkdir()
    for name in ('selection.json','report.json','head.npz'):
        shutil.copyfile(lag_root/name,lag_destination/name)
    source_destination=output/'source';source_destination.mkdir()
    for name in ('aggregate_scale_v2.py','initial_reference.py','pilot_resource.py','count_parent_net_changes.py','PROTOCOL_ZH.md'):
        shutil.copyfile(Path(__file__).parent/name,source_destination/name)
    shutil.copyfile(args.ledger,output/'execution_ledger.json')
    (output/'SCALE_COMPARISON.json').write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
    for name,rows in [('candidate_rankings_all_scales.csv',[row for x in phases.values() for row in x['candidate_rankings']]),('exploratory_lag_candidate_rankings.csv',lag_rows)]:
        with (output/name).open('x',newline='') as stream:
            writer=csv.DictWriter(stream,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    artifacts=[dict(scale=label,arm=arm,**value['materializations'][arm]['artifact']) for label,value in phases.items() for arm in ARMS]
    (output/'ARTIFACT_INDEX.json').write_text(json.dumps(artifacts,indent=2)+'\n')
    (output/'README_ZH.md').write_text(render(result))
    files=[dict(path=str(p.relative_to(output)),sha256=digest(p),bytes=p.stat().st_size) for p in sorted(output.rglob('*')) if p.is_file()]
    manifest=dict(schema='hepta.hcsn.prediction-residual.scale-delivery.v2',files=files,raw_records_or_features_included=False,only_readout_npz_included=True,external_test_used=False)
    (output/'SOURCE_MANIFEST.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps(dict(output=str(output),manifest_sha256=digest(output/'SOURCE_MANIFEST.json'),files=len(files),candidate_rows=72,lag_candidate_rows=len(lag_rows),artifacts=artifacts)),flush=True)

def render(result):
    phases=result['phases'];lines=['# HCSN 残差预测：三个尺度与初始化主体对照','','## 结果范围','',
        '真实完成 0.1B、0.5B、1B 的完整主体前向、TRAIN 时间折选参、独立预测头权重编辑、材料化及全 dev GPU 数值资格。0.1B 已冻结实验保持原样；0.5B/1B 是独立扩展。原 v1 模型与角色没有被覆盖。',
        '',
        '读出改进、主体学习和尺度收益分别检查。初始化主体也可能提供有效随机时序特征；新头优于旧绝对头不证明主体获得了新能力。当前单种历史数据、单 seed 的结果没有建立通用基础模型能力、HCSN 独特优势或稳定尺度规律。',
        '',
        '## 完整误差对照','',
        '| 方法 | TRAIN 选择 | 标准化 MSE | 原始 MSE（bp²） | 标准化 MAE |','|---|---|---:|---:|---:|']
    for name,key in [('Persistence','persistence'),('训练均值残差','training_mean'),('当前输入8维（36参数）','raw_input8')]:
        x=phases['0.1B']['development_metrics'][key];lines.append(f"| {name} | — | {x['mse']:.11f} | {x['raw_mse']:.11f} | {x['mae']:.11f} |")
    x=result['exploratory_lag_control']['report']['metrics']['development']
    lines.append(f"| 单步历史线性（72参数，探索性） | lag1/ridge:0.0001 | {x['mse']:.11f} | {x['raw_mse']:.11f} | {x['mae']:.11f} |")
    for label,item in phases.items():
        for arm,name in [('all','已编辑主体'),('initial_body','初始化主体')]:
            x=item['development_metrics'][arm+'_residual'];lines.append(f"| {label} {name} | {item['selections'][arm]} | {x['mse']:.11f} | {x['raw_mse']:.11f} | {x['mae']:.11f} |")
    lines+=['','标准化指标对四坐标按各自 TRAIN 标准差等权；原始 MSE 对 bp² 等权。两者排序可能不同，MAE 和逐坐标退化也保留在 SCALE_COMPARISON.json。','']
    for label,item in phases.items():
        a=item['comparisons']['all_vs_persistence'];b=item['comparisons']['all_vs_initial']
        lines.append(f"- {label} 相对 persistence：标准化 MSE {a['mse']['relative_change_percent']:+.4f}%，原始 MSE {a['raw_mse']['relative_change_percent']:+.4f}%，MAE {a['mae']['relative_change_percent']:+.4f}%；相对初始化主体标准化 MSE {b['mse']['relative_change_percent']:+.5f}%。负数表示误差下降。")
    lines+=['','## 真实参数与编辑边界','',
        '| 尺度 | 宽度 × 层数 | 实际参数 | selected64 blocks 净改 / 总量 | blocks 比例 | input 净改 / 总量 |',
        '|---|---|---:|---:|---:|---:|']
    for label,item in phases.items():
        count=result['selected64_parent_numeric_net_changes'][label]['sections']
        lines.append(f"| {label} | {item['width']} × {item['layers']} | {item['actual_parameters']:,} | {count['blocks']['changed_numeric_elements']:,} / {count['blocks']['elements']:,} | {100*count['blocks']['changed_fraction']:.6f}% | {count['input_projection']['changed_numeric_elements']:,} / {count['input_projection']['elements']:,} |")
    lines+=['','净改计数直接比较 selected64 父模型与匹配 step0 的同 dtype 元素，并先核 shape/dtype/原始初始化 SHA；带符号零的位差不算数值变化。所有头均排除，未用 last128/192 替代 best64。100M reference 整体 checkpoint 是 head-only64，但所计 input/body 逐位等于原 step0；较大 reference 全体为 step0，其未训练旧头不能当成 head-only64 对照。相同64步不等于相同覆盖或 FLOPs。新 worker 的16维 frontend 不在此原8维输入计数内。',
        '',
        '| 制品 | 本阶段 Prediction 改变元素 | 其余张量逐位不变 | 完整dev隐层最大差 | GPU/CPU增量最大差 | GPU/CPU MSE差 |',
        '|---|---:|---:|---:|---:|---:|']
    for label,item in phases.items():
        for arm in ARMS:
            m=item['materializations'][arm];p=item['runtime_numeric_profile']['arms'][arm]
            n=sum(x['changed_numeric_elements'] for x in m['changes'].values())
            lines.append(f"| {label} {arm} | {n:,} | {m['non_prediction_tensors_bitwise_unchanged']} | {p['hidden_vs_collection_max_abs']:.1g} | {p['max_increment_runtime_vs_cpu_abs']:.3g} | {p['runtime_vs_cpu_mse_absolute_difference']:.3g} |")
    lines+=['','主体 BF16，替换预测头 FP32；其余 Value/Drive/主体张量均与各自父模型逐位、dtype 一致。这是保持参数的证据，不是旧任务质量已达到目标。所有完整隐坐标参与拟合。135 个 dev 窗口共3105个观察转移重跑 GPU，直接 decoder 误差均为0。主表使用实际 GPU 输出，不把离线 FP64 评分冒充部署内核。',
        '',
        '## 目标、选参和数据边界','',
        '事件窗口为24×8，输入包含相对 bid/ask/mid、spread、实际时间信息和仅末点存在的选中方向。监督只用 t=0…22 的真实 next observation。target_delta = (next_raw[:4] - current_raw[:4]) / parent_train_std[:4]；decoder = unclipped_current_raw[:4] + parent_train_std[:4] × predicted_delta。输入仍按父模型 TRAIN 统计归一化并裁剪到±8；输出旁路使用未裁剪当前观察。零残差严格等于 persistence；mean 为算术均值。',
        '',
        '每个24点窗口从固定初态开始。最终点之外的预测没有真实监督；跨窗口状态/锚点传递未验证；未来分类或历史方向不构成已验证交易动作。残差 schema 为 hepta.hcsn.stem.prediction-residual.v1，需专用 runtime，不能当作原绝对头或用于原 v1 campaign resume。',
        '',
        '完整 TRAIN：5269窗口、121187次转移呈现、56417个独立时间戳对；dev：135窗口、3105次呈现、1629个独立对。重复呈现不是独立样本，来源为 IB PAPER 历史观察，不是多域通用语料。三折扩展时间验证清除跨界窗口，并排除父训练/回放曝光的2989个物理时间戳对，累计85238次验证呈现。',
        '',
        '每个头比较 zero、mean、α=10⁻⁶/10⁻⁴/10⁻²/1/100/10000 的八候选，按累计四分量 SSE/分量数选最小值。72行主候选全部保留在 candidate_rankings_all_scales.csv；其中三次当前输入基线重复验证一致，不能算三个独立证据。选择与头先落盘，再评价该阶段 dev。',
        '',
        'dev未参与本阶段 family/α 选择，但上游已用 dev 选 selected64 父模型。body与父TRAIN归一化在时间折间固定，因此是 conditional retrospective readout validation，不是从零训练的严格未见时序验证。本阶段未解码原 test 数组、目标或指标，也未读取其他阶段的未来评分；全容器 SHA 验证不等于使用 test。单步历史控制在先前dev结果后设计，24行候选独立列出，是探索性控制。',
        '',
        '## 实际计算成本','',
        '| 主体 | 特征前向与保存秒 | 拟合与CPU评价秒 | 全dev GPU前向秒 | 块数 | 缓存字节 |',
        '|---|---:|---:|---:|---:|---:|']
    for label,item in phases.items():
        for arm,c in item['costs'].items():
            lines.append(f"| {label} {arm} | {c['feature_seconds']:.3f} | {c['fit_seconds']:.3f} | {c['full_dev_gpu_seconds']:.3f} | {c['feature_chunks']} | {c['feature_cache_bytes']:,} |")
    lines+=['','每个主体均收集5404个完整窗口。新增尺度 batch8、chunk64、CPU2；首64 TRAIN窗口是正式缓存首块，pilot不重复计算。分段验证父SHA、块SHA和批次配置后接续，单GPU与其他角色交替，无定时续研。计时是实际阶段时间，含块保存但不含checkpoint/解释器/设备初始化，主机负载不同，不能当作受控速度基准。pilot、材料化、初始化重建和精确计数耗时另有收据。',
        '',
        '## 制品与复现','',
        'ARTIFACT_INDEX.json 给出全部六份真实模型的完整 Pocket 路径、字节数及 SHA。各尺度目录包含原 selection/report/feature-index/materialization/runtime 收据和很小的 head_patch.npz；完整模型、输入和隐特征保留 Pocket，不包含逐笔收益。SOURCE_MANIFEST.json 逐文件绑定本交付；execution_ledger.json 保存实际运行参数和任务标识。',
        '',
        'numerical core common/collect/fit/runtime 沿用原冻结SHA，原0.1B九源及旧阶段文件未修改。source/aggregate_scale_v2.py 是本地环境重置后的报告辅助代码，不进行训练、选模或读取记录。本阶段没有据这些结果宣布通用foundation成功或所有研究blocker闭合。',
        '']
    return '\n'.join(lines)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('base','output','ledger'):
        parser.add_argument('--'+name,required=True)
    run(parser.parse_args())
