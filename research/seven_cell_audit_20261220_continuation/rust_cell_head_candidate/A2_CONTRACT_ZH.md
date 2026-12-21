# A2：有界 scalar temporal-credit → 真实 Q24 head 候选

本文件在 Codex 执行环境离线后，依据 ROG 保留的真实源文件、完整日志、来源清单及本次工具执行记录重新整理。它不声称与离线工作区中的说明文档逐字相同。原 A1 的 CONTRACT_ZH.md、README_ZH.md、依赖、来源清单和构建脚本保留；代码与运行证据的恢复来源见 RECOVERY_PROVENANCE.json。

## 已实现范围

ScalarCreditUpdatePortV1 真正实现产品 CellUpdatePortV1，调用原 accumulate_frozen_temporal_credit_q24，将返回的整数增量 checked-add 到一个已登记 action-weight，再经过原 A1 构造器、原 CellHeadV1::new 和规范 payload 编码生成不可变候选。没有改产品 Rust API 或依赖。

方法固定为一个 action-weight 坐标、1–64 对 paired Training rows。源 head 沿 A1 的 input≤64、action≤16、Q24 参数范围。两项 scalar 投影均为 Q24 的 1，使用 Routed arm；衰减、反馈滞后、三因子乘法和 group/global 投影由真实产品函数执行。value、uncertainty、bias、encoder、abstain 和未许可权重保持原语义。

credit_profile_digest 绑定方法版本、source payload、scope/head/bundle/frontier、完整 credit contract 和训练坐标；dataset_digest 绑定 profile 与有序完整 rows。每行包括 action ID、action/feedback 可见序号、source/checkpoint/feedback receipt digests、eligibility 和 modulator。编码长度使用 u32，大端整数；原请求完整逐字段参与重试比较。

只有真实参数变化才创建 successor。零增量返回 NoUpdate，越界拒绝，不截断。更新请求仍服从现有 port 的 generation 恰加一合同。A1 独立构造器在最大 generation 的 NoUpdate 能力不改变该请求合同。

## 必须保留的来源边界

借入输入在端口生存期内不能通过安全 Rust 改写，但 rows 和 digests 仍是调用者声明。这个适配器不认证观察 producer、不证明真实环境效果，也不证明局部 credit 是该 head 的任务损失梯度。

**base_bundle_digest 的非零、摘要绑定及请求一致性，不证明 source payload/head 是 bundle 当前登记的父工件。** 外层 propose_cell_update 检查 definition.bundle 与 owner snapshot，也不补做这条关联。真实 artifacts owner 必须在接纳时验证 bundle→source head/payload/encoder/generation 及其当前资格。下面的声明式合法 fixture、真实内存 owner 和外层调用通过均不代替该接纳。

它也不是项目第一个真实学习端口：研究 83250cb 已有 CellHeadUpdateLearnerV1、CellReadoutLearnerV1 和相关训练/发布结构。此切片增加的是不同的局部信用 profile，未重造 durable owner。

## 成本、错误和重试

executed_steps 是成功 credit 算术处理的可见 paired rows 数，含被判为 expired 的 rows；matched/expired/projection counts 另保存在完整原始 credit receipt。这不是 CPU 指令数、梯度步数或 native ABI 次数。

elapsed_micros 使用 Instant 测量首次 propose 的请求核对、action/feedback 构造、credit 算术和候选 payload 构造，终点在 port metadata 组装之前。attempt 的 elapsed_nanos 在保存记录时、最终 result 克隆之前采样。端口构造、外层接纳、回放、最终复制及后续发布需由外层另计。截止检查位于有界阶段边界，不是可抢占硬实时执行。

peak_working_bytes 的明确口径是内部数值/编码 buffer 的保守预算上界：262144 + 4096×rows。它不是观测 RSS、allocator 或 native 内存；借入输入与分配器开销不包括在内。A1 最大权重为 1152 个 i64，单 payload≤16384 字节，本 profile 每行冻结编码≤260 字节，eligibility/modulator/group 均为一维。

每个已接纳实例只尝试一次数值计算。Candidate、NoUpdate、原始 credit/head 错误和时间保留；完全相同的请求返回原结果，任何请求字段或预算改变都冲突，不重算。预检拒绝不消费数值 attempt，但不意味着检查成本为零。这只是内存回放，没有 durable fit intent、未知提交恢复或 publication 事务。

