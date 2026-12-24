# 来源、身份与阅读范围

本稿的连续状态模型、条件验证、式 (5)–(11) 以及实施分层是本次推导；不是原论文中的大模型最优性结论。引用只指向已经读取的项目原件或原始研究文献，没有使用二手综述充当定理来源。

## R1

[NDU_FBSDE_SPEC.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8ff72549f6972c29fa4466e1b77be918ad353b83/docs/learning/NDU_FBSDE_SPEC.md)，Git blob d7ecc62df03eb1cf9456787b5cc7d916c414b258。
完整读取 374 行。使用前向偏好与后向效用、任务边界、联合 martingale 表示、条件 Z 回归、学习/推理时钟和 selected snapshot 的定义。它是规范，不是本文全部条件已被实际 backend 满足的证明。

## R2

[NEURAL_BIOMIMICRY_SPEC.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8ff72549f6972c29fa4466e1b77be918ad353b83/docs/learning/NEURAL_BIOMIMICRY_SPEC.md)，Git blob edd13a6bfe240b93fb2a7836c7f98de68a34660d。
本轮读取第 1–329 行的形式模型、共享参数、容量条件和训练接口；不声称完整复核其余章节。引用范围是 Cell/Stem/局部状态定义、隐藏状态与偏好区分、有限容量及训练边界。

## R3

[shared-stem-multimodal-ndu-fastpath.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8ff72549f6972c29fa4466e1b77be918ad353b83/docs/design/shared-stem-multimodal-ndu-fastpath.md)，Git blob dfac1dfdcd5696ba9fa7fbccd76b2aa6d453e468。
完整读取 358 行。这份历史设计描述共享 Stem、模态前端/输出头、对齐与成本；其研究状态不能代表更新后的所有实验进展。

## R4

[shared_encoder.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8ff72549f6972c29fa4466e1b77be918ad353b83/codex-rs/hepta-neuron/src/shared_encoder.rs)，Git blob de693d7e60bbee25ce132f63c6c93d643e65f5a7。
完整读取 362 行。使用 owner 调用 driver、输入/输出身份、generation 校验与不可变 Arc 共享；不据此推断实际全模态 driver 或信息充分性。

## R5

[RECURSIVE_UTILITY.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8ff72549f6972c29fa4466e1b77be918ad353b83/codex-rs/hepta-ndu/RECURSIVE_UTILITY.md)，Git blob 7d706fac79df55512ce6af6af6012c05e6d99a3b。
完整读取 41 行。该对象是有限 Q32 加性、裁剪标量后向递归，其范围与一般随机 NDU 分开记录。

## R6

独立有限 entropic 说明原件：
/home/qian-qi/.cache/ndu-native-finite-bellman-reference-282018167c22-v1/THEORY_AND_INTERFACES_ZH.md。
完整读取 73 行、8069 字节，SHA256 8f7815ac89b22e6919bfa97d756c8db7d0f5b68de6ea0e63cc88006bb1bf7fbd。
同根 FROZEN_BRIDGE_PROTOCOL_ZH.md 完整读取 54 行、5055 字节，SHA256 3c5f97dd368de02b7c2d0e4f8308e18fd728a9ad0636db19ad1041ded3b27e61。
同根 SOURCE_MANIFEST.json SHA256 2b6a8fb95c29b2bb747d62ccc5d6460c5f6659365907a6169401e35d716d4216。

其绑定的 Native V3 commit 为 ca4bf923d0be4ce3679f4a067134b1d0a81513c3；可回读的核心源为 [joint_entropic.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ca4bf923d0be4ce3679f4a067134b1d0a81513c3/codex-rs/hepta-bellman-operator/src/joint_entropic.rs)、[joint_portfolio.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ca4bf923d0be4ce3679f4a067134b1d0a81513c3/codex-rs/hepta-agentd/src/joint_portfolio.rs) 和 [modality_portfolio.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ca4bf923d0be4ce3679f4a067134b1d0a81513c3/codex-rs/hepta-ndu/src/modality_portfolio.rs)。
本稿不把独立参考求解器或其协议文件当作这些 Native 源已经采用真最优 continuation 的证据。

## R7

一般递归证明原件：
/home/qian-qi/.cache/ndu-general-recursive-finite-dag-theory-282018167c22-v1/revision_02/THEORY_ZH.md。
完整读取 174 行、13536 字节，SHA256 7a314748e471b15445d545914a5f4f660e8dc85ee4d7ebb8b9ebdb62da643d42。
同目录 SOURCE_MANIFEST.json SHA256 f6b91ed3bbfca2c17c6445eabb699b2f90fdc3e34ebe84f6bd340e18b05f5f7a；SOURCE_BINDINGS.json SHA256 3bd8a2c7bd0bce9631e416d02c3cdcc47dca45a168bf2e48d8bbf494d7c57684。
已读证明覆盖完整有限 DAG、单调性、有效域 Lipschitz、可拼接政策类、残差/模型/选策误差、联合律 modulus、共享参数反例以及递归与终端 CE 表示条件。
本次未重新运行该参考的任何数值例；其最终 Git 发布标识未在本稿自行猜测。

