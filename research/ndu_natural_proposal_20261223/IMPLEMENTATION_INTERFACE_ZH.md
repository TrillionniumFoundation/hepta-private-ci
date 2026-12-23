# 固定候选能力恢复：实现接口与资格边界

这份实现保留已发表 `PROTOCOL_DRAFT.json` 与 `INTERFACE_DESIGN_ZH.md` 原字节。新增 `IMPLEMENTATION_SPEC.json` 只把数值操作顺序、文件名和模块接口写明确；`NUMERICAL_QUALIFICATION_PROTOCOL.json` 预先限定新 loss 的资格用例与误差条件。当前实现是 terminal-only entropic CE 这一 NDU 特例中的有限提案机制，phase 仍仅接在初始 adapter 后，后续 feedback advance 仍是原 MLP。它没有完成一般递归 NDU、持续 phase 状态、四模态生成质量或免反向传播的证明。

## 原始状态与标签分离

`proposal_sites.collect_text_sites(tree_jsons, checkpoint_sha)` 接收八份完整原树 JSON 字节，返回不可变 `FrozenTextSites`。函数只读取原公开节点的16个 F32状态字、原 text-head occurrence 顺序和来源 hash；不把目标、质量或 context标签送入模型。每个 context 的19项固定为 root sign0、root text sign−1/+1、八个 child node各 sign−1/+1。context编号仅用于随后绑定训练标签，sign仅是原头的创新参数。

`make_training_labels(tuple_of_eight_utf8_bytes)` 单独产生 `TrainingLabels`，拒绝空、超过63字节或无效UTF8目标。两份 `.as_dict()` 的 canonical ASCII 无换行输出分别限60000和5536字节。root worker负责验证初始全text空、quality为零、512个feedback系数为原 `+0` 字、初始全checkpoint及base seal；数值轨迹还重复校验初始完整SHA和冻结非head字节。

## 数值轨迹

```python
supervised_trajectory(model, sites, labels, store, save_checkpoint, prefix='supervised')
joint_trajectory(anchor_model, training_packets, api, store, save_checkpoint, prefix='joint')
```

两者都返回二元素 `tuple[Milestone, Milestone]`，只更新输入模型的 clone，不评分、不提交。`Milestone` 的字段是 `stage`、`step`、`checkpoint:ArtifactRef` 和 `layout_json:bytes`；其 `.as_dict()` 包含完整 checkpoint `{name,bytes,sha256}`、原 layout对象和 canonical layout SHA。调用原 `restored` 时使用 `milestone.checkpoint.as_dict()` 和 `json.loads(milestone.layout_json)`。

head轨迹先完成32步并保存8/32两个完整checkpoint，再由worker逐个还原、评分、选择。优化块仅 `base.head0_w`、`base.head0_b` 共279616坐标，不改原全模型 `requires_grad` 标志。每步先算真实目标长度加EOS的平均token CE，再加第一位置EOS margin的softplus，最后对152 sites平均。padding不参与loss。Adam全部F32原子操作、F64 norm和投影顺序见新数值规格；没有库优化器默认值、moment reset、额外步或按结果调节。

`supervised/step_XX.json` 保存32步完整数值摘要；8/32步另存 clipping前完整gradient和更新后完整m/v。非里程碑不保存全梯度数组，因此不能声称从这些hash独立重算全部内部优化轨迹。joint轨迹复用原 `api.gradient`/`api.update`，先保留完整gradient，再写完整checkpoint；第二步从未提交的第一步继续，两个actual law均保留后再选择。

## 标准库actual gate

```python
evaluate_batch(tree_jsons, interval_record, read_file, checkpoint_sha, prefix='actual/initial')
gate_supervised(initial, candidate)
gate_joint(warmup, candidate)
select_first(anchor, ((step1, evaluation1), (step2, evaluation2)), stage)
```

`interval_record` 可以是原 bytes 或原 dict；记录canonical identity，原字节仍由worker完整保留。`read_file` 从已保留的artifact中读取指定媒体原字节。gate重算全部76 payload/9node/73leaf拓扑、实际F32概率的规范化与16整数counts、8192总质量、每模态均值、G、一次terminal fee、Q32、失败质量与depth分布，并绑定原interval输入SHA。text的UTF8与EOS长度有效性可直接由原字节复核。

