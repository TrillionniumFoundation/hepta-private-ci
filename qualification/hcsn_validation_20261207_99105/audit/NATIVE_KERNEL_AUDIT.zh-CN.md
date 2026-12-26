# HCSN native population kernel 与后续证书审计

## 范围与证据层次

本审计读到的最新消息预算分支为 `research/hcsn-message-budget-20261207-5ff3`，提交 `acea280fe62b516c4f0a97c7c498d1fbf2bab174`。它包含 native population port、闭环证书和消息预算后续成果；不能只读较早 README 中的未完成项，再将后来已经完成的证书工作判成缺失。

本轮方法是读取源码、数学证明及留存结果，核对它们之间的声明范围。本轮没有重新运行历史 Rust 编译或 439 项 native tests。新的 Fraction 矩阵、两步混合、再注入顺序和伴随核验，另存于 `../native_multistep/`，与历史结果严格分开。所读关键文件的 Git blob 和 SHA256 见 `NATIVE_KERNEL_SOURCES.json`。

主要来源路径统一以 `qualification/decentralized_learning_20261206/` 为前缀：

| 层次 | 原始来源 | 已完成的实质工作 |
|---|---|---|
| Native 子步 | `codex-rs/hepta-neuron/src/hcsn_population.rs` | 固定 26 active + 2 age 的 FP32 Thomas、escape、reset、age shift |
| 本地数值误差 | `native_population_trace_20261207/PROOF.zh-CN.md`、`ORACLE_RESULT.json` | 逐运算 replay 与完整一步残差误差界 |
| 非线性闭环误差 | `hcsn_closedloop_certificate_20261207/PROOF.zh-CN.md`、`CERTIFICATE_RESULT.json` | 原 12 条序列、40 步、真实 tanh/Bernoulli rate law 的闭环有限时域证书 |
| 消息扰动 | `hcsn_message_budget_20261207/PROOF.zh-CN.md`、`RESULT_SUMMARY.json` | 同一轨迹上的量化/过期语义预算与独立有理数重放 |

## 1. Native Rust 实际实现了什么

公开 API 允许有限非负 FP32 state，保守实数质量上界不超过 2；每个 up/down rate 都在 `[0,4096]`，顶端 `up[25]=0`。固定步长是 binary32 `0x3ccccccd`，按实数解释为 `13421773 / 2^29`，不应在精确证明中替换成 `1/40`。reset 分布固定为第 2、7、12 个 active 格点上的 `1/4,1/2,1/4`。

以 column generator 约定写出被杀死的 active 演化，源码执行

\[
v=(I-hQ)^{-1}p,\quad
p^+=v+r a_0,\quad a_0^+=a_1,\quad
a_1^+=h d_0 v_0.
\]

这已经是保留概率分布与 refractory queue 的真实动力学子步，不是一个仅凭名称包装的 0/1 激活函数。其 active solver 是三对角 Thomas，精确参考核具有 M-matrix 非负性和 active+age 质量守恒。

范围也同样明确：该 Rust 模块接收预先计算好的 up/down；它不计算自由边界、tanh、Bernoulli rates、邻居反馈、损失、训练梯度或权重更新。它不实现新的 multimodal encoder。输出明确带 `AuthorityPosture::DENY_ALL`，并不凭计算结果授予模型发布、运行调度或学习采用权限。

`HcsnPopulationStateV1::new` 对 mass 的检查是上界型 admission，而非强制 renormalization，也不是所有 admitted 输入都必然在浮点执行后被接受的证明。源码会拒绝非有限、中间非正 pivot、负输出或输出质量上界不能通过的情况，且没有 clipping/renormalization 来掩盖误差。

## 2. 已有数值证据足以支持什么

历史 native qualification 记录了 96 条链、每条 40 步，共 3,840 cell steps。before/solved/after 与原 Python FP32 bit patterns 全部一致；原始正常运行的 1,470,720 次舍入操作和 898,560 个记录值通过 Fraction 检查。另有故意损坏负控，所以 `ORACLE_RESULT.json` 的 aggregate primitive counts 比正常计数大，不能混为正常计算量。

真实发现是：仅用 solve 残差会漏掉 escape/reset 等步骤的误差，已在 1,098 个实际步骤上低估真实 local error。完整残差证书没有这个失败。所有 3,840 步都有非零精确质量漂移，因此不能把数学 column-stochastic 性质直接当作 FP32 bit-exact 质量守恒。

| 留存正常运行量 | 最大值 |
|---|---:|
| 完整 local error 上界 eta | 6.102410222813063e-8 |
| 实际 local half-L1 error | 5.333284332197301e-8 |
| 单步绝对 mass drift | 1.0290652775151467e-7 |
| 状态绝对 mass drift | 5.23232835310845e-7 |
| 40 步累计 eta 上界 | 1.3906744142284757e-6 |

这是固定 actual rate bits 的精确参考模型证书，不是整个连续 PDE 的离散化误差证明，也不是新训练样本上的泛化评估。历史测试记录为 439 native tests 通过、0 skipped；本轮引用该留存结果，没有将它表述为再次实测。

## 3. 后来的闭环证书确实补上了非线性 rate/feedback 一环

较早 native port 的 `nonlinear_nu_certified:false` 不代表最新研究仍没有非线性闭环证明。`hcsn_closedloop_certificate_20261207` 明确使用真实 tanh 与 Bernoulli 函数，以及 binary32 参数按实数解释的网络参考模型；它没有把反馈控制固定成录制的外生驱动。

证明使用 `B(z)=z/(exp(z)-1)` 的导数界和伴随 observables 的 oscillation。对质量不完全相等的浮点状态，必须保留

