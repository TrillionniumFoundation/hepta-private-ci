# Batch26：数值训练与当前 owner 消费链

本批应保留一个细致结论：仓内有实际数值运算和真实接口调用代码；哪些是固定测试、哪些是生产路由、哪些缺少运行回执，必须逐项区分。下面所有实现事实均来自固定 9b849 全文阅读。没有新增实验执行。

## 1. 一条具体的固定模型消费路径

`codex-rs/hepta-intelligence/tests/intuition_frozen_qualification.rs`（完整 pin 见 SOURCE_IDENTITIES）40–112 行 include/parse 冻结 model，读取 confidence bias、两个 confidence 系数、两个 utility 权重及 OOD 尺度；输入是两维 Q16 特征，计算 utility/confidence/OOD。114–169 行用冻结 CSV 构造 calibration 和 OOD 度量；197–341、450–598 行把候选和限定证据送入 qualified policy 接口。

实际 model 文件 Git 1ac1c64287df27347b3f126224e5d30872f19aab、408 字节，六个数值参数；两个 CSV 分别为 29a02f6289f939d1a417c9b206be67775ef95135（205 字节）和 dfc2567298c529d6c185f3cb0f142d3645a797bc（180 字节）。三件均全文作为数据读取，原内容保存在 SUPPLEMENTAL_INPUTS；它们不属于新 50 源覆盖计数。

这不是只有 model_id 的占位描述，而是固定数值模型的测试消费代码。但测试没有拟合参数，未调用文字/音频/图片/视频 encoder，未证明一个生产端共享 head 的加载。源里出现的 ECE/OOD 断言也不是本次实测结果；本次没有计算这些 metrics。多个角色的签名 fixture 由同一测试持有，不能据此证明实际运营角色独立。

## 2. neuron 与 plasticity 的数值/持久边界

hepta-neuron 的 lib_tests、sparse_tests、population_v2_tests、cell_split_tests 调用真实固定点运算、稀疏激活、状态投影、eligibility 更新和确定性裁剪。journal/witness/metrics-recovery 测试定义了持久前沿、精确重放和 cold reopen 的功能断言。它们证明了待执行测试所覆盖的算法/协议范围，不是本次测试通过。

checkpoint 在这里主要封装 recurrent/activation/eligibility 等状态和 artifact bindings。protocol_tests 的序列化往返不会自行读取 encoder/head 的数值 tensor。hepta-plasticity 候选与 durable_registry 处理 delta norm、proposal、版本和 registry，不在这些测试里安装 learned weights。runtime cell_split 的 FixtureChild 复制字节；通用 fixture 的复制策略不能替代具体 typed component 应 Reset/Clone/Share 的生产迁移语义。

runtime cell_split_tests 701 行之后有明确 ignored 的 Linux directory-fsync qualification，需要外部 interposer。忽略标记在原源中保留，本次没有执行或解除该门槛。

## 3. objective、canonical 与 inference 的消费边界

objective_run_tests 实际调用 objective compile/publish、保存协议原文和 run-start 持久记录，区分旧格式并处理精确重放；其 model tuple/checkpoint 标签不等于数值 weights 已恢复。vertical_tests 连接 objective、memory/context、NDU profile 和 planning，但质量 contribution 是测试直接给出的值。canonical_tests 的 Ports::receipt 153–174 行构造 stage digest，193/205 行是 utility/neural 路由 fixture，不能宣称新 encoder/NDU 已实际运行。

infer-worker-host 的票据测试使用固定 features、受控 issuer 和 ExecutionObservation。runtime_codex_crash_matrix.rs 是显式的本地 Machine 状态模型；另一个 final_use_process 测试才包含真实子进程辅助程序的调用源码。两者都未在本次执行，不能用前者的场景数量作为进程崩溃恢复已测的证据。

## 4. 当前 owner 与外部效果接线

automation.rs 把 prompt 作为文本 UserInput 送入 App Server，检查 owner generation 与 home；跨过 admission seam 的未知结果保持 DispatchUnknown。automation_recovery.rs 用相同 client identity 的 ReconcileOnly，先核持久 turn/TaskFlow 再完成 occurrence。provider effect host 从实际当前 revocation head 刷新，其 Accepted、Unknown、NotFound 不被升级为 terminal 或证明 absence。

automation_service.rs 区分普通宿主退出、可选服务 retirement、durable timer retirement 和 owner drain。native gateway 的 exact contract 明确 model_invocation=false，仅提供闭合的 GET 状态面；这是产品范围，不应为了宣称模型可运行而打开默认权能。

## 5. 对全模态 NDU 目标的含义

本批给出的有用证据是：存在数值 kernel、一个可具体追踪的固定线性模型 consumer、较完整的 typed metadata 和 owner/recovery 接线。仍不能从这些文件推出原输入经过新的 encoder 形成充分状态、再经 learned dynamics/recursive NDU、梯度更新、数值 checkpoint 写入和重启加载后同一 head forward 的完整生产闭环。

后续应对一个固定合法样本，在原 owner/admission/预算内逐阶段记录实际数值输入/参数版本/forward/adjoint/update/checkpoint/reload 结果；该建议不是本批新实验授权或执行记录。ROOT 的其它实际实验须按各自 source/input/result pins 单独评估，不能由本静态审计抹去或扩大。
