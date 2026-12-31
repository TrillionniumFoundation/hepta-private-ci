# 真实 checkpoint 云端 row / action runner 独立审查

日期：2026-12-31，America/New_York。审查者：`live_checkpoint` 分支。此文件审查研究代码及其与已核验实际源码、输入和 adapter 的连接，不代表已执行 Torch，也不代表真实候选通过。没有修改 root 的 runner、生产服务或模型。

## 1. 版本与结论范围

本次固定审查副本为 `review_snapshots/9c125d02413c5bef/`；其中 manifest 记录六个源文件的完整 SHA-256。关键版本如下。

| 文件 | 审查副本 SHA-256 |
|---|---|
| runner_body.py | `248cd52ee8b8caa448191c000916ce6798d3ea3616ed865094e5e2071e1ca52b` |
| input_contract.py | `1c215207035c573db9e09ffbd3949b5611092899c6f83116ac0757246d30b758` |
| extract_features.py | `9ada4699600994dc72e71c02e241c84fcfefc406e732f0b96830d103e43a5dab` |
| independent_checks.py | `530b4f4d7751ce8b2bb0edf006bc10a36840287d1690a5e5cc439475e22293ef` |
| protected_row.py | `bdf1c7e3d61cc0d34e9987dbf49621e738b4178a6dd22eb8f6ea352f23085efc` |
| margin_edit.py | `115ab678cf59d3d7f65acb5a63f762355e22c9e24b9807fd88311f922123db36` |

在该版本的有效 F32 固定输入前提下，未发现仅靠求解器 success 就接受候选的路径。高精度原始 K/H 检查、保存后因子的独立复算、Torch 实际两层因子读出、实际训练 margin 和保护 action 变化均参与最终 AND。此前的身份绑定缺口和原 4/6 tensor mask 导出问题已经在此副本中修复。

仍有两个应直接修正的科学合同问题：范数 cap 与实际 profile 判据的最后一位浮点差异；NPZ 在 hash 检查后重新按路径读取，未确保解析的就是已核验字节。另有 batch-one 重放、近 tie 行为翻转和 NLL 计算问题，详见下文。root 已接受范数原式、逐样本重放及行为门的建议；本文件不把“计划修复”写成已重审通过，后续以新 hash 和真实执行结果为准。

## 2. 与实际模型的映射核对

实际源是固定部署 `model.py`、`resident_model.py` 和固定 Laya `common.py`，均在私有材料 manifest 中保留。母 checkpoint 存储 F16，经原 loader 显式转换为 FP32；原 adapter 四或六个 tensor 均为 F32。

`scorer.3` 的路径是 `base(x) + B(A(x))`，没有额外 LoRA 比例系数。其唯一输出行覆盖 768 列，A 的 shape 为 `[1,768]`，B 为 `[1,1]`。runner 的三个 `F.linear` 与这个映射一致。候选保存完整父 adapter 加更新，不是把增量误作总 adapter；新 B=1 不需除旧 B，旧 B=0 也没有该除零问题。冻结 bias 并在读出中添加一次，符合当前可写合同。

action 的原义是 ACT=0、ESCALATE=1。其输入是完整模型 pooled 向量 768 维，加 PRICE softmax 的 top1、top1-top2、归一化熵和合法选项数/255 共四维。runner 的七选项公式、GELU、最终 action 线性层及只作用前 64 列的 rank-one adapter 与源相符。冻结 action 权重没有被误写成冻结 action 输出：runner 会按改变后的 PRICE logits 重算置信度和 action suffix。

两父模型分开加载完整母快照、创建新的 ResidentDecisionCell，再恢复各自 adapter。这样配置父的 scorer-only 恢复不会继承另一个父的 action 因子。每个父分别有自己的 scorer.3 pre-hook 特征；不同 scorer.1 adapter 的隐藏向量没有混用。新增加的 scorer.1 输入和前四行实际 pre-GELU 捕获，只是未来实验准备，当前 scorer.3 求解没有偷偷使用它编辑上游。

## 3. 数据与身份隔离

本次 49 行是 32 个 construction、16 个 protection、1 个已曝光 development。独立评价数量是 0；既不能将该开发行称 prospective，也不能将 row ID 不同称统计独立。runner 只使用 construction 的 target_class 形成等式目标和 192 个类别差分约束。保护集合提供 16×7=112 个输出列，不提供训练标签；开发行只报告输出变化，不提供评价标签。

新 input_contract 已检查：NPZ 字节大小/SHA；canonical binding JSON 及其 digest；父 candidate、adapter、base、部署源码、原始输入、extractor 和资源准入身份；feature 与 head binding 一致；原 4/6 mask；norm 层顺序及 binding 中的 norm_reference；主要数值数组 F32 shape；32/16/1 row ID 顺序与跨分区重复；construction labels 与冻结原始数据一致；protection/development 标签字段禁止。非训练原始行也限制为仅输入字段。

