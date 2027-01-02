# v3：独立冻结的小步长窗口实验

## 动机与历史保留

v2 的真实 RESULT（SHA256 `15c2e3ecd21d1c13442f440e083890e2a610fb7dc15158addef2abbcef8750f4`）记录四臂各六候选、全部 train 语音保留门拒绝、零次接受。它完整保留为科学负结果，不向该运行追加候选、不改阈值、不自动重试。

已存 beta=0 梯度/方向范数给出的语音 train 局部方向导数为负，但 v2 最小步长 `2^-11` 的实际损失变化仍为正。这支持另行研究较小的有限步长窗口，不保证任何新候选通过，更不保证 validation 或最终 test 改善。v3 的窗口由上述 train 方向与候选记录确定；test 没有用于选择窗口。所有数据本来都已开发曝光，v3 不属于独立确认实验。

## 精确身份与唯一变化

基准为已实际运行的 v2 freeze `fcc783be96f56f9b77e52b22c1038ecabc3aac6c3004d03a9e30ccd514223af1`。v3 在独立目录派生，原树不变。

- v3 SOURCE_FREEZE.json SHA256：`1c21825d36cdb94c9f5705b5f00901d298a83433157fe91a962feeefe3807e4b`。
- 34 源、217,833 字节；清单自身 8,696 字节。
- freeze schema：`hepta.structured-retention-training-source-freeze.v3`。
- result schema：`hepta.structured-retention-training.v3`。
- bootstrap failure schema：`hepta.structured-retention-training-bootstrap-failure.v3`。
- 最终质量字段仍为严格 Boolean `structured_ndu_final_quality_gates_passed`；`production_adoption_authorized=false`。

仅五个文件变化，完整最小差异见 CHANGES.diff：

| 文件 | 改动 |
|---|---|
| training_updates.py | 每步最多 9 个候选；`eta=2**(-12-j), j=0..8` |
| training_runner.py | 每臂最多 2 次更新；候选数记录和说明相应更新 |
| training_experiment.py | 结果 schema 升至 v3 |
| training_environment.py | 要求 v3 源冻结 schema |
| qualify_training.py | bootstrap failure schema 升至 v3 |

模型、数据、原 checkpoint、zero-head 构造、四臂/顺序、目标单位、beta、初态保持、完整 law/重放、train/validation 门、test 时序、rollback、日志和所有资源配额均与 v2 逐字相同。Git 仅保存派生器、最小 diff、协议与清单，不重复复制完整基础源码。

## 接受合同保持

四臂仍为 original_mean、original_ndu、structured_mean、structured_ndu；同架构两目标从逐字相同的初始权重开始。每模态 train/validation/test 各 64 例。每步使用完整 128 原子 train law 求同代 cotangent，再对 16 个 B8 chunk 重放；无逐 minibatch 根替代。

新窗口从 v2 最小步长再减半开始：`2^-12, 2^-13, ..., 2^-20`，最多九个付费候选。每个候选仍须同时满足原整体 F 增益门、train 两模态保留门，以及通过前两者后才执行的完整 validation 两模态保留门。对每个 split/模态，以 current 与 initial MSE 的较小者为 floor，固定 `atol=2e-12, rtol=2e-10`，不调整底线和单位。

九次均拒绝时必须恢复全部原参数/缓冲值、保持 current validation 参考与 accepted-step 计数，报告 LINE_SEARCH_EXHAUSTED 并停止该臂，保留全部费用。零次接受仍是合法科学结果。优化器没有持久动量张量；原 finally 回滚保持。test 只在该臂全部优化尝试结束后读出，最终描述性质量比较不反馈训练或触发重跑。

## 最坏资源界

每臂四个完整评估前向；每次更新一个 first、一个 replay，最多九个 train trial 和九个 validation trial：

\[
4+2(1+1+9+9)=44\text{ 次完整分布预测当量/臂},\qquad
4\cdot44\cdot16=2816\text{ 个 B8 预测}.
\]

| 计量 | v3 最坏值 | 原上限 |
|---|---:|---:|
| 预测尝试/完成 | 2,816 | 3,328 |
| forward dense MAC | 14,481,358,848 | 17,114,333,184 |
| block events | 2,072,576 | 2,449,408 |
| decoder output bytes | 439,746,560 | 519,700,480 |
| 模型反向尝试/完成 | 128 | 384 |
| 标量根 | 119 | 207 |
| 标量反向 | 12 | 28 |

标量根 `4+7+24+2+2+8*(1+9)=119`，标量反向 `4+8=12`。候选 validation 门不调用额外标量根或反向。实际候选/接受数和费用单独记录，不能将共同上限称为相同实际成本。两臂结构参数与前向成本不同，也不称跨结构同成本。

内部科学 450 秒、整树监督 540 秒、外层 H 600 秒、1 CPU / 2 GiB、地址空间 16 GiB、原 public/private/event 配额全部保持。完成事件继续只引用逐次完整 trial，九个候选不会重新展开到单事件中。所有失败/中止都保留已发生费用；没有自动科学重试。

## 执行与解释

derive_candidate.py 先逐文件核实际 v2 的 34 源及完整 freeze，再在新目录只应用五处文件差异并做 AST 核验；它本身不载入 Torch、不读私有 PT、不执行科学任务。独立静审与 runtime 的数据/环境/整树核验完成后，只派发这个唯一冻结版本一次。

本轮更改了更新上限、候选数与步长窗，是明确的新优化日程。保留 v2 全部数值并分别报告 v3；不以停止次数、检查数量或通过源码检查代替方法效益。若较小 train 步长通过而 validation 拒绝，应记录该新的具体阻断；不能改 validation 门或对 test 寻优。无论结果如何，本轮不授权生产采用，也不自动关闭全模态 foundation model 或全局动态 portfolio 最优性 blocker。
