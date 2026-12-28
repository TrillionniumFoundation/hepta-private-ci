# V85：原 HIA 执行结果接入不可变权重事务

## 当前状态

这是已经写出的隔离源码提案。尚未构建、执行单元测试、启动 HIA/runtime、读取新模型数据或调用参数事务。它继承 V84 已实际完成的 3072 字正向工件与完整逆工件机制，新增的是**原 HIA owner 与实际返回字的接合**。

V84 的成功只表示不可变工件发布及逆工件逐字恢复成功。原生事务没有重算有效父权重预算，模型质量未通过，生产指针未改变。新版本没有提高这些状态。

## 只观察原 owner

`hia_weight_origin_v1.rs` 是 `hia_provider.rs` 的子模块，能够调用既有私有报告验证函数。唯一生产构造路径为：完整原 `hia_evaluate` arguments → 原 owner key → `acquire(key, false)` → 原 `PreparedRequest` → `native::observe_request` → `observe_prepared_with_contract` → 持原锁重读原 owner 全字节。

原 job 必须一致，原进程必须权威成功，完整 stdout 必须通过原请求、catalog、worker、backend、profile 的验证。评价必须 completed、完整、workload 完成且终止确认。accepted、unknown、rejected、incorrect、budget_exceeded、cancelled、inconclusive 均不进入权重发布。

`AuthenticatedEvaluation` 不实现 Deserialize，字段私有。请求不能传入认证记录、owner SHA 或 verified=true 来构造它。新模块没有调用 `hia_provider::execute`，不派发、分配、修复 owner 或消费 terminal lease。

`acquire(false)` 复用既有 Unix fd、权限和 flock。它可能对既有目录 sync，并等待原锁；“只观察”表示没有新应用记录、科学执行或 lease 转移，并非没有系统调用或硬实时 wall 保证。外层沿用 retained transaction 的 300 秒响应期限；超时不取消后台原任务，也不授权换身份重投。

## 完整证据与全部参数字对应

`weight_hia_measurements_v1.rs` 接受四个已保存的私有文件：evaluation receipt、measurements、full cost ledger、workload。路径限于管理员 workspace roots；既有 fd reader 要求普通文件、0600、当前 owner、单 hardlink，并比较同一 fd 前后元数据。

文件内容先视为未信任数据。完整字节必须匹配**原 owner 认证报告中的引用**；workload 引用来自认证 measurements。调用方不提供预期 digest 作为 authority。使用既有拒绝重复键的 JSON parser，四文件上限分别为 64 KiB、16 MiB、16 MiB、1 MiB。最多读取 33 MiB + 64 KiB 原始证据，JSON 内存有额外开销，此上限不冒称总 RSS 上限。

第一版只支持固定 `wsp_f32_word_payload_v1` Core：`54c2d8e8d0d84e98e46b0a1ca93c6943fd6d67e8f82d2cadeb690882e1dd447d`。该 21 算子程序检查旧字相等、旧新字有限并返回新字；它不是优化器。大于等于 2^32 的拒绝编码不得落盘为 F32 参数。

映射按 tensor name、flat index 严格排序。全部拟编辑字与全部 workload cases 一一对应：函数、序号、三个 u32 实参必须等于 `[原字, 原字, 新字]`。不接受缺失、额外、重复、字符串/浮点/负数的宽松整数转换。实际 native 与 VM 返回值必须恰为新字，且与原始 child report 该序号记录全值相同。两侧案例数、已完成数、repetitions=1、warmup=0、退出码、终止状态、artifact/Core 身份均严格匹配。

Receipt 还须匹配原 request 的 context、build receipt、verification receipts、图像及原 owner installation。每个 F32 字有限，总数最多 3072。之后 storage cohort 仍要核真实 descriptor、完整源 SHA、真实旧字、局部与全局 stored L2、完整目标读回。因此，让 HIA 对调用方提供的两个相同数字返回成功不能绕过实际源字检查。

位置映射仍由调用方提出，再由权重事务在实际工件上检查。此固定 Core 接收字三元组，没有读取 checkpoint、tensor name 或 NDU 目标。Native gate 建立的 mapping digest 不能被说成 HIA 自己定位了参数电路，或 HIA 已优化这些位置。

## 新版本原生事务

