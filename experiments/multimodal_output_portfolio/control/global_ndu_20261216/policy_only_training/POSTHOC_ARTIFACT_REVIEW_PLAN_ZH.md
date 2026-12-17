# 实际单轮训练制品的只读后验核对方案

状态：前瞻设计，尚未读取本轮实际训练输出，未执行核对器。只有确定性制品检查；不调用 RNG、不 import 原 actor、不重放物理轨迹、不增加一次更新。原训练触发提交为 `75efa615069a17bffe373022acec822e7348e7e3`；实际 run/job/artifact 身份必须由原始回执补齐，不能用本设计生成。

## 1. 冻结来源与入口

| 对象 | 原 Git blob |
|---|---|
| entry | f4bb6270d3d64887a20a66021149886129a082c5 |
| round_io | 943b83f506a8e675779f417389ab141aebca1e23 |
| policy-only step | e608fb62e6bfd9df7615c1b3eb3be48bbd24cae5 |
| collector | ab1ab98344b197e59ffae591afb2c5a2ec3bfba3 |
| actor | 39a098712a83959c9484a92588299a60b7d1aa37 |
| utility | a30362c156377ba8538e813210a15735d5bf9fc8 |
| degree-one cotangent | 4288aef86f1b57718c6d499f5feaf88127c36c4f |
| inner manifest | 77d10880dba375e7387729e0faef1a70c299142f |
| outer RUN | 4033b5eb92606807133bfeeba7edc1174e2b51ca |
| 已发表梯度重建说明 | b4b7d16aba1a9db29ca166adc071aaa6ca208d92 |

这些来源分别定义制品格式、科学算法与运行范围。新核对器只读已取回的普通文件，明确拒绝 pickle/object array、非有限数字、重复 JSON key、非法路径、重复 NPZ 成员或缺失的必需原件。它不能用自己写出的 summary 替代实际 supervisor/Actions 终态。

建议入口接收：原 artifact ZIP 的外部 SHA256 与已验证目录、原 run/attempt/head、外部已绑定的完整 artifact manifest，以及 create-only 的核对输出目录。下载/解包/令牌处理由独立传输程序负责。核对器对输入前后再核身份，源目录须独占稳定；不宣称能抗恶意并发路径替换。

## 2. 分层结果，不把部分一致性升级为科学接受

输出 `artifact_review.json` 的独立层：

1. `source_and_artifact_identity`：实际 ZIP、源码、26 个 outer pins、inner manifest、原件清单、前后身份。
2. `cohort_and_accounting`：完整路径数、索引、合法动作、账本、费用、调用计数和参数身份。
3. `deterministic_numeric_diagnostics`：由保存的数值重组 Q/R/配对统计与 85 维梯度，注明每种算术口径、误差和不可恢复的中间字。
4. `statistical_scope`：固定16个heldout prompt的目标、配对关系、随机输入假设、失败语义与未知误差。
5. `accepted=false`、`training_rerun=false`、`trajectory_replay=false`、`rng_calls=0` 固定。

结构错误可以明确失败；高精度重算间的差值是诊断值，未经事先证明的容差不能自动变成“数值验证通过”。完整 round 失败时只报告实际到达的前缀及缺失项，不从零散日志补造 2576 条路径。

## 3. 2576 条原始调用与参数不变量

四组 trace 按 prompt-major、replica-minor 必须分别恰有：

| 标签 | 形状 / 完整行数 |
|---|---|
| train | 16 × 32 = 512 |
| incumbent | 16 × 64 = 1024 |
| candidate | 16 × 64 = 1024 |
| static_stop | 16 × 1 = 16 |

每行唯一的 `(prompt,replica)`、顺序和字段须与 collection、scores/proposal、round_result 的原始计数相符；不跳过失败或非法 world。总共2576次原 actor 调用，不把每个prompt称为只调用一次encoder。

初始147坐标必须与冻结构造逐字一致：encoder identity，四decoder行(0,0,0,4)、bias=-2，其他零。训练块仅 `[42:127]`；候选的其余62项逐字不变，incumbent逐字等于initial。核 `candidate_frozen_before_evaluation.json` 中参数原始数组SHA与proposal一致，且原始trace/配置仍显示一步SGD、learning_rate=1。数组字节顺序/dtype/shape明确；不得只用近似 allclose 验冻结参数。

候选更新可用原保存的loss gradient检查：本轮phi0=0、LR=1，候选应为原更新的负梯度；signed-zero等IEEE细节分别报告，不能把bitwise不一致藏在数值相等里。

## 4. 固定历史上的预算、状态与费用核对

使用原整数预算：B14、H4、init2、policy1、refine=(2,3,3,4)、decoder reserve2；gamma=1，原price字为0.01。这里重建的是保存历史的账本，绝不重新产生动作/物理样本。