协议及这些 artifact hash 本身仍须由外层执行请求的冻结输入清单绑定，且 builder 必须只接受 extractor 的 `COMPLETED_FULL_BASELINE_FEATURE_EXTRACTION` 终态、2 次完整快照加载和 98 次成功 full forward。runner 读到一个自洽 JSON 不会凭空证明其来源；这部分属于实际执行回执链。

原配置父 mask 是四项 `model.scorer.{1,3}.{A,B}`；最新 retained 父另外有两项 `model.act_head.2.{A,B}`。审查副本按原 mask 导出 proposal，并保留对应 mask 数组，已修复初版统一导出六项的问题。configured 父在研究 wrapper 中创建的 action A/零 B 可以用于相同完整输出重放，但不得伪称它是原四 tensor 文件中的已有值。

## 4. 可执行修复清单

### R1：最终范数门应按原 norm_report 原式计算

求解用 `cap=min(.005*sqrt(d_scorer), .0025*sqrt(sum(d_layers)))` 在实数中等价于 profile，但在 F64 边缘不保证与原式比较完全同判。已运行一个纯 stdlib、有界标量检查，12 次迭代便得到：

| 量 | 值 |
|---|---:|
| 父有效权重平方和 d | 1.0108201784875241 |
| 更新平方和 n | 2.527050446218811e-05 |
| sqrt(n) 与派生 cap | 0.005026977666768385 |
| 原 profile 的 sqrt(n/d) | 0.005000000000000001 |
| 原逐层限值 | 0.005 |

派生 cap 门通过，原逐层门拒绝。这是浮点合同反例，不声称真实候选已经触及该边缘。

最小修复：保持 cap 作为求解预算；最终接受另算 `(W_new_F32.double()-W_parent_F32.double()).square().sum()`，使用原式 `sqrt(n/d)` 和 `sqrt(n/sum(d_layers))` 与 .005/.0025 比较。全局分母用与原 norm_report 同顺序的逐层加法。原式结果及两门分别输出。不能以加容差“修复”这个区别。

### R2：解析 NPZ 必须使用已经通过 hash 检查的同一份 raw

`verified_npz` 先 `path.read_bytes()` 校验，随后 `ZipFile(path)` 和 `np.load(path)` 又读取同一名称。若文件在其间变化，解析数组不必对应已校验 hash。外层输入只读机制可以降低该风险，但函数本身没有完成它声称的字节绑定。

最小修复：对已校验 `raw` 使用 `io.BytesIO(raw)`，分别用于 ZIP 目录检查和 `np.load(..., allow_pickle=False)`，或复用同一不可变内存快照。无需增加文件权限、网络或模型工作。

### R3：重放保持 extractor 的 batch-one 路径

extractor 每条输入做 `[1,7,768]` 的 scorer 及 `[1,772]` 的 action 输入；当前审查副本将 32/16 行合批后交 BLAS。数学上等价，FP32 归约和 GEMV/GEMM kernel 却可能不同，固定 1e-5 回放门可能假拒绝正确材料，甚至让接受的数值路径不再是原 batch-one 路径。

最小修复：逐行执行相同 shape，随后拼接结果；保持原容差不变。`torch_port_check` 的扁平 K/H 执行可以保留为额外独立检查，但最终实际 scorer 保护漂移和训练 margin 应基于同一 batch-one suffix 的结果。

### R4：logit 容差不保证保护样本决策不变

例如某两个旧 logits 为 `[0, 5e-6]`，新 logits 为 `[6e-6, 5e-6]`。最大漂移小于 1e-5，argmax 仍然翻转。PRICE 及 ACT/ESCALATE 都存在这个边界。

最小修复：每个分区分别记录 PRICE 和 action 的 argmax flip_count。若本轮承诺的是保护决策，则 protection 的两项 flip_count==0 另作行为门；保留“数值端口容差通过”与“观察到的保护行为不变”两个字段，避免改变口径后难以解释拒绝原因。仍不据此声称独立效用。

### R5：NLL 应由稳定 log_softmax 计算

审查副本先做 FP32 softmax、转 double，再对概率做 `max(p,1e-300)` 后取对数。概率若已在 F32 下溢为 0，后续 double 和截断不能恢复正确 log loss。例如正确类比最大 logit 低约 200 时，真实 NLL 约 200，F32 概率可先变成 0，报告却约为 690.7755。这不是已观察到真实数据出现该数值，而是确定的计算口径缺陷。

