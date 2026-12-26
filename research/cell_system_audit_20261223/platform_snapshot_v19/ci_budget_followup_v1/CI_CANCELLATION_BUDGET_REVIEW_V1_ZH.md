# blocking-ci 两个取消 shard 的预算独立审阅 V1

## 结论与证据层级

本次独立读取 head `0344d651` 的完整 `.github/workflows/blocking-ci.yml`（Git blob `a37c11e515baeaf8f10ca149d7244e471c8a23ea`），并读取同 ref 的 `scripts/hepta_ci_dependencies.py` 执行规划段（Git blob `f1a5bcd6fcce0f2087faf0210b66ba9dc8a68400`，重点 execution_shard、execution_command、main）。源码可确认：非零 shard 的 40 分钟是整个 job 的预算；全 workspace test fallback 在每个 shard 都保留完整 Cargo 解析/包范围，只分 Nextest test identifiers。工作流“全 workspace 仅 shard 0 执行”的注释已落后于实际规划器，不能据此认定其他 shard 只需编译四分之一依赖。

两个作业的开始、cancelled 日志时点、终态与当时阶段由 root 已完整读取的原日志提供；按 root 要求，本审阅不重复下载这些完整日志，也未自行核其每行或 cancellation actor。下面是独立时间差与源码合同判断，不能标为第三次完整原日志核验。root 已保留 32 个原 decoded 日志分片；其实际发布索引由 root 维护。

## 原时间线

| 原 job | shard | 开始 UTC | 原 cancelled 日志 UTC | 完成 UTC | 开始至 cancelled | 开始至完成 | 原已知阶段 |
|---|---:|---|---|---|---|---|---|
| 159275636910 | 3 | 10:40:08 | 11:20:21 | 11:20:27 | 40m13s | 40m19s | 已 Starting 5334 tests across 413 binaries |
| 159275637244 | 1 | 10:41:41 | 11:21:54 | 11:22:00 | 40m13s | 40m19s | 仍在 Cargo 编译，尚无完整测试终态 |

这些是 run `51529838132` 原报告的同日时间。两个 job 均在各自开始后相同的约 40 分钟位置取消，且日志至 job 完成均有 6 秒尾部；这与配置的 40 分钟 job timeout 高度吻合。19 秒不等于额外科学预算，也不能从秒级展示推断 GitHub 内部 timer 的精确启动点。现有证据不足以独立排除人工取消、其他外部取消或平台事件；结论为“预算吻合、实际发起者未由本审阅确定”，不写成已证明某人取消或 OOM。

shard 3 的 Starting 行是计划执行分母，不是 5334 项通过。没有完整终态不能给该 shard PASS，也不能把取消自动记成测试断言失败。shard 1 保留实际编译前缀和费用，不能补造尚未观察到的测试结果。任一未完成尾部仍未知。

## 预算实际覆盖与源码不一致

工作流 hepta-scoped 的 job 级预算为 `matrix.shard == 0 && 120 || 40`，fail-fast 为 false，CARGO_BUILD_JOBS=2。checkout/base 获取、磁盘整理、apt 与系统准备、工具安装、V8 原件解析、runtime helper 构建、Cargo 测试构建及 Nextest 都占同一 job 窗口；这个 40 分钟不从第一条测试开始计算。保留日志/磁盘观察同样没有独立无限时间。

规划器 execution_shard 的 full_test_partition 条件是 full_workspace、action=test、count>1；成立时四个 shard 都取得全 packages，然后各写 `hash:1/4` 至 `hash:4/4`。execution_command 生成 `just test --locked --workspace --partition hash:i/4`。main 在该命令前还按本 shard 的 packages 构建所需 runtime binaries。非 full fallback 才是 packages[index::count]，它也只按包的顺序分配，不保证编译或测试成本均匀。

因此源级确定：全 workspace fallback 的完整编译负担并未只留给 shard 0。工作流注释和 120/40 的不对称预算缺少当前规划器依据。这里仍不凭 413 binaries 猜实际 plan.full_workspace；要把这个源级机制归因到本次运行，应以 root 已保留的 cargo-impact.json 或原命令中的 --workspace/--partition 核定。如果本次是 scoped packages 路径，40 分钟取消仍成立于时点观察，但“全包四次编译”不能冒称该次实测。

fail-fast:false 排除的是“此 matrix 某项失败就由 fail-fast 自动取消同组其他项”这一配置途径，不会关闭 job timeout，也不会关闭整个 workflow 的 concurrency 取消。

## 对仍运行作业与下一步的最小建议

立即保持本轮其余 job 原样。当前顶层 concurrency group 按 PR head ref 或 github.ref_name 组成且 cancel-in-progress:true；向该 PR 分支推送会触发同组新 run 并可能取消现有运行。不得为了修预算先推送、重跑或取消；待 root 明确处置/全部原终态后才作单独改版。

下一步优先使用已留原件列出每 shard 的 dependency plan、helper/build 起止、Nextest 起止与最后完成前缀。CPU、RSS、冷缓存命中不能仅由 job wall 推出。单次仍在 Cargo 的 40 分钟前缀已表明，直接把它归成慢测试并缩测试名册不成立；同一旧 workflow 的 rerun 仍有原 40 分钟上限，也不能假定获得热 target。

若实际 plan 确认为 full workspace，最小可审资源改动是让所有执行该完整构建路径的 shard 得到一致、有限的冷构建预算，例如与现有 shard 0 的 120 分钟一致；每个测试的期限、完整 feature-unified Cargo 解析、覆盖名册、失败处理与重试策略保持原合同。120 分钟只是待 root 选择的现有同级候选，不是本审阅实测出的充足保证。若按实际 plan 区分预算，必须先有明确输出与 job 准入接线，不能靠过时注释推导。

长期减少四份完整构建可考虑同源不可变构建产物分发或合法缓存，但必须绑定实际 head/lock/toolchain/target/profile/features 与 binary；它不是本次最小修复。不能改为拆包的不同 feature 构建再宣称等价于原全 workspace 测试。未获新 GO 不执行此类优化。

预算失败和功能失败应分列：原取消持续保留；未来新预算通过不能覆盖旧失败或把旧前缀成本清零。该结论也不把未知尾部解释为零调用或成功。

## 官方合同定位

- GitHub workflow syntax，job timeout、matrix fail-fast：[官方文档](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax#jobsjob_idtimeout-minutes)；当前文档定义 job timeout 到时自动取消，fail-fast 另管 matrix 失败传播。
- Workflow concurrency：[官方文档](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/control-workflow-concurrency)；cancel-in-progress 可取消同组正在运行的 workflow。
- 固定仓库源：[blocking-ci.yml](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0344d651/.github/workflows/blocking-ci.yml)、[hepta_ci_dependencies.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0344d651/scripts/hepta_ci_dependencies.py)。

本审阅仅 Git 原源码、官方文档读取、文字与时间差分析，0 CI 修改、0 rerun/cancel、0 push、0 Cargo/test/native/benchmark。不是本轮 CI 的全量完成证明。