- 初始化spent=2、reserve=2、remaining=10。每个paid decision先证明仍可支付policy+至少一个refine，再扣policy。合法refine集合依扣后remaining确定，最后加STOP。
- `decision_index` 等于此前refine数量。显式STOP计一次policy，随后无其他event；budget/horizon强制终止无虚构STOP调用。该预算最多3个paid decisions。
- refinement只改选中channel；sample.count覆盖last_count而非累加，sample.gap直接进入该channel下一状态。其余channel逐字不变。校验保存的before/after/terminal state与相邻event连贯。
- 每个refine应有且仅有一次physical/sample/log-density/update计数；decoder一次、scalar heads4次。static为0policy/0refine、1encoder/1decoder，仍收init/decoder。
- 每笔ledger始终非负且三项和14；decoder最后消耗已保留预算一次。整数账本准确核对。
- 按原先后次序累积原费用字，并与trace及NPZ的discounted_cost核对。另给exact Fraction解释，以区分0.01的F64字与数学1/100，不把两者的舍入误差误判为多收费。
- control_time只核保存duration的累加；不重新求drift、sigma、duration或reset law。

## 5. 同一输入、不同策略路径的配对核对

按 `*.rng.json` 的shape/dtype/raw-element bytes SHA逐项绑定已保存的train与heldout三个数组。train为[16,32,4]，heldout为[16,64,4]；种子和PCG64状态必须与固定合同相符，但此处不重新生成任何随机数。

对incumbent/candidate的每个event，`action_uniform` 必须逐字等于同一heldout `[p,m,decision_index]`。两臂允许采取不同动作、具有不同路径长度；不得为了对齐而删world或改变normal/exponential索引。static16项按prompt广播到64项只是对照计算，没有1024次static actor调用。

可选的原动作一致性检查仅比较保存的U与保存概率：以Fraction逐字转换，核前缀和 ≤ U×总权重 < 当前前缀和，保留原 `_choose` 对“归一化的表示权重”的定义。它不产生新动作，也不等同于证明理想softmax采样law。

原trace没有逐event保存传入的normal/exponential字；只能核原共享数组/索引合同与源码绑定，**不能不重放就独立证明每个count/gap正是那两个base字的物理函数值**。后验报告必须保留这个观察边界。

## 6. Q、return、配对统计

用保存emission和固定onehot target计算
`Q=1-mean((emission-target)^2)`，
`R=terminal_discount*Q-discounted_cost`。
training对proposal的Q/R，evaluation对scores的Q/R逐项比较；记录最大残差、具体索引和算术实现，不调用原scorer模块。

检查候选、incumbent、static的utility/partition、descriptive CE、两组paired_differences与原summary相容。静态baseline仍从16次实际static制品取值，不替换为解析理论值。CE_plugin继续标为描述量；不能对1024条world假称1024个独立prompt。

η、费用等常数若用于严格参考，应先明确取源代码F64表示值还是理想十进制常数。两者不能无说明混用。80/120位Decimal相互接近只作为独立数值诊断，不称严格包络。

## 7. 85维梯度：只出现一次policy score

沿已发表 [TRACE_SCORE_RECONSTRUCTION_ZH.md](TRACE_SCORE_RECONSTRUCTION_ZH.md)：

固定history时features不依赖phi，物理law参数与decoder均被冻结。每次paid decision在合法动作上构造
`v=1.5*(1-tanh(raw)^2)*(onehot(action)-p)`，
梯度为row-major `outer(h,v)` 加5个bias项，非法动作置0。对本轮train初始phi=0，tanh导数因子恰为1，只需原trace保存的h/p/action。逐路径求和；显式STOP一次，强制终止零次；**不加入reset score或重复policy score**。

理想算术的loss gradient为
`-sum(u(R_pm)*S_pm)/(16*32)`。
程序对应的degree-one DP数值权重须另列：对M=32从反向递推确定w，而不能默认每项逐字等于1/32。仅重建这个短标量系数算法允许，不执行任何轨迹/模块。候选loss gradient全部85坐标与该重构量比较，同时保留理想1/32参考，区别算法结构与舍入。

限制：原proposal只保存每world R和每prompt utility均值，**没保存每world原Torch transform的u字与反向DP中间量**。新exp重算必须标为新确定性参考；不能据此称原Torch每步逐字还原，也不能反推理想连续law无偏。exact Fraction只能精确求“所选表示因子”的数学和。误差未知时仍不设数值科学接受。

## 8. 最小交付与执行边界

若实施，先给父agent审阅一个独立只读validator，冻结其源/依赖/误差口径；不改已运行entry，不增加随机cohort。直接消费一次真实ZIP回收结果，不创建第二个训练或接口CI门。原件保留不改，新目录仅写review JSON、85坐标诊断表与所引用的source/artifact identities。

本设计可关闭身份、调用/费用、冻结参数和一次score接线的可观察问题；它不证明执行law与理想SDE相同，不证明训练批次/固定PRNG种子为真实IID，也不证明新teacher的bounded85维策略类或本轮一步更新已超过static。收益判断另按固定heldout目标和事先接受合同处理。