最小修复：从已经获得的实际 FP32 logits 转 F64 后执行 `log_softmax`，直接索引正确类负对数；Brier 可继续明确采用实际 runtime 概率。该修改只影响指标读出，不修改候选、标签、阈值或求解结果。当前接受路径没有用 NLL 作门，因此该缺陷不会单独导致候选假接受，但可能误报训练改善。

## 5. 数值接受与失败路径

等式路线固定 224 个训练 logits，只把标签对应 logit 提至至少最大其他类加 .01。margin 路线构造每样本六个类别差分，共 192 条约束，bias 在差分中抵消。两者均不把标签之外的开发输出用作新的目标。

保存为 F32 因子后，`check_factors` 以原始 K/H、直接标量求和重新核查保护和写入；`torch_port_check` 实际执行三个 F.linear，并检查分别 F32 merge 后再 F64 相减的范数。margin 路线还需要真实 FP32 训练 margin>=.01-1e-5；其 `expected` 为候选理想读出，仅用于跨算术路径一致性，真正标签约束由实际 margin 门承担。求解器数值失败不是精确不可行证明。

输入有限性、float32 shape、严格 JSON、同形比较和非有限输出拒绝均已存在。审查副本还为 run() 中的异常写 `status=FAILED`，没有把异常转成 accepted。求解中生成的非有限 report 若无法 JSON 序列化，会进入失败报告；这会损失部分诊断但不会形成成功假证据。模块顶层 dependency import 失败仍依靠外层进程回执，不在 run() 的异常处理范围内，报告时应区分。

固定 upstream 的完整 forward 证据来自 extractor；本次云端是精确指定的 scorer/action suffix 复算。`accepted_port` 不能替代修改后候选的独立全模型执行、泛化试验、owner 采用、冷恢复或下一 job 消费证明。原代码明确 `new_encoder_forwards_in_this_cloud_run=0`、`production_adopted=false`、`independent_evaluation_qualified=false`，这些限定必须保留。

## 6. 成本口径

总 runner wall/CPU 计时在主要 NumPy/Torch/SciPy imports 之前启动，包含两父、两方法、验证、序列化 proposal；不包含完整 encoder 特征提取、输入传输、外层资源申请、Python 解释器启动和计时字段生成后的 RESULT 写盘。应与 extractor 的完整模型加载/98 full forward 成本分别报告，并提供二者总研究链的端到端成本。

`solve_wall_seconds` 仅是求解段：equality 包括其 row_candidate 内的 SVD/因子构造；margin 的 choice_constraints 在计时之前，保存因子及独立验证在计时之后。不得用这两项直接宣称端到端训练加速。ACT 错误成本 3、ESCALATE 0.5 是预测决策 surrogate，代码已明确它不是交易利润或全局 NDU。

## 7. 本分支交付状态

真实 checkpoint、数据冻结、全历史区间曝光和当前源阻塞的新事实见 `CHECKPOINT_DATA_CONTINUATION_ZH.md`。其私有证据覆盖所有本分支新进程终态、完整母快照 hash、两小 adapter、冻结输入、699 MB 区间审计原始回执和当前 source 失效链。没有重复 broker 回放或重启服务。

本审查只修改自己的报告与证据副本。root 对后续 runner 的改动应产生新的 hash；最终运行前需检查 R1–R5 的对应代码与实际执行回执。没有以静态审查或编译成功代替真实 Torch 数值验证。

## 8. 后续静态复核与冻结工具

root 后续修改已经按代码重新读到：R1 最终接受加入实际 F32 合并权重差的原 Python `**.5` 逐层/全局门；R2 两次 NPZ 解析均改用已核验的 `BytesIO(raw)`；R3 scorer/action 与独立检查均改为逐样本七选项；R4 记录两类 argmax flip 并进入保护接受门；R5 指标改为实际 FP32 logits 的 F64 log_softmax。此处关闭的是这些静态代码缺口，仍不代表真实 Torch 输入已经运行。

本次复核版本 runner SHA-256 为 `e51a47710e4cf2b1b1f3757f62be182a15a0e23fb2761dca314b67ab74523f52`，input_contract 为 `2086e74dfcea4a198ea2306d148fa6c14a134ec678d87a95f460dde5d880540a`。

另外实现 `freeze_cloud_run.py`，将已完成的双父 full-forward 终态、三份 NPZ、所有 binding 和六模块源码组成符合既有 private CPU600 合同的独立输入包。它不会派发云任务，也不把私有数组嵌入源代码。源码单文件嵌入验证为 63630 B，低于 262144 B；受控 dependency-import 失败验证产生 FAILED RESULT 和有效空 NPZ，metadata-only extraction 终态被拒绝。这些是打包/失败路径验证，未运行实际特征求解。
