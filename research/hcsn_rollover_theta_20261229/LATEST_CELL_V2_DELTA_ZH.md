# Cell 增量核对：TemporalTrace V2 已实现，适用边界仍须保留

固定提交：`613d138b3ffeaf1e316ef00050c392cf33efefb9`。**此前“V2 尚未实现”只能描述旧快照，不能继续作为当前主干结论。** 本说明不修改旧 CAA 审计，不重复运行 Rust、Colab 或数值实验；它核对新源码和已保存执行记录。

完整读取 IMPLEMENTATION、NUMERICS、VALIDATION、FINAL_SOURCE、COLAB_EXECUTION、TEST_RESULT、reference_result、SOURCE_BEFORE_TESTED、LOG_MANIFEST，以及实际 Rust kernel 与 mixed 分派，共 11 件文件；重算 Git blob 均吻合。核心和 mixed 源码 SHA256 与 FINAL_SOURCE 相符，reference_result 与 Colab 收集摘要相符。另只读 HIA_LOWERING 的前 70 行合同与状态说明。成功 Rust 公共日志经独立解压、摘要核对，确有 `361 tests across 7 binaries` 和 `361 passed, 0 skipped`，没有把文稿数字当成新执行。

## 1. 已完成的数值工程

实际生产实现位于 [temporal_trace_v2.rs][kernel]。输入仍为 \(|d|\le2^{27}\) 的 Q24 整数；权威状态改为 `Vec<i128>` 的 Q61，额外精度 \(F=2^{37}\)，范围 \(|X|\le2^{64}\)。Q24 输出只读，不作为下一步的存储状态。更新对应完整隐式欧拉平均的向零截断：

\[
X'=\operatorname{trunc}_0\frac{\tau X+\Delta Fd}{\tau+\Delta}.
\]

源码使用 \(N=\tau(X-Fd)\) 的商余数与基值符号修正，避开可能溢出的 \(\Delta Fd\)。在声明域内，\(|N|<2^{102}\)、\(0<\tau+\Delta<2^{65}\)，状态箱由凸组合及向零舍入保持。[NUMERICS.md][numerics]

在**同初始化、同输入、同时间步**的未量化隐式欧拉参照下，\(1\le\tau\le T=86400000000\)、\(\Delta\ge1\) 给出内部最大坐标误差

\[
\sup_n\|X_n/F-y_n\|_\infty\le(T+1)/F\approx0.628642738\text{ Q24 LSB},
\]

读出总误差小于 1.629 Q24 LSB。一个 LSB 对应实值 \(2^{-24}\)。这不包含连续时间到隐式欧拉的离散化、输入量化、参数辨识或反馈改变输入后的闭环误差。[NUMERICS.md][numerics]

**已修复原长时间常数案例。** 在 \(\tau=T,\Delta=1,d=2^{24}\) 下，V1 从零永久停滞；V2 保留分数状态，8192 步后读出为 1，百万步后为 194。零驱动衰减中，百万步 V1 读出为 15777216，V2 为 16777021，避免了原例每步至少丢一个 Q24 整数单位的偏差。[reference_result.json][reference]

**没有消除全部死区。** 在仅一个 LSB 驱动 \(d=1\)、同样 \(\tau=T,\Delta=1\) 下，\(X=F\) 与 \(X=F-T\) 都是不动点，读出分别为 1 和 0。V2 不具有据此可宣称的严格收缩或唯一吸引子；这些反例与误差界相容，并已保留为回归。[NUMERICS.md][numerics]

## 2. V1 保留与显式采用

[cell_mixed.rs][mixed] 保留 `Temporal(TemporalTraceConfigV1)`，另加 `TemporalV2(TemporalTraceConfigV2)`；frontier 和 step 都拒绝不匹配的 checkpoint 类型，三种类型的混合历史不会在同一分区自动换 kernel。V2 config/checkpoint 使用独立 `.v2` 摘要域，精度参数及每坐标完整 16 字节有符号大端状态均参与身份绑定，低 37 位不能丢弃后重建。[temporal_trace_v2.rs][kernel]