非text的完整codec有效性、对真实target的质量及CE enclosure真值由另行冻结的完整artifact auditor核验；这里不把来源hash冒充这些数值重演。实际执行阶段用原codec记录供决策，完整auditor再用独立codec/interval核其原件。

`ActualEvaluation` 内存保留全部公开node state/policy/count字节，以及每context57个非text输出原字节，供head-only逐字比较。`.as_dict()` 只输出这些原字节的身份摘要与以下精确分数：`failure_mass`、`exact_modal_quality[4]`、`exact_joint_quality`、`exact_fee`、`exact_reward`、`depth_masses[3]`、`explicit_stop_mass` 和CE两个端点。它还绑定context、四target SHA、八原tree SHA和checkpoint。

warmup字节不变量失败抛 `FixedSiteInvariantError` 并终止整项固定site设计，不能当作一个可跳过的普通拒绝。完成条件要求精确失败质量等于零；CE门为 `L_new-U_anchor>2^-32`。joint还要求每模态cohort均值不下降。选择器必须先拿到完整固定的两个有序端点，再选第一个通过者；不能选最大CE或只计算到首个看似通过者。

`Selection.as_dict()` 保存两个候选的完整gate、`selected_step`、`selected_checkpoint_sha256`、`retained_anchor`、`status`。未通过warmup时为 `capability_not_restored`，不进入joint；joint全部拒绝时为 `warmup_retained`。非空text仅代表完成，不是语义正确。

## 新loss资格原件

`proposal_qualify_loss.qualify_loss(model,sites,labels,store,prefix='qualification')` 只使用训练context8/9的38个固定site。真实model没有任何optimizer更新；六步Adam用与真实参数分离的合成零数组，仅两个预定坐标非零。不能把这些算术资格当作模型训练或质量证据。

完整数组均little-endian，文件名与shape如下：

| 文件 | dtype / shape |
|---|---|
| `head_inputs.f32le`、`head_inputs.f64le` | F32/F64 `(38,16)` |
| `token_targets.i64le` | I64 `(38,64)` |
| `token_lengths.i64le` | I64 `(38,)` |
| `scalar_logits.f32le`、`batched_logits.f32le` | F32 `(38,64,257)`，每份2500096字节 |
| `head_gradient.f32le`、`head_gradient.f64le` | F32/F64 `(279616,)`，weight row-major后接bias |

以上文件均在 `qualification/`。每个完整数组低于4MiB；不保存完整F64 intermediate logits。scalar head异常时，已经完成的输出另存 `scalar_logits_partial.f32le` 和 `SCALAR_FAILURE.json`，原异常由worker完整保留。

`scalar_batched.json` 含38行来源head SHA、全logits误差/既定容差以及两侧argmax→EOS原字节；`f32_f64.json` 对照loss和全部279616梯度。`loss_formula.json` 用全零logits的独立解析公式验证loss、三个梯度坐标和padding零梯度，未保留其完整合成gradient，仅保留SHA与明确的摘要范围。

八个固定FD方向包括四坐标和四周期符号向量。拼接索引为weight的263168坐标后接16448 bias；稀疏索引为0、4111、263233、263424。dense编号j=0..3，正符号条件 `(i*(2j+1)+j)%17<8`；j0/1仅weight、j2仅bias、j3全块，除以该support大小的F64平方根。原recipe、方向SHA、F64 normalizer以及四个perturbation SHA/目标值保存于 `fd_XX_objective_YY.json`；YY依次为h负、h正、h/2负、h/2正。h为2^-10，h/2为2^-11。`fd_XX.json` 保存AD dot、两个central、Richardson、固定threshold与softplus阈值分支一致性。没有复制全部perturbed参数，它们由封存initial checkpoint、recipe和h重建；未保存的中间logits不作独立保全承诺。

`adam_arithmetic_01..06.json` 用独立标准库逐操作F32 rounding核完整合成parameter/m/v的SHA及两个非零坐标字，其他字必须正零。所有结果汇入 `qualification/RESULT.json`。首次失败保留原件且禁止训练，不改容差或自动重跑。

## 源码与测试边界

标准库20项资格只运行full-tree算术与gate/site接口。媒体、质量、CE数值和神经来源字段在该fixture中显式为mock；原始测试inputs、源码、异常、结果和manifest完整保存。真实Torch loss/interface/FD资格必须在新source、环境、完整reader和request均冻结后运行。root负责独立worker/Store调度mock资格与最终完整原包审计；本目录两个旧设计草案始终保持原字节。