\[
|c^Tz|\le\operatorname{osc}(c)\,\|z\|_1/2
+|\operatorname{mid}(c)|\,|\mathbf1^Tz|,
\]

不能仅用 equal-mass 的第一项。记录的 12 条序列 × 40 步证书包含 actual raw/tanh/rates、Thomas、escape/reset/age 和读出算术的缺陷；最大 tanh-refined state half-L1 上界为 `1.1283273844258312e-5`，最大最终读出绝对误差上界为 `0.0012584308122987225`。另有不使用同一 primary interval checker 的独立 replay。

它封闭的是一个明确而有价值的有限时域数值问题。结果本身说明 `new_fresh_episodes:0`、`fits:0`、`infinite_horizon_stability_proven:false`、`continuous_pde_discretization_error_proven:false`。它不能推导任何新 parent、长上下文、在线参数变化或大模型质量保证，也不能把只含 fixed-rate 子步的 Rust 模块说成已实现整个反馈网络。

## 4. 通信优势已有条件性结论，尚无稀疏发包实证

63 个 protocol profiles 的有限时域语义预算经过独立 Fraction/Decimal 核验，共 241,920 条状态更新上界、756 条读出上界。最初位宽候选中，零过期的 20/24/32 位与 exact profiles 通过规定数值门限。后续单独冻结的有理数分析得到 `N_b >= 252873`，故每 feature 的全部整数位宽 `b >= 18` 足够。

这里传递的是 3 个连续 feature 的量化消息。18 位意味着每条消息 54 bit，按字节补齐为 7 byte，相比原 3×FP32 的 12 semantic bytes 减少 41.67%。这是在同 12 条序列、40 步及相同量化契约下成立的充分结论；不是实测网络流量，也没有计入包头、可靠传输或调度开销。

所有已测试的 `period >= 2` 或允许 age 至少 1 的方案均未通过该保守预算，即使使用 exact quantization。这个结果表示现有证书无法认证那些稀疏方案，并不证明真正执行它们一定失败。现有通过项仍每 tick 发消息，尚未降低 send count；不能据此宣传已经获得传统 event-driven SNN 的稀疏事件计算优势。

18 位是当前充分不等式的最小足够整数位宽；17 位在 4 条序列上未通过该上界，不能推出 17 位在实际任务中必然不安全。实际 encoder/decoder、rounded counterfactual trajectories、bounded-age 交付保证和新任务质量仍未完成。

## 5. 复杂度、规模化与稳定性障碍

单 cell 的 Thomas forward 与一个解析 adjoint solve 均可保持 O(G) 时间和 O(G) 工作内存。这里 G 固定为 26，因此 native API 本身还是一个固定 profile。它没有提供任意网格/步长/age 长度的通用内核。

每个 trace 828 bytes，对应 207 个 FP32 记录值；trace 保存、传输和长期审计不能忽略。历史 `kernel_wall_nanos=8491156` 是 3,840 个局部子步约 8.49 ms，含 trace workload 是约 309.92 ms。该计时没有覆盖生成 rates、网络反馈、反向传播、优化器、数据流或编译；它不是训练相对 Transformer/SNN 的加速比。

若 C 个 cell 使用密集 recurrent feedback，每步网络 coupling 仍有 O(C²F) 成本，F 为每 cell 消息维数。若要在 C 上线性扩展，需要有界 degree/局部通信，或结构化矩阵乘法，且重新控制 incoming coupling 的增大。现有 8-cell parents 的非零外部边为 56，已是全连通无自环。

误差传播报告中的 incoming row norms 分别约为 58.0749、52.5676、89.6183，对应 40 步粗放大上界约 30.66、22.44、175.30。这些是保守有限时域系数，不是实测 Lyapunov 指数，也没有给出无限时域收缩。

新的 `../native_multistep/PROOF.zh-CN.md` 给出一个严格但条件化的补充：

- Native admission 允许全零 rates，因此整个 admitted domain 上不存在统一的任意有限步严格收缩。
- 若实际相邻 rates 有正的统一下界、exit rates 有统一上界，则两步核存在显式 Doeblin minorization；它解释了如何从 age slots 的一步不收缩走向多步混合。
- 这个常数可能极小。在独立 26-grid 示例上，路径下界仅约 3.57e-22，即使精确两步 gap 也仅约 2.51e-17。不能将严格小于 1 偷换成实用的稳定余量。
- 闭环还需 feedback small-gain；新的证明列出充分矩阵条件，没有声称当前训练 parents 已满足。

## 6. 下一步应关闭的具体范围

1. 全链路 native forward/VJP：rate law、free boundary、observables、coupling 与 backward 都需要真实实现和独立梯度核验；已有 fixed-rate scalar port 不替代它们。
2. 数学模型与离散方案对齐：现有 post-solve reset 的 stationary cycle 是 `M+Lh+h`，不能仅靠提高浮点精度消除。独立 pre-solve 候选把平稳均值修到 `M+Lh`，但有限 h 的 age/release 语义改变，且仍非精确 semigroup，详见独立候选说明。
3. 各 parent 的可计算长期稳定证书：需要非平凡混合/feedback 余量，或训练中显式约束 coupling；仅重复有限 40-step 证明不会自动关闭此问题。
4. 实测消息/部署成本：实现 codec 与 transport 后对同一模型质量、完整 wall time、内存、消息数和总 bytes 作比较。
5. 学习与任务扩展：当前证书针对计算正确性，不能取代 fresh test、模态扩展、等预算 SNN/Transformer 对照。解析读出或权重编辑不能自动完成隐状态与动力学表示的学习。

这些范围与已有成果并不冲突：当前仓库已有可信的动力学子步、较强的 finite-horizon 数值审计和通信量化充分界；它还没有完成从该 reference operator 到可训练全模态模型及实用训练优势的证据链。