这表示 **V1 数值轨迹和身份保留，采用 V2 须显式选择新版本及匹配定义**；它不表示已经提供 V1 checkpoint 的迁移转换函数。旧 journal 不能静默重开为 V2，不能通过复用其他 schema/bundle 声明绕过版本绑定。公共 exhaustive Rust enum 增加 variant 可能要求消费者补 match 分支，因此也不能笼统宣称所有下游源码兼容。[IMPLEMENTATION.md][implementation] [VALIDATION.md][validation]

逻辑 checkpoint payload 是 `248 + 16*width`，width=256 时为 4344 字节；这是逻辑编码量，不是整个 owner 的驻留内存、日志 frame 或运行成本。[NUMERICS.md][numerics]

## 3. 两类执行证据不能混加

| 记录 | 实际范围 |
|---|---|
| HeptaRuntime Colab CPU：53,822 个整数案例 | 3822 个边界案例加 50,000 个固定种子随机案例；Python 任意精度直接分子与分解算法比较，不是 Rust／HIA 执行。 |
| 同次 Colab：64 组 × 48 步 Fraction 序列 | 精确有理数参照下核对量化误差；另有上升、衰减各一条百万步轨迹。 |
| Rust：361 tests across 7 binaries | 整个 neuron 测试集合，含既有测试；新增 V2 测试函数为 13 个，不能称为 361 个新增 V2 测试。其中含 52 个宽整数 oracle、身份拒绝、typed／role／mixed owner 冷重开。 |
| 三个直接消费者 | agentd、infer-worker-host、intelligence 的 `--all-targets --locked` 编译记录通过。 |

Colab 回执的执行终态为 succeeded、收集态为 COLLECTED，预期 artifact 无缺失；`reference_result.json` 的 SHA256 与回执一致。helper 的整数 oracle 包含更宽的正 u64 时间差域，但公开 API 的非零严格递增 u64 时钟使单步差最多为 `u64::MAX-1`，不能由 oracle 扩大 API 合同。[COLAB_EXECUTION.json][colab] [reference_result.json][reference]

Rust 首轮构建因测试宏导入冲突 E0659 失败，测试尚未运行。补充三处显式测试宏导入后，冻结集合 `b7c6851c1ab0e840cbe6f3f5b5774562870eaac37b0366f20986f6c9bdb0838d` 执行成功，361 passed、0 skipped。之后 scoped fix/fmt 得到最终集合 `51a75a387c43f45a5e66804820754e23397b3827bbf6e671b96662ce481e3742`，**没有在 fix/fmt 后重跑**。记录列明变化为格式、import 排序、等价 match 花括号及测试最后使用处去除一次 clone；不能把最终字节身份写成一次新的已跑测试。[VALIDATION.md][validation] [TEST_RESULT.json][test] [FINAL_SOURCE.json][final]

本轮独立解压的公共 Rust 日志为 52071 字节，SHA256 `17db6bcdae114eecbad7baf63c64c9f9264532d9e59b9db12b8e73f81a40dec1`，与 LOG_MANIFEST 一致，原始执行日志与公开路径脱敏日志的身份没有混用。真实 journal 和 witness 是文件；测试中的 encoder／model ports 仍为夹具。[LOG_MANIFEST.json][logs] [VALIDATION.md][validation]

IMPLEMENTATION 保留了初次候选交接时尚未执行 Rust 测试的历史叙述；后续实际执行与最终身份应结合 VALIDATION、TEST_RESULT 和 FINAL_SOURCE 阅读，不能据前者单句继续声称当前 V2 未实现或未执行测试。

## 4. HIA 仍是设计，剩余边界未关闭

在这个固定提交内，[HIA_LOWERING.md][hia] 明确记载尚未创建 HIA context/candidate，也没有 admission、编译或 native evaluation。文稿记录的 v9 Core 至多支持 64 位整数，不能直接装入 V2 的完整 i128 状态／中间量；它提出 u64 上的 base-\(2^{32}\) limbs 与固定 102 轮除法方案。该方案仍需独立实现与实际准入，发布的 native refinement profile 也未覆盖所需完整循环与借用缓冲区范围。旧 V1 的 HIA 测试属于既有 Rust suite，不能算作 V2 的 HIA 执行。

