# 真实产物与独立选择的绑定：首个 17 测试资格门

固定生产来源为 `dcf5832b31b24b0d8463a5d5b29901f5515d0f44`。四份候选源码与 `bea19bb7d63aeae2c40ea51300a77389ea40c778` 内的完整字节相同；可执行胶囊只增加明确 schema 与 base_revision。两个旧文件增加私有模块与公开 reexport，两个新文件实现绑定及五个边界测试。当前尚未编译、测试或推入生产路径。

## 解决的具体缺口

通用选择 receipt 已有候选与基线标识、产物 digest、代数、固定评估计划和独立签名。新入口进一步要求真正的私有 ProductArtifactEvaluationPlanV1，把 receipt 与计划内的候选、基线、runtime、adapter、长度、角色顺序、objective、dataset 和 generation 对齐。只有公开标识或摘要的对象不能直接构造此绑定。

新值保持原选择内容并提供 live trust/Unix 微秒重新核验方法。Clone 保留可重核的事实，不代表一次性权限。Gaussian 冷恢复的 BOOTTIME domain 与这里的 Unix 证据时间不同。原 registry、current-use、Gaussian issuer、持久采用与任务效果仍须自己的入口。

独立源码评审 `3ba3b41bf78d103110da320f96bd4cedc77d4047` 未发现本绑定范围的 must-fix；四个候选和两父像的长度、SHA256、Git blob 均已核对。Rust 资格等待本次原执行。

## 精确回归范围

| 分组 | 数量 | 覆盖 |
| --- | ---: | --- |
| 新 join | 5 | 完整绑定保留，已签名错误内容/代数/角色拒绝，runtime/adapter/顺序，原时间边界，Qualification 不得提升为 SystemLongitudinal |
| 原 selector | 3 | 签名载荷、独立准入/回滚、代数与基线 |
| 原 artifact provider | 5 | 完整载荷 preflight、持久 holdout 消耗、计划身份、非法载荷、原 signed qualification/committed sink |
| 原时间单位 | 4 | 同一样本微秒相位、毫秒 dataset 与微秒证据、到期与原签名字节、窗口/observer 时间错配 |

精确模块名从原 module/path 链逐项追到并保存在 EXPECTED_TESTS.json。完整运行时 inventory 必须来自这次 nextest list。过滤项不算通过。新五项内部合成 Prepared，原回归也使用 fixture facts/keys；这些测试不构成真实未来观测或独立组织的新统计证据。

## 控制与资源

沿用已执行 combined19 的原 13 命令、2 CPU、12 GiB、7185/7200/7240 秒约束、0 retries、完整 source inventory、逐阶段 fmt/fix 差分、完整 ELF 与原 JUnit/日志核对。四个版本检查之后依次 fmt、metadata、fix、末次 fmt、fmt-check、Clippy、普通 lib build、精确 list、just test。其它源码与锁保持不变，测试后不再修改源码。

变更限于四源、两父像、两新增和17个精确身份、独立名称及一次 push marker。原进程观察、WNOWAIT/reap、deadline、资源监测、JUnit/summary 函数 AST 相同；原源码盘点支持 Git 120000 链接字节。完整差分在 CONTROL_DELTA_R0.patch。无 Cargo 依赖、feature 或 include data 变化，原 Bazel Rust glob 继续适用。

纯 TOML 只读分析实际得到7个本地crate、7个外部直接名；固定锁的所有版本/target边保守展开为127包、227边，没有HIA/V8/deno标记。这是源分析而非实际Cargo解析或构建。原201 manifest、锁、脚本、两次真实结果和输入未变检查均保管。原来源标签f935保持；新dcf输入等价由独立完整readback绑定。

## 后继采用

真实 changed/fresh-task 消费者应显式要求新类型，重核当前信任与完整实际载荷，再经过原 artifact/current-use/owner。不同任务需要新的 seed 和任务起点；同历史 prior 迁移保留 cursor/history，二者不能替代。生产闭合还要实际 checkpoint commit、冷使用与全成本独立未来评价。
