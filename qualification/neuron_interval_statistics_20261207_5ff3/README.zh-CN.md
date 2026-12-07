# 原生 Neuron 区间证书 API

## 已完成与边界

在实际 codex-hepta-neuron crate 新增显式 opt-in
`CellHeadRidgeStatisticsV1::fit_interval`。它接受原有私有、有界、
单位权重 Q48 统计量，复用原 FP64 输入形成、父本约束、Q24 冻结、
artifact 和 holdout 检查。原 `fit`、原求解器文件、action-only、
source-set learner、ModelUpdate、Artifact owner 和奖励路径不切换。

这一步把已经独立验证的浮点证书接进真正的 crate API；
不代表在线 owner 流水线已经使用该 profile，也没有启用 adoption、PoUW
或共识资格。所有成功结果保留 DENY_ALL。新 fit 类型不提供转换到
原 profile 的接口。

## 数值契约

新 profile 为 `cell-head-affine-ridge-statistics-interval-f64-q24-v1`。
plan digest 在原 objective/parent-plan 域之外显式加入该 profile；
数据 training digest 保持原统计量身份。回执明确区分：

- `IntervalCertified`：条件数和 RHS 相对残差的向外舍入上界。
- `OriginalSolverFallback`：新证书不能判定后，实际调用原 full inverse-column/
  inverse-residual/RHS-residual 求解器并通过其原诊断。

证书对象是实际已舍入、已归一化的矩阵 A 和 RHS h，不是无限精度的
原始 ridge 解，也不是最终 Q24 系数与精确原始解同 bin 的全域定理。
证明依赖普通 IEEE binary64、逐渐下溢、无 fast-math 语义。
完整推导见 [PROOF_AND_BUDGET.zh-CN.md](PROOF_AND_BUDGET.zh-CN.md)。

## 原生执行

冻结受验源：
[b78f8a7f0892d269dd06e0aca14d30aff5faa570](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/b78f8a7f0892d269dd06e0aca14d30aff5faa570)，
受验 codex-rs tree：
`8937e1f98c0fa62d9ff3193e844d3885d9c15667`。

原生基线 commit 是 19abea1；独立执行副本的 codex-rs tree 与其完全一致，
root projection 的 .github/qualification 不同。BASELINE_PROJECTION.json 保留
完整取得过程和 tar hash；没有把另一个 checkout 的 HEAD 冒充这个 commit。

执行命令：

```text
just test -p codex-hepta-neuron --locked --offline
just fix --locked --offline -p codex-hepta-neuron
just fmt
```

- Rust 1.96.0，aarch64-apple-darwin；独立 target 和 canonical 0700 临时目录。
- Nextest `2a38b0e5-01bf-4cfc-93a7-0e8c6a9ed770`：
  **441/441 通过，0 skipped，4 binaries**；测试执行 9.235 秒。
  完整测试命令连同构建/调度耗时 24.916202375 秒。
- 新增 5 个原生 API 测试全部通过：证书接受/实际 artifact 冷读和
  holdout 边界；微小 lambda 下真实成功回退与秩亏拒绝；
  两项最坏预算边界和状态不变；plan/父本/参数 delta 原有 gate；
  最大 p=65、k=17、256 行实际 owner 编码、merge/subtract 与原 fit 一致。
- just fix 与 just fmt 均退出 0。fix 只去掉新增测试里最后一次无用 clone，
  其余变化是格式和 import 排序；生产数值运算未改变。
  仓库原有的 4 条测试 Clippy warning 和 unused imbl patch/Nextest metadata
  warning 全部保留，不声称 strict -D warnings 通过。
- 遵守 AGENTS，fix/fmt 后没有重跑测试。格式后的 codex-rs tree 为
  `547f1f7d8e6027835388e29b9ff31b2c853d44d3`，与受验 tree 分开记录。

## 证据与复核

attempt01/ 保存原 RUN_PROTOCOL、RESULT 和可读 TEST_EXCERPT；
stderr.log.gz 是完整、mtime=0 的原始 stderr，不是摘要重建。
解压后 68,100 字节，SHA256
`9c605fa773a703a3b14b0b46536ae42c823376d10cc6491703f693b7efcce10a`。
原 stdout 是零字节，其 SHA 在 RESULT 中保留。
quality_attempt01/ 保留静态检查原日志、格式前源清单、
完整格式 diff 和格式后源身份。

之前的 1,296 例独立通用 lambda 试验、7 条 Fraction oracle trace、
以及 1.9767x 的 p=65 局部数值流水线观测，位于研究分支的
[native_ridge_certificate_20261207](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/84d5658bbd9b91ad828b3fe58e051299afbbce5a/qualification/decentralized_learning_20261206/native_ridge_certificate_20261207)。
这些计时不当作此次原生 API 或完整授权/发布流水线的速度结果。
此次原生回归没有运行真实 provider、独立未来语言任务或付费结算。
