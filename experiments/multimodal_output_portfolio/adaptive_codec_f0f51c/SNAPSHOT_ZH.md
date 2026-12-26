# 分支头的全量内容核对与实现差异

## 核对范围

从[首次冻结的清单](AUDIT_ZH.md)继续，冻结时有 5,902 个分支头、5,898 个提交和 5,862 棵根树。递归校验 94,986 棵不同目录树。对这些分支头能直接到达的全部 323,667 个不同 Git 文件对象分 317 批读完，共 24,687,226,638 字节。对每个对象按 Git 原始封装核对编号，对内容另算 SHA256，按编号排序后重算[完整清单摘要](material_v1.json)。没有执行扫描过程中取得的程序。36,956 个对象含 NUL 字节，不作关键词筛选，仍完整计算身份与长度。未对 Git LFS 指针以外的外部数据、子模块目标、已删除分支或所有祖先提交做同等覆盖承诺。

全量读取与人工逐行解释的范围不同。语义分析针对 NDU、神经元、动作选择、推理执行、训练证据和 HIA。关键词只用于定位。例如包含 portfolio 与 learning_iteration 的 175 个对象可能是注释、测试或文档。单靠这种共同出现不能证明实际调用。

## 七个目录

[目录复核](lineage_v1.json)从每个版本的真实子树重新展开，保留同一对象在不同路径的别名。表中仅计目录内部去重，不能跨行直接相加。“主线外”表示该内容不在同一目录的主线版本。目录展开与文件读取在七个目录的缺失数均为零。

|目录|不同子树|主线路径|路径并集|不同文件对象|主线外对象|不同 Rust 源|不同 HIA 源|
|---|---:|---:|---:|---:|---:|---:|---:|
|multimodal_output_portfolio|204|57|41,004|36,368|36,314|519|47|
|hepta-neuron|327|137|1,053|2,622|2,485|2,416|0|
|hepta-ndu|151|60|674|1,236|1,176|696|0|
|hepta-bellman-operator|59|26|155|350|324|311|0|
|hepta-agentd|1,267|170|5,671|15,979|15,809|15,067|0|
|hepta-infer-worker-host|415|70|928|2,649|2,579|2,401|0|
|hepta-learning-ledger|121|54|277|855|801|798|0|

## 分支能力与主线接口

1. [分支内的组合分配器](frontier_v1.json)出现在 542 个分支头，hepta-ndu/src/output_portfolio.rs 共 47 个内容版本，全部有 select_output_portfolio_v1 与 output_efficient_frontier_v1，27 个有 verify_output_portfolio_receipt_v1。主线冻结版本没有这一源文件。以其中一个冻结的原始 Rust 实现执行了[定点分配比较](projection/PROJECTION_ZH.md)。它限制同协议、同组合域，可作为局部预算分配对照，不能负责所有模态一起交付。
2. 主线 [modality_portfolio](../../../codex-rs/hepta-ndu/src/modality_portfolio.rs) 管理各输出修订和确认。[feedback_generation](../../../codex-rs/hepta-ndu/src/feedback_generation.rs) 在外部给值后选择继续或交付。[generation_rollout](../../../codex-rs/hepta-ndu/src/generation_rollout.rs) 为离线评估传递结果和耗时。三者均保留宿主责任。[本分支接入](content/shared/SESSION_ZH.md)真实调用了第二个模块并独立确认文件，不给普通服务发布模型。
3. 主线 [intelligence_product](../../../codex-rs/hepta-agentd/src/intelligence_product.rs) 已使用 NDU 的候选评价，[cognitive_ranker](../../../codex-rs/hepta-agentd/src/cognitive_ranker.rs) 使用表格 Bellman 算子，[hcsn_pen_model](../../../codex-rs/hepta-agentd/src/hcsn_pen_model.rs) 具有另一种 HCSN 模型。它们各有实际作用。按 FeedbackGenerationSessionV1、evaluate_joint_entropic、MultimodalStemRequestV1、hcsn_qvi、LearningIterationCoordinatorV1 等符号在主线 Rust 源上做直接引用核对，调用或声明命中集中在四个提供方目录。未在主线 Agentd 找到把它们连成该生成控制流程的直接证据。间接调度仍需普通请求轨迹实证。不同分支合起来的 Agentd Rust 文件中，1528 个含 learning_iteration，164 个含 portfolio，5 个含 qvi。跨版本匹配不能外推到主线的单次运行。
4. 多模态实验目录 50 个 HIA 路径归为 47 个不同文件。冻结 Hepta 编译器逐个通过前端校验和直接生成 Linux x86-64 机器码，其中 v6 程序 34 个、v8 程序 13 个。此次兼容性检查没有链接或运行这 47 个归档程序。分支新编译的扣费和投影核另有独立输入输出对照。HIA 适合这些小型数值规则及权限判断，大规模张量调度、内容训练和守护进程采用仍需独立证明。

## 主线增量

在[前两次增量](AUDIT_INCREMENT2_ZH.md)之后，复核到 [eceb20bd](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/eceb20bdfb8fd6fb28a9e9ff4ecc7a7746d30b0e)。自 855ebf31 起新增 273、修改 7 个路径，全部位于两组 WSP 研究。取回 257 个不同文件对象，合计 3,683,857 字节。[三偏置试验](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/eceb20bdfb8fd6fb28a9e9ff4ecc7a7746d30b0e/research/wsp_continuation_20261225_e044/BIAS3_V4_RESULTS.zh.md)选定候选未通过两种分布下的均值要求，已回滚。[LS159 同目标评估](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/eceb20bdfb8fd6fb28a9e9ff4ecc7a7746d30b0e/research/wsp_continuation_20261225_3b67/new_lsq159_matched_study/RESULTS.zh.md)的选择均回到零改动，完整测试的 30 行联合验收均失败。均为原分支记录。主线变更未修订本次调用的神经元与反馈会话。

## 复算步骤

在[初始脚本](inventory.py)使用的同一个冻结裸库中禁用按需加载，保留完整树清单。让 WORK 包含 inventory.git 与 tips.tsv。只有 blob:none 克隆中全部文件对象仍缺失的初始状态才与该清单格式相符。若远端已移动，应重建新的独立快照并重算清单，不能将新读数混入旧快照。

```sh
git --git-dir "$WORK/inventory.git" --no-lazy-fetch rev-list --objects --all --missing=print-info > "$WORK/all-tips.objects"
python3 material.py "$WORK/all-tips.objects" "$WORK/read-batches"
python3 material.py "$WORK/all-tips.objects" "$WORK/read-batches" --summary
python3 lineage.py "$WORK" "$WORK/summary.json" "$WORK/objects-by-path.json"
```

[原生模块复核](frontier_audit.py)另需在当前工作仓库中取回以上输出目录的 HIA 源和 47 个 output_portfolio.rs 对象。它按编号读取，不从分支名推断版本。把指定的 Hepta 编译器检出目录放入 PYTHONPATH 后，在当前目录执行以下命令。

```sh
python3 frontier_audit.py "$WORK" "$WORK/objects-by-path.json" "$WORK/frontier.json"
```
