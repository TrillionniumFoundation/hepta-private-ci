# A：完整训练意图预览与明确数值输入域

本提交在固定父 `113391e5bb2a6e11f70c9f3fd8f470ab622f3acc` 上修改 7 个 Neuron 源文件，保全对应原生执行与独立读回证据。它解决实际训练意图在外部授权前无法完整检查的问题，并把真实 SharedFeatureBatch 数值输入与旧 sparse 输入域区分开。

## 实际行为

`CellHeadTrainingJournalV1::preview` 从实际 learner、request、parent、binding、supervision 和 dataset observations 重新构造完整意图，执行原输入一致性检查，返回完整 use digest。预览不读取权限、不写 admission、不拟合，也不生成 permit；其权限姿态始终为 `DENY_ALL`。真正的 `admit` 重新计算这些内容，再执行原当前 source/ModelUpdate 读取。历史预览不能恢复已撤回的授权，也不能代替原授权 owner。

`CellActionHeadBindingV1::for_numerical_shared_features` 使用独立 numerical recipe 与 profile，绑定完整 canonical parent 和动作含义。原 sparse 请求入口拒绝新 recipe。持久化 decoder 从完整原字段重算两个域，只接受唯一匹配；不重建 SharedFeatureBatch 能力、不把一个公开 digest 当来源认证。旧 use wire 与旧 recipe 保持原含义。

两个新增测试定义进入了原完整测试：一个检查预览没有权限读取、journal 写入或拟合，并检查预览后撤回仍拒绝；另一个检查跨 recipe 的输入/权限混用被拒绝，并通过原 admission/completion 与冷重开保留数值域。测试中的明确 fixture 管理员更新不是生产签发器。

## 原生执行和精确范围

运行对象是保全的完整选定 `hepta-neuron`、`hepta-infer-core`、`hepta-types`，使用新鲜的实际 Linux normal/build/dev 依赖图。原命令按 graph → initial format → full test → scoped fix → final format 执行。所有配方退出码均为 0；测试控制器与首个最终格式控制器的失败另列在下文。

| 原阶段 | 原命令的 wall seconds | 结果 |
|---|---:|---|
| fresh graph | 9.861192 | 实际 3 个本地 package roots；完整原输入未变 |
| initial format | 1.137733 | 原 7 条 scoped Rust formatter 命令；未改字节 |
| full Neuron test | 78.108433 | 387/387 PASS，0 skipped，4 个 test binaries |
| scoped fix | 43.558695 | 一处测试的末次使用冗余 clone 改成 move |
| final format V2 | 0.607041 | 原 7 条 formatter 命令；未改字节 |

387 项包含两项实际进程退出父测试，不以独立 child 定义替代父测试。完整 raw PASS 索引、名字、binary、run ID 与原 JUnit 逐项相等。Nextest 自身摘要为 23.375 秒；上表 full test 的 78.108433 秒还包括该命令内编译和准备。五条实际配方合计 133.273095 秒 wall、110.607956 秒 cgroup CPU；这些不是整个审查的总成本，源准备、完整输入扫描、失败的前置控制和读回另有成本。

原生资源上限为一核、4 GiB。未新增测试过滤或 skip，未延长原单测试配置，没有在 fix/final format 之后重跑测试。

### 保留两次控制器失败

第一次完整测试的原命令成功，原控制器仍报告 FAIL：原 Nextest 的 local profile 按既有配置生成了 `codex-rs/target/nextest/local/junit.xml`，使物理清单从 10,311 变为 10,312。独立读回完整比较了全部原输入，确认原 10,311 个条目不变，只有这一份配置指定的报告增加，并验证全部 387 项 raw/XML 对应。原 receipt 的 `qualification_passed=false` 没有改写，也没有用 target 目录通配排除隐藏变化。

首次最终格式控制器也失败，发生在原 formatter 启动之前：它误把“实际 7 个 Rust 路径加 1 个 JUnit 路径”断言成只有 7 个 changed paths。修正后的 V2 仍把全部 8 路径交给原 formatter selector，验证恰好选择原 7 条 Rust 命令，完整 10,312 个输入前后无变化。原失败状态与 stderr 保留。

### 测试时源码与最终源码不同，差异可逐字检查

测试时 source-domain digest 为 `076dfa0facfd7faa7be6505812034f77520b41e0bced800a919ff4a17fb592bb`；最终为 `84b87c054b2f1cd5c60f19247cce944d73e202ca8eb008b3024835bccef6a5e8`。唯一差异是测试文件中 `let mut old_port_request = request.clone();` 改成 `let mut old_port_request = request;`。全部生产字节和测试断言保持相同。`TESTED_TO_FINAL.patch` 与 `FINAL_SOURCE_FREEZE.json` 保留两套精确身份，因此不声称最终全树字节就是完整测试时的字节。

### 不把选定包结果扩为完整父仓库结果

原实际运行环境还包含从保全 normalized worker source 延续的未选 package 源以及 normalized union Cargo.lock。未选源码 digest 为 `38943447190c67b057b69d88e162271cbf1c31f2b44fba7aff3873f2a327c3f0` 的已记录来源；此处不是整个 `113391` 工作树的重新资格验证。本提交的正常 Git 父严格为 `113391`，7 个 before/after 源与父树逐 blob 核实；运行使用的 source composition 在原 receipts 中明确记录。

本结果不覆盖 worker 的 B/C/D 接入、新 dual solver、完整 Bazel/全 workspace、HIA 未知执行，也不构成 foundation model、独立任务收益、采用权限或链上贡献证明。完整链路的后续阶段分别验证。

## 独立证据复核

原完整归档 `qualified-package.tar.xz` 为 3,897,336 字节，SHA256 `33c4bd4526c8bf451de2947a0befcc521490e811271ab544642a162f822e3fce`。root 使用固定文件 version 分块读回，独立核验 254 个 regular members，其中 253 个由原 manifest 索引，总未压缩 14,068,994 字节。进一步读取五对完整原输入清单、失败格式前置清单、原终端记录、7 个最终候选、6 个原父文件和全部 raw/XML 测试记录。没有重新执行原生配方，也没有把归档清单的完整性叫作每个仓库源码正文的语义审计。

本目录保存关键原 receipts、raw logs、JUnit、完整归档成员索引、独立 root review 与原失败控制。完整归档仍保存在原操作主机与本次工作区，原包身份在 `ARCHIVE_MEMBERS.json`/`ROOT_ARCHIVE_REVIEW.json` 中绑定。两个 root 只读复核脚本的初次匹配错误也保留；修正仅涉及 traceback 的实际断言文本和 Nextest 索引空格，不修改任何原证据或运行状态。

本提交不创建 PR、不合并、不触发额外 CI、不部署、不发行权限或奖励。
