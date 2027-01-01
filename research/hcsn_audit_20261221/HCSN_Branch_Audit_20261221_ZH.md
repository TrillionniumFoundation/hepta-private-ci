# HCSN 分支范围审计：已有成果、主线缺口与本轮贡献边界

基准日期：2026-12-21（America/New_York）。本报告以 main 提交 **95db28a351a65fe6b274d38c3eac8ad2213c71f8** 为固定基准。之后的工作区修改和推送不回写这个比较基准。

## 结论

**仓库已经存在比当前 main 更深入的 HCSN 研究实现。最需要处理的是成果归档、接入和可重放资格，不能把分支里已有的数学或代码重新宣布为本轮首次完成。**

两项直接影响当前工作的发现是：

1. **同一个 166 参数 FV/B3/FIFO QVI 模型已经有独立 NumPy 手工反向传播。** c3a090dc 分支的实现覆盖全部 76 个 hidden 参数、90 个读出参数和固定物理分段上的 15 个输入幅度；有反复 release、五层网格、独立 dense FIFO 前向对照和删除导数路径的负对照。该分支还有全有限时域梯度一致性推导。它不是只有 Torch 自动求导，也不是仅在首次 reset 之前有效。[S1]
2. **原 R22 金融算子已经有包含违约边界的原生 Rust 稳定化分支。** 0640b7a9 的实码保留 10 坐标 Dual，以原 equity ODE 的十阶局部 Taylor 和 quintic 拼接处理近边界；文档和独立验证器已使用与本轮相同的 expm1 Green 表达式作为高精度参照。该实现接受 x∈[0,0.6]，并明确风险通道在 x=0 返回右导数。[S2]

在本次检索范围内，仍未发现与当前 HCSNQ001 格式对应的另一个原生 Rust 全网络 JVP/VJP 或 body 训练入口。27 个选中 tip 中的正式 hcsn_qvi.rs 都与 main 是同一个 blob。**这个结论仅限本报告的名称、路径和源码检索范围，不能升级为全仓所有历史中不存在。** 本轮新增 std-only Rust JVP/VJP、当前格式资格检查和真实训练对照，可以作为原生移植与独立复核成果；不宜声称首次得到完整网络导数或首次发现近边界稳定公式。

另一个研究支系 HX wire 已有不同动力学的 Rust/C++ 全网络前向、反向、Adam 和局部写入，且保留真实多模态实验及负结果。其代码不能直接当成 HCSNQ001 的训练器，但也不能说“项目此前完全没有原生内部训练”。[S3]

## 1. 范围与完整性

### 1.1 分支与内容清单

完整远端 heads 快照包含 **5,844 个 ref**，保存在 remote_heads.tsv，SHA-256 为：

7a59e119b83db1ec40f770acc818b86da3d251bd6459b377f2d2a43ad73fe4bd。

选择步骤固定如下：

- 对 ref 名称应用大小写不敏感表达式 hcsn|rrsnn|rollover|continuous[-_]?spik，得到 243 refs、241 个不同 tip。
- 检查两个仅由 rollover 命中的 tip 后，将独立签名 custody/WAL rollover 和通用 plasticity rollover 从 HCSN 深审集合排除。这一判断依据 tip 元数据和变更路径，不宣称检查了它们继承的全部历史。
- 加入全部 21 个 WSP 命名 ref，以及 1 个 pft-sensitivity-v4 ref，用于核实权重编辑和敏感度的交叉成果。
- 最终集合为 **263 refs、261 个不同 tip**。没有将所有仅含 HIA 的通用基础设施分支混入本项研究审计。

对全部 261 个 tip 获取完整 Git tree，以精确 path、mode、blob 对固定 main 比较；另按 blob 在 main 的其他路径搜索，避免把迁移或副本误算为新成果。采用 depth=1、blob:none 的定向 fetch，并仅按需补充有关 blob。没有 checkout、merge 或删除这些远端分支。

固定 main 的 tree 为 a40e2a5c6200c82e91ccd985dbeeac0b879f7eb4，含 13,870 个 tracked blob。分支内容路径范围是：

hcsn|rrsnn|rollover|continuous[-_]?spik|hepta-neuron|hepta-ndu|wsp。

