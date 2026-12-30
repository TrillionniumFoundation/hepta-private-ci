# 项目原件证据与 profile 边界

本批全文阅读了 SOURCE_ARCHIVE.json 中 8 个代码原件。该归档保留完整逐字文本；CHECK_SOURCE_ONLY.py 只读取文本、计算身份和检查 JSON/语法，不 import 或执行任何模型。Python 原件由正常 Git connector 获取；三个 Rust 原件从本地仓库全文读取，Git blob 与既有固定 tree 85f378d4738b655294ff3b31647a2817ba87232c 的库存逐字身份一致。本地工作树 HEAD 较旧，不冒称本地已 checkout 85f；语义结论绑定相同 blob。

## 1. 原件清单

| 文件 | Git blob | 字节 |
|---|---|---:|
| codex-rs/hepta-neuron/src/hcsn_pen_phase.rs | 74946f3a54486a8d9f191001baa418d0e1bd1ea7 | 7863 |
| codex-rs/hepta-neuron/src/hcsn_qvi.rs | 2494aed61430e9b3b712dd669d8b1e8de253cc67 | 18313 |
| codex-rs/hepta-neuron/src/shared_encoder.rs | de693d7e60bbee25ce132f63c6c93d643e65f5a7 | 11146 |
| tools/hcsn/first_passage_reset_20261229_r2/model.py | 1e4d6aab845791080caacdcb9c0280e93e463b23 | 5834 |
| tools/hcsn/direct_stem_20261227/upstream/model.py | 36f6c71d0b01cfab16bb28f2d6e22041587444cd | 13012 |
| tools/hcsn/linear_work_scan_20261228/scan.py | a9508396c3a09e0757587867ced320cf1a786d59 | 4689 |
| tools/hcsn/linear_work_scan_20261228/second_order.py | 94f65fe9bc2ba152ad2ada3e54c751b86e922108 | 2130 |
| tools/hcsn/linear_work_scan_20261228/second_order_stem.py | 3a391b1465b265a1ca64beca0d4616c56012bc84 | 1708 |

每件的 SHA256、行数和复核 blob 由 SOURCE_PINS.json 给出。身份校验服务于来源完整性，不涉及密码分析。

## 2. HCSNPD01 的已读事实

完整 hcsn_pen_phase.rs 共 219 行。固定 STEPS=8、WIDTH=24、CLASSES=10、KNOTS=1025；每个 predict 从零 state 开始。源码 162–173 行的 sigmoid table interpolation 是分段线性；178–188 行给 drive、free voltage 和 hit/reset；192–194 行组合 filtered、phase 与 shape。181 行以 free>=0.5 触发分支，spike_count 在事件处跳变；不存在从 spike-count 跳变直接推导 logits 跳变的证据。

readout filtered+phase 的结构可能在 reset 界面抵消项，本文明确保留该可能性。要用它必须对完整多步复合另证接合，并同时处理 table knot、clamp、shape 的数值分支。49–56 行 argmax 与 f32 tie 行为是离散输出语义。此文件没有 generic global NDU 或 encoder/body 参数 backward 资格。

参考原件：
https://github.com/TrillionniumFoundation/hepta-private-ci/blob/85f378d4738b655294ff3b31647a2817ba87232c/codex-rs/hepta-neuron/src/hcsn_pen_phase.rs

## 3. HCSNQ001 的完整 law-state 与 B3 接合

hcsn_qvi.rs 共 541 行。profile 明确 166 参数、8 cell、40 active、8 remaining-age、escape ledger、固定 dt=0.0125，forward 长度上限 16384；输入为外部归一化 5 feature，目标为 ten-class logits。246–258 行学习初始 boundary 并 deposit，262–304 行使用旧 boundary/law state 构造 drive/target/velocity，305–358 行完整 forward。362–392 行 State 保留 boundary/active/age/escape，而不是 scalar hazard。

414–441 行 deposit 使用四点 cardinal cubic B3；floor 只选择支撑槽。对 coordinate=m 的左右极限，用同一全局索引排列：
- value 在 (m−1,m,m+1) 是 (1,4,1)/6；
- 一阶是 (−1/2,0,1/2)；
- 二阶是 (1,−2,1)；
- 进出支撑的外侧槽 value/一阶/二阶均为 0。
四槽有效时 total 在实数精确算术恒 1，因此归一不破坏 C2。boundary 的线性 coordinate 映射只引入相应 scale。浮点舍入、数组合法域和模型误差另证；本结论不靠对 floor 求导。

482–541 行为显式 Euler active drift-diffusion 和 exact remaining-age queue；reset release 以 NEW boundary frame deposit，顶部丢失进 escape。law_step 包含 nonnegative transition/stay 检查和 mass 检查。这是可考虑取得二阶 primitive 证据的明确有限离散模型，不等于真实连续 Brownian law 已准确，也不等于全 NDU backward 已存在。纯代数参数界见 THEORY_ZH.md §12.3，没有执行 law_step。

参考原件：
https://github.com/TrillionniumFoundation/hepta-private-ci/blob/85f378d4738b655294ff3b31647a2817ba87232c/codex-rs/hepta-neuron/src/hcsn_qvi.rs

## 4. 单日期 first-passage law 的范围

first_passage_reset/model.py 共 124 行。文件首段直接限制为 single date / fresh active state，非 moving-boundary general solver，也非 restartable scalar-state。7 个输入是 initial distance、reset distance、drift、sigma、refractory、duration、tilt。_hit 返回 Brownian CDF 的 log 和 4 个解析 partial；evaluate 返回 mean、second moment、logMGF 及 3×7 Jacobian，使用 tail probabilities 和 finite count accumulation。