## R8

[PAPER_TRACEABILITY.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8ff72549f6972c29fa4466e1b77be918ad353b83/docs/learning/PAPER_TRACEABILITY.json)，Git blob 58fc422b753dce1992bb95b80a79adeea72d486e。
本轮完整读取其中三条 NDU 项：Neural Foundations（SSRN 5072524）、Universal Preference Approximation（5125219）、Existence and Uniqueness of Neural Differential Utility（5267854）。
这些固定条目的锁定范围均为 publisher_abstract_statement_only。本稿没有引用未读的原论文定理条件，也没有将该旧追踪状态扩大为对其他后续论文审计工作的判断。

## R9

hard MAC S3 停写源码根：
/home/qian-qi/.cache/ndu-root-law-bias-hard-mac-execution-source-282018167c22-v1/s3_review_v1。
MANIFEST.json SHA256 a9d6dc3f2a6ae94f64bbc7504c355e3276f6660e28c928aa9478e7fd1bb0180f。
本次方法论直接引用已完整读取的 source/hard_mac_actual.py（SHA256 f3734330b622a7f42c673da296627e41369c0ea35f09e9d38ca8e4ab18d54359）与 source/root_acceptance.py（4a0714ecd4707ec0eb9d622d61bacef68fd851e3323b829a17e4b9daadae6852）的实际整数路径成本身份、512 输入根混合及统计单位。
另已静态读取 backtrack_math.py（b41a46245d62c80b422dbaff7b34a1f0ebc753e62b29df6bd951a834e9a17682）与 backtrack_state.py（be8a6c40b3ffff1331fe8dc8d21406c0d6d5f2adb2b1e335771ded8644347fb5）。
这里只引用冻结源的语义；没有读取任何本轮新增 S1/S2/S3 科学数值、USPS 或 holdout，也不声称该阶段已经成功执行。

## R10

完整读取的 HIA manifest：schema hepta.hia.agent.manifest.v1；catalog SHA256 61325aadc2fa6740c84037227c9410f5e299267d908cfbbd0be6b05eedfbfbf8。
artifact URI hia://artifacts/55e2e5105fec409f842905c2cbf9272e，SHA256 d05cf5c78bed8da1cb9486f307097e4a2303780dd76da1c7ee44bafbee08969c。
状态 implemented_bounded_profiles；cold_start_learning_or_net_benefit_proved=false；未知外部成本保留 null/incomplete。
该读取不含任意目标后端 opcode 能力或本次论文公式的 HIA 实现；文中的接口用途是实现建议。

## P1

Robert C. Merton，Optimum Consumption and Portfolio Rules in a Continuous-Time Model，Journal of Economic Theory 3 (1971), 373–413，DOI [10.1016/0022-0531(71)90038-X](https://doi.org/10.1016/0022-0531(71)90038-X)。
已读取[原始论文 PDF](https://www.sfu.ca/~kkasa/Merton_71.pdf)的题录、摘要及引言，核对连续消费/投资组合控制的原问题。
[MIT 原始工作论文记录](https://dspace.mit.edu/entities/publication/45b93de3-551e-475d-9d42-4724ecd84484)另作书目核验；本稿没有引用其未下载文件的内容，也未把金融闭式解移植到输出生成。

## P2

Darrell Duffie and Larry G. Epstein，Stochastic Differential Utility，Econometrica 60(2) (1992), 353–394。
[作者提供的原始 PDF](https://www.darrellduffie.com/uploads/1/4/8/0/148007615/duffieepstein1992.pdf)。
已读取引言及第 6 节 The Bellman Equation、命题 9 的条件和验证结构。它支持递归效用与动态控制的历史数学连接；本文的资源、停止、神经状态及一般 z 依赖模型是明确列前提的扩展，不声称是该文已经证明的应用。

## P3

Étienne Pardoux and Shige Peng，Adapted solution of a backward stochastic differential equation，Systems & Control Letters 14(1) (1990), 55–61。
[原期刊页面](https://www.sciencedirect.com/science/article/abs/pii/0167691190900826)，DOI [10.1016/0167-6911(90)90082-6](https://doi.org/10.1016/0167-6911(90)90082-6)。
本轮阅读范围为原期刊题录和摘要；只用作 BSDE 适定性研究的原始文献指向，不声称逐行复核该文证明，不据其给当前神经生成器发放适定证书。

## P4

Guy Barles and Panagiotis E. Souganidis，Convergence of approximation schemes for fully nonlinear second order equations，Asymptotic Analysis 4(3) (1991), 271–283，DOI [10.3233/ASY-1991-4305](https://doi.org/10.3233/ASY-1991-4305)。
[原始论文 PDF](https://benjaminmoll.com/wp-content/uploads/2021/04/barles-souganidis.pdf)及[期刊页面](https://journals.sagepub.com/doi/abs/10.3233/ASY-1991-4305)。
已读取 Theorem 2.1 与单调、稳定、一致、比较原理的前提；本稿仅引用其条件性收敛结论，没有引用未证明的神经逼近误差率或 QVI 边界扩展。