这个路径范围有意覆盖运行时邻接模块，其结果不能全部视为神经网络算法。

| 去重的 path/blob/mode 状态 | 记录数 |
|---|---:|
| 路径及该 blob 均不在 main | 53,406 |
| main 同路径内容不同 | 277 |
| main 同路径且同 blob | 738 |
| main 其他路径有相同 blob | 1,140 |
| 合计 | 55,561 |

这些数值是跨 tip 去重的文件版本记录，包含旧快照和历史实验产物。它们不是 53,683 个待合并修改，更不是同等数量的 blocker。

四次先行 GitHub compare 均只返回 300 个文件，存在 API 截断，已保留为辅助记录，**没有用这些结果冒充完整 diff**。完整覆盖来自本地树索引。

### 1.2 语义审阅深度

本次形成 52 份明确来源的文档、源码或结果摘录，涉及 15 个 tip。各份文件的完整/局部读取范围、精确 blob、链接和本地副本均在 source manifests 中注明。完整读取若干推导不等于重新证明其全部前提；所有继承实验数值均标为原记录，未在本分支审计中重跑。

另对范围内 449 个 Rust path/blob 版本，即 **389 个不同源码 blob、3,830,915 字节**，完成读取和内容检索。检索 HCSNQ001、hcsn_qvi、b3-new-frame、40-active 和导数/训练接口；14 个 blob 含实际 QVI 模型相关引用。此扫描用于定位，不是对 389 个文件逐行完成语义证明。

因此：

- 261/261 个选中 tip 已完成完整树和对象身份比较。
- 15 个 tip 有具体来源的语义审阅；其余仍是树级覆盖。
- 未全量解压旧归档；未审无相关名称且无相关路径的隐藏实现；未下载所有历史提交。
- 没有把 5,844 个分支都逐文件逐行审阅，也没有对全部 crate 运行测试。

## 2. 与本轮工作直接重合的旧成果

### 2.1 同模型手工 reverse、全参数路径和连续极限

分支 research/hcsn-continuation-20261208-ed4865，tip：

c3a090dc05ece8a6c821cd9fc39fd489ec33d38b。

核心文件 full_network_adjoint.py 的 blob 为 **d8b355fe5fd47fe41a2b65293de886db9d5ca0c2**。已完整读取其前向和 reverse，确认其常数、参数形状和控制律与当前主线 166 参数 QVI 模型对应：

- 8 cells，40 active bins，8 age bins；μ=-0.5、σ=0.25、r=0.5、reset=0.2、delay=0.1。
- 76 hidden 坐标依次为 input 20、bias 8、raw_gains 16、links 24、initial_boundary 8；另有 readout 80、offset 10。
- 相对漂移 μ−boundary velocity；centered FV 通量及两端 half-cell kill；在新边界坐标下做 B3 release deposition。
- 原始 hits 历史保留精确的 m-step release。年龄观测以总 refractory mass 和指数加权统计量代数化，非指数 delay 近似。
- reverse 包含新的 reset location、历史 hit mass、initial B3 geometry，以及边界反馈、call/risk 观测、参数和输入路径。

原报告的粗网格 76 hidden 中心差分最大误差为 9.681811559067444e-11，15 输入幅度为 1.1960725812554251e-10；dense full-age 前向的 features/logits 最大差为 1.1102230246251565e-15 / 5.551115123125783e-16。每 cell 已释放质量至少 1.2148，确实发生反复 renewal。五网格 hidden gradient 对最细有限网格的最大差依次为 2.67883e-3、6.60325e-4、1.57132e-4、3.14219e-5、0。[S1]

FULL_FEEDBACK_ADJOINT.md（blob be13a038f3870872cb129fe81e6052426a19bfcf）给出全有限时域论证，重点是 full future value 的 reset interior regularity、transition insertion、release measure、Volterra resolvent，而非从前向收敛直接跳到梯度收敛。文档明确固定有限参数、内点 reset gap、释放相容字段、固定物理 ZOH partition 等条件；不声称任意延迟、无限时域、FP32 一致性或粗网格精度。

本轮只核实该理论与实码存在、模型相符及原记录范围；没有重新独立审查所有 prerequisite 的证明。原报告 CPU 用时 80.3771906539987 秒，峰值 resident 1,061,488 KiB，属于该资格实验，不能作为训练加速数字。