新增 `weight_hia_cohort_patch`、`weight_hia_cohort_restore`、`weight_hia_cohort_status`，名称符合原小写字母/下划线审计 grammar。工件前缀 `whiav1_`，journal 前缀 `f32-hia-v1-`。

它共享已有 owner fence、四个 permits、store lock、8 GiB/128 artifacts 总配额，以及同一 `weight-cohort-journal-v1` 的 128 个累计 journal。未另开配额或拆分 3072。认证来源写入私有 manifest，其 digest 又进入 intent/outcome；不是只在 RPC 返回值附加 verified 字段。

逆事务只生成原生 inverse。它明确记录 `inverse_words_hia_evaluated=false`，绑定正向 manifest 与原认证来源，完整逆工件须等于最初源 SHA。Status 只读原 intent/outcome、完整工件和 retained provenance，不调用 HIA，不重新认证远端 owner，不补派或修复。

沿用 `WeightEditPlan v1` 仍是 proposal 层，其旧 `hia_owner_verified=false` 不被改写。新记录区分 `proposal_plan_admission` 和 `hia_origin_admission`，后者只证明实际字来源：

| 状态 | 此版本结论 |
|---|---|
| storage factor | 实际 F32 存储差的 exact dyadic L2 门 |
| effective parent | 未评价；RequireVerified 继续拒绝 |
| behavior / NDU | 未评价；正质量与生产采用继续拒绝 |

## 来源与实际验收缺口

源绑定 runtime main `145dc5b89ad35018f47c6c0c045d3888d6876192`，其 src 与 V83 基底 `588f31d4501e3f6b0a4aaa7e32ff57cd0beee0f1` 相同；原 compare/tree 在 V84 gap 包。新增 reader 原件按 Git blob 逐字验证。

旧 1024/3072 算法、audit 许可和配置不改写。三个宿主文件只新增模块或工具注册。构建必须使用 V83 准确 14 件 overlay，包括实际修复的 canonical 十进制字符串 descriptor ABI，不能用 V76 旧 descriptor 替代。

新版本改变宿主源码字节，source-bound intent 仍须由创建它的原版本观察。**不得替换旧二进制并声称能验证全部旧 intent。**此提案没有安装步骤；原版本与原状态保留，新编译/运行用独立目录和身份。

实际接合需要同一正常 controller authority 中有完整原 HIA owner。V84 隔离 desktop 会话不能替代此前 x230 HIA owner；仅下载 receipt 或传 caller SHA 不够。下一次真实请求必须具体绑定原 authority 或另行批准、正常创建的新 HIA owner。缺失时拒绝，不能猜路径、复制 owner、改 inventory，或用 execute 冒充观察。

首个端到端验收应是独立冻结的小 workload：真实 F32 旧/新字 → 一次正常 HIA evaluate → 完整四件证据 → 新 cohort → 完整 inverse。该测试证明接合机制，不能当作收益实验。模型质量仍须同 checkpoint、输入、预算、候选的实际模型/NDU 对照；effective-parent 预算也需独立 owner 验证后才可新增通过状态。

## 未执行的针对性资格

13 个有界 Rust 用例源码覆盖新 owner 完整性门、证据摘要/重复键、案例覆盖、实际字/拒绝编码、native/VM 原记录对应、来源身份、累计上限、不能注入认证字段、inverse 方向和正质量拒绝。文档 fixture 明示未认证，不构造内部认证类型，不运行 provider、HIA、模型或真实参数事务。

它们尚未执行，不能冒称真实 owner 生命周期已资格。先审源码与具体离线构建请求，再沿用原 Cargo.lock、已有依赖和 2 CPU/8 GiB/3900 秒/nice 15 上限完成恰好 13 项测试及编译。失败保留，不自动下载依赖或重试。通过后仍需实际生命周期单独审阅。

## Collector 审阅更正

已纠正此前把 legacy max_artifact_bytes=32 MiB 称为总量的错误。固定 remote_runner/hepta_colab 检查单件大小。Router.collect aggregate 取冻结调用 max_bytes（默认 64 MiB），累加 intent.artifacts，含两件 official；stdout/stderr 各自检查且不计 artifact aggregate。N 的 32 MiB 可以作为实验自设更严总 cap，不能写成正式 profile aggregate。原 100 MiB 输出超过默认 64 MiB 的风险仍存在。源码身份见 `COLLECTOR_REVIEW_CORRECTION.json`。
