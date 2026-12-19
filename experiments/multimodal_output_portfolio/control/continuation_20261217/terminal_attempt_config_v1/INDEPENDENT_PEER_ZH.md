# Terminal attempt 自动配置接线：独立静态追加审阅

## 结论及绑定

PASS_STATIC_WITH_ENGINEERING_GATE_PENDING。审阅包 `436581e282bdc2df887a9c004dc92e1c339a9474` 叠加已审 settlement 包 `3f3fef351772b215780d3fe9b90eb655a94e7ec3`，原基线 `f2db14d04e31a842105cc7ae7454cdf804333b4f`。
本轮未运行 AST、编译、测试、fit、文件附件候选或 H；没有 tree/commit/ref 操作。不能把静态通过写成平台或 Rust 测试通过。
6 个源 93237 B，+136/−8，其中非测试新增 71 行。所有完整源码 bytes/SHA256 已独算与身份表相等；五前像对应十块替换逐字双向重放均相同。
新模块 `31967d0731ebdd3b5f0f7a4b218e0758d00d0ff9`；config `eecb1e566db9695d64d5d38e05e608ef5218dd2d`；runtime `41a688bbab92fb28bab9c71f709df2e0b2ac1ae1`。
最终合同 `08c15f0bf91a59fcb0f982018481f1f6d6b63e5d`，精确差分 `d14d1f05fbb3c9990a15508b481c685f76f7f32c`，身份表 `63b72e7a452bacda4ae162bc84becf2b7a059916`。

## 实际源阅读

全文读新 bootstrap 64 行、最终 config 647 行、native helper 116 行、runtime tests 437 行和合同 39 行；完整读取新增测试/训练变体差分。
Stage1 的 runtime 507 行、training tests 536 行与 fixture 266 行先前已全文读；本增量 runtime getter 3 行、训练参数和两新叶又逐项复核，不把无关旧文件计入新增全文覆盖。
另实取原 config `0d1a54ed4e91bc44516d88575d116c12a193cfcf`、原 runtime tests `0b4d7e3177fc72492ad4cf7a33d197fa41de94ae`；其他三前像就是已实读的 Stage1 冻结文本。
实取 Fleet registry `0cfc1a98ee43af7513810a21ad3a9c50c40f9cd8` 的 transition/历史连续性段、model `0f27a264473039867d32c83f387b6cd0cd2d0d74` 的初态和 successor 段，以及 layout `30d3a88e199578ace3e2fb0387e86d0c467e3806` 的 agent_root 定义。
这些主源确认 Stopped generation 0 → Starting generation 1 → 后续严格递增，agent_root 为原 agent 布局。没有将整份 Fleet/path 文件的局部阅读称为全文审计。
原 Cargo `75b207828f8d29d9eab70aed62ece44ddbf05337` 已含 rustix 的 fs feature；此增量不添依赖。

## 真实入口、文件身份与恢复

with_shared_terminal_runtime 原 require_identity、已配置 intuition product host、require_policy_host 同 learning Arc、拒绝第二 owner 的检查全部在自动附件之前，且原字保留。
因此默认无 product owner 的进程不会借此创造训练权、签名者、Memory grant 或新 learning writer。新的 private getter 仅报告附件是否已有，不暴露存储写口。
已由可信 host 显式附加的原 File 组合直接保留；本增量不另选路径覆盖其 scope。
Unix 自动路径固定于原 identity.layout.agent_root()/terminal-attempt-facts-v1；无 caller 字符串或环境变量覆盖。
canonical agent/root、0700 目录、0600 文件权限、NOFOLLOW、原 store 的不同 regular inode/single-link/独占锁均沿真实 API 检查。
agent_root 的合法来源和唯一 writer lock 来自原 AgentdConfig::load；本实现仍依赖可信 host 保全私有路径，未声称抵抗有权同时替换 Fleet 和两份历史的主体。
只在目录缺失、identity.spawn_generation=1 且真实 Fleet=Starting generation 1 时 create-new；第一代也不对已有目录重新初始化。
已有目录仅 RecoverReadOnly：两历史文件缺失、坏 header/chain、权限或 scope 错误均拒绝，不能 fallback 为新库；后代缺目录同样拒绝。
目录或文件初始化中途失败留下原字节，不删除、不重试、不补空历史。成功路径先初始化并同步原文件，再同步子目录和新父目录项。
这是明确保守的兼容性改变：已运行而没有该历史目录的 Unix 部署需要可信 host 的显式迁移，不能把新配置拒绝解释成训练已执行或成本为零。
非 Unix 自动入口原样返回旧 bootstrap，不调用新文件逻辑；显式 File attachment 仍沿 Stage1 的拒绝语义。不能称全平台 durable 支持。

## 两条真实回归的审阅

新增 native_config_attaches_durable_training_storage_without_an_extra_opt_in 用原普通 Fixture 配置走自动附件；原完整 signed sink→fit→publish/load 链仍先执行，之后使用 Stage1 的真实成功、取消、部分失败与历史读回断言。
Fixture 实际在 Starting=1 时组合 config，之后才 transition Running；所以本测试并非假设 Running 可新建历史。
显式 opt-in 变体和原 legacy native 链仍保留；native_chain 的两个布尔参数仅选择已声明分支，不减少原断言。
新增 native_config_recovers_attempt_history_and_rejects_missing_history_after_running 先释放 owner 文件锁，经同 config/learning Arc 重开并在正常 owner 中只读查询，再核两文件字节未变。
测试中整体改名保留独占目录用于缺失路径分支，随后 Running 下 attachment 拒绝且不重建；没有在生产路径实现删除/回滚。
这两叶加 Stage1 七叶构成 Linux 九个拟要求的新用例；它们尚未执行，也没有给整个 Agentd crate 填未经观测的用例数。
Unix 非 Linux 的原 memory-unobserved 范围仍保留；其他平台行为须以真实工程结果为准。

## 未闭合范围

自动附件只接通新 settled 请求所需的正常文件组合。Train、TrainBound、各 observed 版本与原 TrainTerminalTableV2 没有全部迁移。
已有目录恢复永久只读、满库不自动轮换、未知末记录不自动续训；没有返回可发布 candidate 或增加当前 use 权限。
初始化/结算 I/O 未计为零；完整 CPU、allocator、净收益与累计 credit 仍未完成，沿 Stage1 complete_cost_accounting=false。
本增量没有改变已审 attempt 状态机、训练算法、mask/owner/source 重验或 final-admission→settle→send 顺序。
本范围暂无需再修改的静态阻断；仍须 ROOT 固定真实合入身份后执行 normal whole-Agentd 工程门并保全新旧测试、原日志/JUnit及真实 fix/fmt 后像。