**集成含义：** 将这一分支作为当前原生 JVP/VJP 的明确先例与独立 oracle 候选。不要把 Python 数学结果直接当作 Rust 的通过证据；仍要做当前代码、格式、实际输入、参数顺序的独立资格检查。本轮 Rust 的固定离散律资格也不能自动认领该连续极限定理，必须逐项说明条件对应。

### 2.2 近边界金融值算子的旧原生实现

分支 research/hcsn-free-boundary-20261213，tip：

0640b7a9b7aa07a98cb56abc32f734222229cc51。

实际 equity_near_boundary.rs（blob **f7b4251858edf68ab42b9f510a5b30a3b0c0bf58**）由原股权 ODE 与 E(0)=E′(0)=0 递推至十阶导数，再以 Horner 法计算 x² 多项式；所有运算保留 10 坐标 Dual。固定物理 box 中 x≤0.0025 使用 Taylor，0.0025 至 0.005 用 quintic C² 拼接，x≥0.005 保留原 A7 算术。channels.rs（blob 175e0c4b1f8bb4505d5370421532568addd45501）确实调用它，接受 [0,0.6]；负距离仍拒绝。[S2]

NEAR_BOUNDARY.md 明示这是 R11 数值稳定化的原生移植，而非新模型；其 60 位独立 verifier 使用 expm1 Green integral、complex-step 物理/状态导数和原生状态导数的 ODE residual。原 native_boundary_verification.json 记录：

| 旧分支资格项 | 原记录 |
|---|---:|
| value rows / Jacobian entries | 1,573 / 2,200 |
| 物理 box corners | 512 |
| x≥0.005 与此前原生程序完全一致的行 | 520 |
| 近边界 equity 最大相对误差 | 5.374182816943113e-16 |
| 最大 scaled Jacobian error | 1.5086282081153946e-11 |
| 最大 scaled native ODE residual | 3.4025352701456987e-9 |
| wall seconds | 311.5217491190001 |

本轮直接 Green quadrature 与旧 Taylor/blend 属于不同数值求值实现；同一金融模型、物理 box、边界条件和 10 坐标目标已有前例。新增工具可说明独立实现和参照形式不同，不能仅凭两份不同数量的检查宣称精度或速度超越；要比较需同一批样本、相同精度阈值和完整时间口径。本次未重跑旧 binary。

风险 F/G 的右导数在边界一般不为零。此原生修复没有把负半轴的常值风险延拓变成全局 C¹，也没有凭定价公式自动产生反复神经发放。

## 3. 其他优先分支的有效增量

| 分支 / tip 前缀 | 已核实内容 | 对本轮的意义与限制 |
|---|---|---|
| hcsn-transport-ggn / ce1e327e74d1 | 96×256 共享 cosine projection，手工 JVP/VJP、GGN 与 PSD transport；encoder 冻结 | 这是 head 优化，不是 HCSNQ001 body。原 joint gate 为 GGN 17/18、BP 18/18；完整 child 中位 GGN 13.879872 s、BP32 10.235189 s、BP64 21.170845 s，未给出对 BP32 同质量优势。[S4] |
| hcsn-boundary-only / e2ee22dd7c31 | dynamic stationary-QVI 根、3 cells/4 active、manual reverse 和 5 参数 L-BFGS-B；stationary implicit JVP/VJP bounds；可观测 event trajectory 下线性编辑 | 模型用 fixed-margin reset，文件明示不是 fixed-absolute-reset Brownian 问题的离散化。teacher、已知物理量和内部观测的成功不能当作现实标签下 166 参数学习。[S5] |
| hcsn-moving-boundary / d6bb277d16ff | 有限 Volterra cohort 的 boundary/reset/drift/diffusion VJP，Torch custom backward，104 FD 导数与 16 direction checks；Colab parity 与 HIA Q31 探针 | 可复用数学方法，状态和核与 HCSNQ001 不同；没有完整原生参数 BP 优势或 HIA 机器证明。[S6] |
| hcsn-boundary-flow / b7b873caf322 | call/risk 加恢复/适应状态、四状态因果边界 receiver、手工 adjoint 与完整轨迹下识别 | 条件很小的无 BP 例子，未解决仅 labels 到未知 hidden trajectory 的学习。[S7] |
| hcsn-hx-wire / f1d6bf24e135 | 不同 HX/debt 通道、16+16 单元、1,786 参数、Rust/C++ 全网络反向、Adam、受保护读出写入；多模态研究记录 | 原生内部训练已有先例。不能把它的结果迁移为 40+8 概率律 QVI 的实测，详见单独对照表。[S3] |
| wsp-checkpoint-study / 7a7083b305e4 | 两个真实 166 参数 checkpoint 的固定 76 body、90 参数 head 写入研究；raw 与 anchored 分别 7 arms | 12 个非零候选的 official split accuracy 都下降，原报告全部拒绝；proxy logit MSE 下降不等于 CE 或任务能力改善。[S8] |
| hcsn-current-adjoint / f5dbb9861674 | continuous finite-DDE custom VJP 与五物理坐标敏感度，有明确前提/失败限制 | 该 README 的局部快照存在 HOLD，不能由此反推后来各分支都没执行；不是当前 native QVI body。[S9] |
| wsp-qvi-local-replay / a8ab43f25016 | 两坐标、一个 anchor 的局部写入与 21 追加状态保留性检查 | 不能提升为全网等价训练或全状态保留；原条件与反例继续保留。[S10] |