文件说明这些导数针对 real-valued law，不针对机器 clipping/underflow；没有独立 risk Jacobian，也没有 Hessian。剩余时间阈值、eta=0 和 floor 决定有限尾项的表示，都需要在实际采用的二阶目标中证明极限/数值误差。本批没有据此制造新 oracle label、复用为其他 Markov kernel 或运行统计实验。

参考原件：
https://github.com/TrillionniumFoundation/hepta-private-ci/blob/85f378d4738b655294ff3b31647a2817ba87232c/tools/hcsn/first_passage_reset_20261229_r2/model.py

## 5. input-frozen Erlang 与一阶/二阶 scan

direct_stem/upstream/model.py 共 246 行。文件明确 NEW specialization：rates 依赖层输入，不依赖本层 previous boundary；这正是 token map affine/associative 的限制。它不是 Brownian QVI 或 live RK4 的替代证明。

channels 39–47 行的精确实数式：
    put(x)=(1+3 max(x,0)) exp(−3 max(x,0)),
    hit(x)= (5/8+x/2) exp(−2x), x>=0;
            1−(3/8)exp(2x), x<0.
0 附近 hit 的 clamp 不活动。hit 的左右 value 为 5/8、一阶 −3/4、二阶 −3/2 与 1/2；put 的左右 value 为 1、一阶 0、二阶 0 与 −9。故为 C1 非 C2。另一个独立 agent 根据精确分段式纸面核同；没有 import 或数值求导。C1,1 路线可用一阶接合和各片二阶上界，但完整模块仍要检查 affine_coefficients 的 near-series/exact-tail 分支、归一化分母、dtype 和全部参数依赖。

scan.py 共 112 行。custom _RenewalAdjoint.backward 标注 once_differentiable；完整 first-order adjoint 不等于 second-order graph 可用。second_order.py 共 45 行，是另一个 profile；它保存 original coefficients、重新构造扫描，并返回包括 initial b0/a0 的 7 个 pullback。second_order_stem.py 共 31 行把该 profile 接在同一 upstream affine coefficients 上；没有消除 upstream 分段边界。读到二阶接口能力不能当作已经验证的 full Hessian uniform bound。

参考原件：
https://github.com/TrillionniumFoundation/hepta-private-ci/blob/85f378d4738b655294ff3b31647a2817ba87232c/tools/hcsn/direct_stem_20261227/upstream/model.py
https://github.com/TrillionniumFoundation/hepta-private-ci/blob/85f378d4738b655294ff3b31647a2817ba87232c/tools/hcsn/linear_work_scan_20261228/scan.py
https://github.com/TrillionniumFoundation/hepta-private-ci/blob/85f378d4738b655294ff3b31647a2817ba87232c/tools/hcsn/linear_work_scan_20261228/second_order.py
https://github.com/TrillionniumFoundation/hepta-private-ci/blob/85f378d4738b655294ff3b31647a2817ba87232c/tools/hcsn/linear_work_scan_20261228/second_order_stem.py

## 6. 共享 encoder 接口目前保证什么

shared_encoder.rs 共 361 行，14–33 行是 Q24 input/output 身份；35–95 行保存一个不可变共享 feature artifact；146–153 行 driver 只有 encode forward；202–227 行每请求一次物理 encoder 调用并向所有 cell 分发同一 immutable slice。后续检查 input/output digest、generation、feature/cell 数量和 Q24 range。

这些是重要 runtime 合同，但没有 JE、D²E、浮点训练计算图或 quantization error bound。当前 NDU 训练若要接 neural encoder，应增加独立、明确参数/状态身份的 training jet/evidence adapter；不可把整数特征接口暗中解释为 differentiable neural encoder。

参考原件：
https://github.com/TrillionniumFoundation/hepta-private-ci/blob/85f378d4738b655294ff3b31647a2817ba87232c/codex-rs/hepta-neuron/src/shared_encoder.rs

## 7. 依赖的实际/理论父件

R362 adopted theory：
blob 58a4afddd049d2f19807e06f289e57b2b0403ef7；
16319 B / SHA256 9e3dea70b4e2be2494ef406145244abf71c006b4f94743c7cae2ec2b8dba7ec7。
非零 critic 实际 saved-only 独立审核包：
blob 236491017f11c35e1aec88a93fce0f9b2fc75978；
115151 B / SHA256 036bf73da2920428a717f7b42fa006a0ebdcdda1c1d4a778eb47e8d27347dc97。
其中 3262 项独立算术检查已实际执行，未 import 候选/重训；R362 正常 Colab 收集与 release confirmed 的 live 观察由 Root 提供，子 agent 只检查公开保存回执。

R363 固定 source-only 包：
blob 6b98bfeb8c194109a8e109c3630fceb8754e82f6；
118289 B / SHA256 65e363a6e8ef9cad5f0ae6daf76dd774df313051f656814c67343ddca7d17080。
固定候选 blob 7d807577e72cfb283319cb3e5f7617b2d9b450ab；
51847 B / SHA256 72f19c0c9ef17617f29dc90ec639630328ee80d1351a7837e3aaa14ef822317e。
独立反例审阅 c9e6a9a00a2db60f076d071be68bd123299adeec；
8309 B / SHA256 01941cc78d9b4fa549762db789d702a4dac61313879285ab7b21745ad521ed0b。

Root 最新报告正常 R363 唯一执行仍 allocation unknown / kernel 0，无科学原件；本文没有执行/重派 provider 请求，也没有改 R363 菜单。该状态是 Root 提供的观察，本文不做新的 live 主张。Root 已将 R363 来源等普通发布到研究分支 head 95e129d0d5fb51a31b4776bdccefe52d2b97d831；本子任务仍只允许创建不可变 blob，不改普通 refs。