因此可更新为：**NUM-01 的版本化工程标准已完成**，包括合法整数域、不溢出计算、统一量化误差界、原反例回归、完整状态身份、真实 owner 冷恢复及 V1 隔离。不能更新为“所有 dead zone 已消除”或“整个 Cell／Hepta 已取得语义学习或 RSI 收益”。INT-02 的真实业务材料／执行／独立 Outcome 接线、LEARN-01 的异质学习后继覆盖、SCI-01/02/03 的语义能力／信用一致性／改进器收益、端到端性能目标和完整 HIA 执行图仍需各自证据。[VALIDATION.md][validation]

与本次 HCSN 的关系是新增可持续保存分数信息的时间状态原语。它使用隐式欧拉合同，并非本次正指数记忆库的精确指数步进；若接入同一网络，仍须分别处理离散化、量化和闭环误差。V2 的实现闭合不改变 PFT 权重目标的可识别性、真实留出门或语义任务要求。

## 固定来源身份

| 来源 | Git blob SHA |
|---|---|
| [temporal_trace_v2.rs][kernel] | `e6d26520e63449c3968c9ff03bc77bb387c42dab` |
| [cell_mixed.rs][mixed] | `a82bb75106c6b684bfc8e6d595aa79dbb1097e17` |
| [IMPLEMENTATION.md][implementation] | `54ed83e4f3fc171b0b2ea5432327226c20126812` |
| [NUMERICS.md][numerics] | `290c9d31270fd46580d79d24cf3436278c17f82e` |
| [VALIDATION.md][validation] | `7810e9bef03213536dbe1a749815fef606b589d1` |
| [FINAL_SOURCE.json][final] | `ea472f670bbbec9be593ad0fe8b43e59eb04fcf8` |
| [COLAB_EXECUTION.json][colab] | `6027a93933188ec1a4ce4ae0bb5eda80ea5b063c` |
| [TEST_RESULT.json][test] | `d49ade0271aa6cf1c6552b306ce38e9b07f94771` |
| [reference_result.json][reference] | `1eff3d2044b195b75d94c232e89e050b51725755` |
| [SOURCE_BEFORE_TESTED.json][tested] | `d6930fed2364483235cfbc5dcee8c226a6af518e` |
| [LOG_MANIFEST.json][logs] | `9d6b3820409e780ddafeef1e7eafd150265c1ea1` |
| [HIA_LOWERING.md（只读前 70 行）][hia] | `7b92fe3a0929f615e1b4b30de7c15e3c86f216e1` |

[kernel]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/613d138b3ffeaf1e316ef00050c392cf33efefb9/codex-rs/hepta-neuron/src/temporal_trace_v2.rs
[mixed]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/613d138b3ffeaf1e316ef00050c392cf33efefb9/codex-rs/hepta-neuron/src/cell_mixed.rs
[implementation]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/613d138b3ffeaf1e316ef00050c392cf33efefb9/research/cell_system_review_20261229/temporal_v2/IMPLEMENTATION.md
[numerics]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/613d138b3ffeaf1e316ef00050c392cf33efefb9/research/cell_system_review_20261229/temporal_v2/NUMERICS.md
[validation]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/613d138b3ffeaf1e316ef00050c392cf33efefb9/research/cell_system_review_20261229/temporal_v2/VALIDATION.md
[final]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/613d138b3ffeaf1e316ef00050c392cf33efefb9/research/cell_system_review_20261229/temporal_v2/FINAL_SOURCE.json
[colab]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/613d138b3ffeaf1e316ef00050c392cf33efefb9/research/cell_system_review_20261229/temporal_v2/COLAB_EXECUTION.json
[test]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/613d138b3ffeaf1e316ef00050c392cf33efefb9/research/cell_system_review_20261229/temporal_v2/TEST_RESULT.json
[reference]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/613d138b3ffeaf1e316ef00050c392cf33efefb9/research/cell_system_review_20261229/temporal_v2/reference_result.json
[tested]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/613d138b3ffeaf1e316ef00050c392cf33efefb9/research/cell_system_review_20261229/temporal_v2/SOURCE_BEFORE_TESTED.json
[logs]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/613d138b3ffeaf1e316ef00050c392cf33efefb9/research/cell_system_review_20261229/temporal_v2/LOG_MANIFEST.json
[hia]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/613d138b3ffeaf1e316ef00050c392cf33efefb9/research/cell_system_review_20261229/temporal_v2/HIA_LOWERING.md