最新 boundary-only 分支还保留一次 10,386 checks 中 8 个严格浮点 FD 不匹配的独立复核记录；没有因主要科学检查通过而删掉失败。WSP integrated 的 44-stage 汇总主要是 Laya/HIA 整理，不是新 HCSNQ001 训练。

## 4. 主线原生代码与运行时接入

正式路径 codex-rs/hepta-neuron/src/hcsn_qvi.rs 在选中 27 个 tip 中均为 blob：

2494aed61430e9b3b712dd669d8b1e8de253cc67；

SHA-256 dd67a32894130ac8ea3eac4e6252ba662015fcd0bce209b972b763ed056fed28。

其声明是 research-only CPU inference；正式模块没有 JVP/VJP 或训练接口。另有研究目录中相同源码副本，本索引已按 blob 识别。

c3a090dc 分支还存在 read-only Agentd consumer：

codex-rs/hepta-agentd/src/hcsn_qvi_model.rs，
blob **823f517d87b17586db5f59bfff10ae7f048d9a6f**，
SHA-256 edcfc6d514f0430c28316b4f4b0248df213aa367128b5a92a06edb363e56f709。

它通过既有 signed artifact owner 读取模型并调用 forward；相关 support/test blob 为 302628856cebe828a934a5bd38ea5d841d4a8a6f 和 ba9667c41b0fb45e7151c2ccda0a6e631aa4dbf9。这是值得恢复核验的接入候选，尚未按当前 runtime 依赖编译、测试或合并，不能把对象存在视为产品已经采用。

## 5. 真实训练输入已恢复，不需要重新猜五维编码

从 c3a090dc 的固定原始训练归档，仅恢复官方 train 数据和原 fit/validation split。原 archive SHA-256 为 1ab993099dd0be33c78316837a4edd29f5377957fa7f7ae4f188a9eae40f4fd6。

已依据原 normalize 代码恢复 5 维输入：二维轨迹坐标、首帧为零的二维差分、[-1,1] 的八位置标量；维持 FP32 运算顺序，8 unique frames 每帧重复 10 次。生成的 1,495 例 validation_inputs.bin 与当前主线冻结 development_inputs.bin **逐字节一致**：

ea7433fb6da645255eabed3b2ef3540fdb44fcc0e01ddad47335bb6cbd8430d6。

恢复的 5,999 例 fit_inputs.bin 的 SHA-256 为：

02158986a9070faad0c03ff6ccc6528bad5d745b3b0f1b7b997efa7cafef025b。

schema 为 HCSNI01 后接 NUL，再 BE u32(N,8,10)，LE f32[N,8,5]，最后 u8 labels[N]。源码、白名单提取、split/hash 检查、原 normalizer 和 receipt 位于 hcsn_original_training_inputs。恢复过程没有打开或评估 official test；没有运行模型训练。1,495 development 已反复曝光，后续只可称 development，不能称新的独立 test。