## 真实外层 owner 验证

outer_update_tests.rs 使用产品公开 CellPartitionOwnerV1，未另写 CellStateOwnerV1。真实 CellDefinitionV1 被 admit 后，通过原 propose_cell_update 获得候选，冷解码并执行原 head 前向，源 snapshot 完整不变。另一项在真实 reset_at_frontier 后使用旧 frontier，外层返回 StaleSource，credit 尚未执行，adapter attempt 仍为 None。

定义中的 source head/encoder/generation/weights 与测试工件对应；bundle 与 calibration 的声明只是合法测试输入，不是 artifacts owner 的独立认证。

## 已保留的实际运行

| 轮次 | 产品来源 | 结果 | ROG job |
|---|---|---|---|
| round1 | A1 固定 9b849ab 的 174 个 .rs/Cargo 输入 | 编译 E0500，退出 101；日志保留 | 1a296258ead-d253-15fa |
| round2 | 同上，修正借用生命周期 | 原 A1 9 项 + A2 6 项，15/15 | 1a296269a77-d253-160a |
| round3 | 同上，新增外层 owner 两项 | 17/17 | 1a2962e4255-d253-16aa |
| compatibility_83250 | 研究 83250cb 精确 233 个 .rs/Cargo 输入 | 同一 17/17 | 1a296302ed9-d253-16ca |

真实数值：credit delta=Q24 的 1/4，权重 1→1.25，原产品 head 输出 1→1.125；value、uncertainty、abstain 和源 payload 保持不变。64 对观察触发真实 group projection。NoUpdate、FutureFeedback、参数范围拒绝保留原回执，重试不增加 credit 调用次数。

round3 完整编译/测试 wall=9.116173658 s，child CPU=9.122665 s，child peak RSS=350004 KiB；研究兼容轮分别为 6.194858389 s、10.069654 s、450656 KiB。它们是整个编译/测试进程的记录，不是单次学习的性能比较或内存测量。

Rust/Cargo 1.100.0、just 1.58.0；只运行既有 just test 的 offline/locked scoped recipe。Cargo.lock SHA-256 为 0176e9cb9441044d45ed2f686714d9f63f5be733fb6ab7d301072bb6301d861c。没有运行依赖 crate 的完整 tests/bin、整个产品 workspace 或 HIA features。

所有轮次源前后变化为空。最后执行 just fmt，其后没有重新跑测试。最终八个 Rust 文件由保留文件读取，逐 SHA-256 对应 compatibility_83250/FORMAT_RESULT.json 的 after_sha256。

## 两个产品基线的兼容性

A1 固定来源是 9b849ab60cb26677831b3fcac409317093e9585e，不能把它写成研究 83250cb。main dd25ea192c1be82044066706d38d894f74865ee6 的同域全部 174 个文件与 A1 清单逐 Git blob 相同，所以 round3 也对应当前 main 的同字节三库。

研究 83250cb3ff8fdf7ed0d9eb7a190a1cd7b2af6b9a 相对 A1 有 74 个输入相同、49 个变更、110 个新增、51 个旧文件不存在。三个 Cargo manifest 相同，仍只需要三份产品 crate 加原已锁定第三方依赖。使用固定研究 Git blobs 构建的 compatibility_83250 真实执行关闭了这个适配器的当前源码兼容疑问，没有据此宣称研究分支全部新增功能已验证。

来源 manifest SHA-256：

- round1：ce10fe2f2145de9ea77d764d7752a6a32a9279ea1e04eeae5f092a4208cc0382
- round2：f604fecfa7b61932a32698429f0656acba7dacf980dc02c75dac83092d560825
- round3：594f7fd3793feefa509e4e08ee72c7ab248bb2faa68e5b9eeb4cab2d4b647a28
- compatibility_83250：b5f6fa9d3b094526fc4daad1e401b0d5a9baaff0de5c35e93f52838250783cd1

## 尚未闭合

HIA native 调用数为 0。多坐标 profile、真实观察接纳、父工件关联、durable attempt/publication、独立 EVAL、selector/adopt、新 run 消费、任务质量收益和 RSI 尚不能由这些功能测试推出。现有证据只关闭一个有界局部 credit→实际参数→真实前向的候选路径，以及它与真实公开外层 owner/两套默认 CPU 库的兼容性。
