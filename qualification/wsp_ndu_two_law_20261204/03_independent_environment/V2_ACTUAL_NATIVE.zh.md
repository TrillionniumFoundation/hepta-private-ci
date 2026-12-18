# v2 实际权重实现与两 law 独立完整验证

## 已完成的结果

v1 的独立环境失败没有删除，也没有通过改环境或降低判据隐藏。后续 v2 将已证明的 WAIT 共同动作编译为真实 Q147 continuation-head 权重，并经过真实 native reader。独立审查从 native scores 重新取 argmax，再计算全部 state/cost values，确认：

**在两套已暴露环境 law、两个固定 public worlds 的全部 792 个 native states 和 5,219 个增广成本 contexts，v2 对 original、belief-only、joint、v1 均非退化；全部四个 law/world root 相对 joint 的 exact difference 为 [0,0]。**

这是已经完成的真实 checkpoint 实现与有限域保留证明。它不是新的 hidden generalization test，也没有部署到 production。

## 1. 候选、动作与实际执行身份

| 对象 | SHA-256 |
|---|---|
| joint parent checkpoint | `1ef287f2a0bbe286116d85167541371377b3e17a6e18846c4447d5e9d9d109f7` |
| v1 checkpoint，完整保留 | `78de5a8e2d3ff38a5e75b53039804c54deeb788c3a095824061dae317d867695` |
| v2 checkpoint | `ea8b040ff293ed1894f569ceb7f272c3771c2506782d19ece91e35f7027516fd` |
| v2 actual native response，gzip | `bf3318de1d6fa702c4e59ec17343eafad7914f9d496c85ec65f0b84f976ce56c` |
| v2 actual native response，raw | `037fe1c5f201fa663563a56fed2c36482687474feec9532423c254f0f1f63ef4` |
| 实际 native binary | `449a86b3614b6222f75219370a46efe484af1134a1ec22516a10ca333eb1e751` |
| 本轮独立审计结果 | `c582774b677b7d69358d36993d978b070d74c8c99acbb1d9193fcd86bc4bd35f` |

v2 相对 joint 的实际动作改变只有 OOD 46、67 的 PUT(4)→REPAIR(3)，以及 OOD 89、136、167 的 PUT(4)→WAIT(1)。其余 787 个动作精确保持 joint。两个 policy 的 graph/law/baseline row fields 逐字段相同，terminal scores 的 F64 bytes 也相同。变化发生在网络权重，不是运行时 state lookup 或 policy wrapper。

原始 binary hash 与历史相同。执行 receipt 记录一次 native process / model evaluation，wall time 为 0.04756589501630515 秒，返回 442+350 个 native states。native 自带 quality 接受用于其原本定义的线性目标；本报告没有把那份接受直接当作 clipped cost-only NDU 接受，而是另外完整重算 NDU。

## 2. 权重实现的独立审查

v2 从 joint checkpoint 出发，固定所有 hidden/encoder/terminal-head 参数，只允许前三个 continuation readouts 的 147 个参数变化。一次预先冻结的 bounded min-L1 HiGHS LP 得到 39 个 stored-F64 weight words 变化，分布于 WAIT、READ、REPAIR 的 w2/b2。即使目标只修改 WAIT/REPAIR 动作，保持其他 787 个动作和 margin 约束也会联动多个 readout。

| 检查 | 结果 |
|---|---:|
| solver 调用 | 1 |
| solver wall time | 0.15943033400253626 秒 |
| compile CPU / wall | 1.541876729 / 1.5541300460026832 秒 |
| 变化 weight words | 39 |
| L1 delta | 2990955959945730085 / 288230376151711744 ≈ 10.37696303866121 |
| L∞ delta | 558396783034920495 / 576460752303423488 ≈ 0.9686640084406043 |
| 冻结限额 | L1≤128，L∞≤16 |
| 最终预声明 margin | 2⁻²⁰ |
| 独立 exact affine action constraints | 651，全部通过 |
| 最小 exact frozen-feature gap | 1.9073486313735393e−6 |
| exact affine dot 与真实 native score 最大差 | 1.8294666520593537e−15 |

本轮逐参数 binary comparison 证明只有上述 continuation head 修改；原 hidden feature 来源的 checkpoint/public/state 身份也完整核对。根据 exact stored weight 与 frozen hidden F64 words，重新计算所有 action comparisons，不依赖 LP 返回的 success flag。然后单独验证 actual native scores 的真实 argmax，避免把 exact-dot 可行性误当作 native 浮点运行结果。