## 6. 决策与仍未关闭的事项

可立即采用的成果是来源索引、已有 NumPy 手工 adjoint 的明确先例、边界稳定化前例、训练输入的准确恢复，以及能说明失败原因的对照记录。它们减少重复发明，不自动构成生产合并资格。

当前仍需分别处理：

- **原生当前格式资格：** Rust JVP/VJP、输入梯度、所有 166 参数路径和重复 release 的数值验证；与旧 NumPy oracle 可额外做跨实现对照。本轮原生测试只能按实际已跑项目陈述。
- **训练证据：** 固定 raw head，以真实 fit 数据比较同目标、同子空间和同预算的 reverse、低维 JVP、finite difference；完整统计训练及评估墙钟。方向导数训练仍使用梯度。
- **泛化：** 官方 test 已有历史研究曝光，不能再被包装成新的盲测；广泛多模态优势需要新的冻结协议和具有竞争力的基线。HX 已有正负证据混合，金融非线性独有优势未确定。
- **运行时采用：** Agentd consumer、训练器和 HIA 路径需分别对当前 runtime 和格式重资格；没有把不同研究模型混成一条已经接通的产品链。
- **全范围语义审计：** 其余选中 tip 仍只有树级核验，无相关命名的历史实现、归档内部代码也未宣称完成。完整索引已保存，后续工作可定向推进。

本报告不建议把各研究分支整体合并。不同状态空间、不同 reset 语义、不同数据暴露记录与不同 loss 的结果应保留各自模型身份。

## 7. 可重放文件与来源

结构化主报告为 HCSN_Branch_Audit_20261221.json。完整树比较为 HCSN_Branch_Tree_Audit_20261221.json；去重内容索引为 HCSN_Branch_Content_Index_20261221.jsonl.gz（SHA-256 5ebaedf2c1267f5cfc337a8a40ab5b71a4109863daa8eb307cc33f0f81f1c5c1）；Rust 源码检索为 HCSN_Branch_Rust_Source_Scan_20261221.json。source manifests 保存每一份审阅文件的精确身份和范围；源副本在 branch_source_excerpts。

- [S1：同模型完整手工 reverse、数值资格与连续极限目录](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/c3a090dc05ece8a6c821cd9fc39fd489ec33d38b/research/hcsn_continuous_boundary/mathematics/fv_adjoint)。
- [S2：旧原生近边界数值实现及独立 verifier](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/0640b7a9b7aa07a98cb56abc32f734222229cc51/tools/hcsn/native_value_channels_r22_20261102)。
- [S3：HX wire 原生训练和实验总入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f1d6bf24e135a15d0ecbd50ef6dce93647f4acb1/research/hcsn_hx_wire_20261214/ROUND2_ZH.md)。
- [S4：Transport GGN 范围和端到端时间](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/ce1e327e74d148d876d3ad6d2276eac7cfed2e7e/qualification/hcsn-transport-ggn-20261129)。
- [S5：Boundary-only 分支](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/e2ee22dd7c3184940e0b9b875ece5aa452694f9c/research/hcsn_boundary_only_20261219)。
- [S6：Moving-boundary renewal VJP](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d6bb277d16ff65ca9af6e193a53b8b6387b49552/research/hcsn_moving_boundary_20261218/renewal_vjp/RESULTS_ZH.md)。
- [S7：Boundary-flow 的未闭合项](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b7b873caf3220b72061592590905df87ff617786/research/hcsn_boundary_flow_20261214/BLOCKERS_ZH.md)。
- [S8：固定真实 checkpoint 的 WSP 结果](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/7a7083b305e4a3d5cf2d31b98e7e90b82a065752/research/wsp_causal_scope_hcsn_20261220)。
- [S9：较早 DDE adjoint 限定](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f5dbb9861674c85ac9711ade9a6f154a8201d6c7/qualification/hcsn_adjoint_torch/README.md)。
- [S10：局部 WSP/QVI replay](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a8ab43f25016ebfc095a6b3ff70346a6550dc1a2/qualification/hcsn_ci_readbacks/wsp-qvi-local-replay-20261124/README.md)。
