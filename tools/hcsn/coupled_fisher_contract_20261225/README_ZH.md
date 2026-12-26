# 持续 Call/Put 动力学与自适应 Fisher：独立 Rust V3

本交付把已经完成的 32 次五参数训练面板中的 **16 个 explicit-Fisher 候选** 接入现有 artifact owner 的发布、冷启动读取和数值消费流程。数值端采用与已执行 HIA `f64_dot53_rne` 相同的逐次乘、加舍入顺序。全部 16 个真实选中参数在 Rust 消费端输出的 binary64 位模式与已保存的 HIA 原生结果一致。

范围是固定曲线、固定网格下的五参数漂移

\[
\mu(x,u)=w_0+w_1u_1+w_2u_2-\kappa A(x)-\rho\Pi(x).
\]

`A,Π` 来自已有 coupled 实验固定的 `E/b` 和 `P/pb` 场。这里没有把 Call/Put 场生成、持续状态滤波、Fisher 构造、QP 或完整训练循环宣称为 HIA 原生程序。

## 为什么必须独立 V3

| 项目 | 原 V2 | 本 V3 |
|---|---|---|
| 参数语义 | FixedFirstPassageDrift / ProtectedLinearReadout | PersistentCallPutDrift5，固定五系数 |
| 方法 | EM / ProtectedMinimaxEdit | BoundedObservedFisher |
| 更新完成量 | completed 等于 requested | completed 不超过 max_updates，实际滤波尝试不超过 max_full_filter_calls |
| 数值归约 | row-major FMA | ordered RN-even multiply，再 RN-even add，补零至 53 项 |
| 停止语义 | 对应原各自方法 | 本版仅接收 stationarity_at_iterate |
| 评估对象 | 原 V2 对象 | 真正保存的 best-selected 参数，保留独立评估 |

V1/V2 的实现、测试、历史 fixture、Cargo 依赖及旧的 202-test `VALIDATION.json` 全部保持原字节。共享改动只有 `lib.rs` 新模块与导出，以及 `BUILD.bazel` 加入 V3 fixture；具体旧文件身份见 `PRESERVED_BASELINE.json`。

## 实际来源与结果

`EXPORT.json` 绑定 Fisher 面板 `fisher_update_20261225/RESULTS_CPU2.json`，SHA256 为 `eb883342b78634f8be900af42d089e350cad68851d4379446ff0175d58b5430a`。16 个源 fit 索引为 0、2、5、7、8、11、13、14、17、19、20、22、25、27、28、30，均为已完成的合成有限 CTMC 实验。它们完成 7–32 个更新、15–65 次滤波尝试，低于原 40 次更新、96 次调用的预算。

每个 `fisher_XX_solver.json` 保留实际更新历史、所有完成调用及参数选择规则；`evaluation.json` 保留实际选中参数的目标值、投影梯度、验证集和测试集结果；`cost.json` 保留实际 CPU/墙钟时间、线性求解数和调用账本；`request.json` 明确记录本次测试 owner 的候选请求。测试身份均为专用合成 fixture，不是生产授权。

**停止点与保存点不能合并解释。** 原训练器在当前迭代点满足阈值时退出，但保存的是已完成可行评估中训练目标最小的点。近乎相同目标在浮点舍入后可能选到较早一点。16 个选中参数的投影梯度为 `1.0033799124897769e-08` 至 `8.597758625605856e-07`，其中 9 个超过 `1e-7`。V3 不把 `stationarity_at_iterate` 改写为“保存点满足 1e-7”。

原生证据来自已冻结的 `hia_coupled_drift_20261225/MANIFEST.json`，SHA256 为 `ec891a822eddcce86d470cea5c5cb3046faaa98bb9467e5c4e6b9f4b90888c35`。该任务实际运行了 140 次 Core 和 140 次 native 观察。本次只复用其保存结果，不新增训练或原生执行。`native_parity.json` 保存实际运行结果与源文件身份。

## 参数与计算契约

载荷 magic 为 `HCSNCP03`，后接 feature、dynamics、normalization 三个 32-byte digest，以及五个 big-endian binary64 系数，总长 **144 字节**。五个特征的顺序固定为 `[1,u1,u2,-Call,-Put]`。

系数范围为 `w0 ∈ [0,0.8]`、`w1,w2 ∈ [-0.5,0.5]`、`κ,ρ ∈ [0,1]`。输入要求 bias 恰为 1、`|u1|,|u2|≤0.35`、后两个场值非正且所有值有限。有限的次正规数及有符号零合法。运算如果溢出或最终 `|μ|>2` 则拒绝。输入值本身不能证明曲线来源，调用方必须提供已固定的 feature contract。

Rust 内部通过 `u128` 整数实现 binary64 的有效数乘法、对齐、sticky bit 与 nearest-even 打包。53 位乘 53 位的精确乘积最多 106 位，因此不依赖 CPU 的 FMA 合并、FTZ/DAZ 或当前浮点舍入模式。53 项内按先乘后加执行，并在第一次非法输入或溢出时返回错误。