LP 的“Optimal”是浮点 solver 状态，本报告没有 exact dual certificate，因此只主张 exact stored-weight **可行性**，不主张全局 L1 最优已严格证明。15 项极小 internal twice-margin residual 不触及预声明 final margin；全部 final margin 约束通过。资源 receipt 的单核与单线程控制由实际 compile launch 保留。

这是一个不使用 BP 的有约束 affine weight edit，不能据此推导一般 foundation model 可以不用 BP 训练，也没有与等目标、等质量 BP 方法做速度对照。

## 3. 实际 native 动作驱动的两 law 完整 DP

`audit_v2_native.py` 不调用 solver/model/native，不导入 source evaluator 的 DP，也不从 hypothetical witness 表读取 v2 actions。它读取真实 response 的 F64 score words，独立 argmax 得到策略；独立重建 graph 与 augmented fee domain；使用 exact Fraction 和概率 box∩simplex 顶点枚举计算 values/differences。

新 CTMC law 的 probability bands 由先前 80 位 directed interval 计算生成，并经独立 100 位 full-forward filtering 审查；它们的全部 immutable hashes 被本轮绑定。旧 law 使用 actual native graph 自带 bands。两 law 的费用、动作、状态、encoder 都固定，仅评价概率律不同。

独立重算共 **52,190 utility values、52,190 utility differences**，CPU 4.897725106 秒、wall 4.923584249998385 秒。最后一组 comparison 特意保留 v1−belief-only 作为控制；新 law 的 OOD 89、136、167，24 个增广失败再次精确出现。

下表的状态计数在两 law 中相同；每一项负数与不确定数都是零：

| 比较 | IID 原状态 正 / 零 | IID 增广 正 / 零 | OOD 原状态 正 / 零 | OOD 增广 正 / 零 |
|---|---:|---:|---:|---:|
| v2−original | 197 / 245 | 1138 / 1872 | 161 / 189 | 943 / 1266 |
| v2−belief-only | 195 / 247 | 1124 / 1886 | 106 / 244 | 534 / 1675 |
| v2−joint | 0 / 442 | 0 / 3010 | 5 / 345 | 34 / 2175 |
| v2−v1 | 0 / 442 | 0 / 3010 | 3 / 347 | 24 / 2185 |

| 环境 / world | v2 root value | v2−belief-only root |
|---|---|---|
| stored native / IID | [0.25760550269197774, 0.2576055026959479] | [0.006383190980711291, 0.006383190984457679] |
| stored native / OOD | [0.5110861157841230, 0.5110861157869439] | [0.4874005907344908, 0.48740059073988073] |
| normalized CTMC / IID | [0.2813601941219005, 0.28136019412190066] | [0.006551721840317471, 0.006551721840317697] |
| normalized CTMC / OOD | [0.5139617979427705, 0.5139617979427706] | [0.46961763670449874, 0.4696176367044991] |

四项 v2−joint root difference 都是 exact `[0,0]`，不只是浮点显示接近零。五个修改点均在完整 legal graph 内、并且不在 joint 的 root support 中；所以反事实全状态改进与 root 不变一致。

## 4. 到此闭合了什么

已闭合的是：原先 v1 在独立 CTMC reference 中的 3 个 state / 24 个 cost-context retention 失败，经过一个有推导的共同 WAIT 动作方案，成为 **真实可实现的网络参数编辑**；在两套已明确且已暴露的 law 上，全域非退化与 root 收益保留同时由独立算法验证。

原 `REPORT.zh.md` 的 v1 失败、`COUNTEREXAMPLES*.json`、全部负比较、旧 v1 checkpoint/response 均未覆盖。v2 利用已经观察到的 alternate-law 失败选择动作，并在这些已知 worlds 上编译；因此不能作为新 hidden-world 或新任务泛化证明。局部 continuous-cost 与 posterior rectangle 证书仍有价值，但也不能把它扩张为任意全图 environment uncertainty、整个 foundation model 训练或去中心化系统安全性的证明。

可复核入口是 `V2_NATIVE_TWO_LAW_AUDIT.json` 与 `V2_NATIVE_TWO_LAW_DETAILS.json.gz`。后者 gzip SHA-256 为 `d36d690f0a1c8efefff2cec7f3a47a6c89ab195265a36bfba4cc76fe1bac2c41`，保留每个 law/world/state/cost 的 exact Fraction value/difference，不只保存汇总分数。