HIA 字节 ABI 与 Rust 类型 API 仍是两个接口。HIA 错误使用状态 1/2/3 且不改写输出 buffer；Rust 以 typed `Result` 返回非法输入或溢出，不暴露失败输出。测试适配层按原 HIA extent-first 规则比较字节样例；该适配层不是生产 FFI，也不增加原生执行次数。

## 请求、证据与 owner 的衔接

Binding 固定 operation、请求、真实训练源码、实际 runtime、图、时间模型、初始化、训练数据、目标、参数契约、HIA parity 证据、目标 generation，以及更新/滤波调用上限。Handoff 固定方法和停止码，绑定候选 payload、solver trace、selected-best evaluation、cost receipt、native parity 的真实字节 hash，并携带实际完成更新与尝试次数。

出版准备检查 `updates≤max_updates`、`attempts≤max_full_filter_calls`、`attempts≥2×updates+1`。最后一项对应当前方法每个已接受更新至少一个 Fisher 调用与一次目标调用，加上最后一次 Fisher 停止检查；它不是所有未来求解器的通用公式。本版不接收 budget-exhausted、line-search-failed 等其他停止状态。

Manifest、lineage、payload identity 全部通过后，发布仍交给现有 `LearningArtifactOwnerService`；签名、signed CURRENT、dataset withdrawal、幂等重试和恢复语义沿用现有实现。读取端每次使用重新检查 owner/frontier、有效期、撤销、来源绑定与固定 payload，任一失败都清除本 consumer 缓存，旧 owner 不能复活它。数值结果的 authority 始终为 `DENY_ALL`，候选不会因此变为激活模型，也不获得 Memory Replay grant。

这些是来源一致性与接口行为检查。给定 hash 不会自行证明科学结论、执行历史或来源使用许可；绑定的证据仍必须由调用方的真实授权、执行与审计过程产生。

## 验证与保留的失败记录

本次新增 15 项 Rust 测试，涵盖真实 16 候选的 encode/handoff/publication/idempotence/cold reopen/逐位使用、预算边界、四类证据漂移、方法和版本误标、非法系数、签名、撤销、时钟回退、输入与 payload 篡改。

数值测试还逐项执行 480 个独立 Fraction 样例和 70 个实际原生漂移/拒绝样例。480 样例的生成器原样来自固定主干 `583079ad13a8a8359771a5115ea927cf1f196b48`，来源见 `UPSTREAM.json`；期望值来自已冻结的独立精确有理数 oracle，而不是 Rust 算法或 host 浮点输出。

第一次 `just test` 在编译测试文件时发现 `assert_eq` 宏导入歧义；未执行测试。补显式导入后，第二次 `just test -p codex-hepta-learning-artifacts --locked --offline` **217 passed、2 skipped**。两个 skipped 是已有的 subprocess worker，其父测试正常调用。随后 `just fix -p codex-hepta-learning-artifacts` 与 `just fmt` 都成功。按 `AGENTS.md`，fix/fmt 后未重跑测试。完整日志、测试前源码 hash、fix 后 hash和最终格式化 hash均保留。

测试工具链为 Rust 1.96.0 / cargo-nextest 0.9.154，CPU affinity 6、7，build jobs 2。第二次完整门禁墙钟 31.128 秒，其中 nextest 汇总时间 20.727 秒；fix 15.221 秒，fmt 0.764 秒。这些是集成验证成本，不是训练加速结论。

## 审阅阶段与文件范围

所有新 Rust 模块均小于 500 行。审阅按真实依赖分三段：

1. **数值层**：`hcsn_rn64_v3.rs`、`hcsn_coupled_parameters_v3.rs`、`hcsn_rn64_v3_tests.rs`，含 480/70 个固定字节样例。
2. **训练来源层**：`hcsn_fisher_learning_v3.rs`、`hcsn_fisher_v3_tests.rs` 与实际 Fisher 数据导出；test fixture 的 owner 脚手架由原 V2 机械复制到独立文件，旧文件未动。
3. **消费层**：`hcsn_coupled_consumer_v3.rs` 与独立 consumer tests，复用现有 owner/pin/revocation 机制；最终公共导出与 Bazel fixture wiring 集成一次。

`RUST_DELIVERY_PATHS.json` 给出 13 个精确 Rust/fixture 路径，`DELIVERY_FILES.txt` 给出全部交付文件。代码位于仓库现有工作区，Git 提交与远端发布由主 agent 统一执行。

## 仍未建立的结果

本交付没有证明全网训练可替代 BP，没有将有限合成面板外推为多模态模型优势；没有实现原生完整持续滤波、原生 Fisher/QP、曲线求解器、源授权或自动激活。480+70 样例是功能兼容证据，不是所有 binary64 输入的机器检查定理；已执行 native 程序与 Rust 消费端的逐样例一致也不是整网编译正确性的证明。
