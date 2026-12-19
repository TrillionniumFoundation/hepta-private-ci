# Observed owner-fit：Stage2 与 Stage3 独立双 crate 工程门

状态：冻结候选，尚未编译、测试、fix/fmt、H 或工作流触发。仅 ROOT 可以发布唯一 RUN 事件。
实际生产源 `fc6733d6e51548528c5a2c9a9ea077eecc23f677`，tree `b389d524d766de0c159cf543e6708b3165b24cfc`。
格式基线 `2bc2d45fb1d138c76a51160e2e8d8b911242f66b`；正常 compare 返回 ahead=5、behind=0、83 个路径，其中恰为 Stage2 八个与 Stage3 八个 Rust 路径。
运行时仍独立读取完整 NUL tree/diff 和祖先计数；不把 API 的列表或选定 pin 表称为全仓语义审计。

## 源码、事件和准入

57 项共 990292 B 已在实际 fc6733 源提交逐件完整读取，Git blob/bytes/SHA256 与 RUN 每项相符；完整 workspace 还包括这些 pin 之外的正常编译依赖。
源码 checkout 保留整个 codex-rs、.cargo、docs/modules、scripts、原 Cargo.lock；不构造小 workspace、不删除 cfg(test)、不替换旧测试。
工程 checkout 固定到唯一 push 事件头；source 固定上述独立提交，二者不得相同。RUN、helper、workflow 的事件 tree/blob 与原 bytes 再验。
普通 source checkout fetch-depth=64，真实基线距离5；若不能证明完整祖先，失败，不静默扩取。
新路径 owner_observed_actions_v1/RUN_ACTIONS.json 及独立 concurrency group；旧 cache 和 2bc numeric 门不取消、不改写、不重发。
沿用完整已读根 AGENTS；新 workflow 与研究目录的七个嵌套 AGENTS 路径在固定源正常读取均 404，原观察完整保留。

## 已观察的编译输入缺失修复

实际失败 stderr 原件115693 B、SHA256 84468409483368fecef5ab34f8105c03613853cb4f65d78047bb6e0fc304a542，明确 hepta-fleet/src/module_catalog.rs:15 的 include_str! 缺仓库外层 docs/modules/MODULES.json。
新增两针固定调用源0790a39596629b0d042cd1a343688f9f1cb43400及数据e4a5965a06b0af917130bd929158e714684a91bc；二者在 fc6733/f6c343 字节相同。helper严格sparse与完整NUL tree范围同时加入docs/modules。
另对正常搜索发现的71个Rust源在fc6733完整取字节、按文本审查编译嵌入路径；160个直接literal中159位于codex-rs内，唯一外部路径即该MODULES.json。40处非直接形式另逐类说明于COMPILE_INPUT_REVIEW；不把搜索覆盖称为全依赖闭包证明，真实编译仍待本门。

## 唯一三阶段

```text
just test --locked -p codex-hepta-bellman-operator -p codex-hepta-agentd --success-output immediate
just fix -p codex-hepta-bellman-operator -p codex-hepta-agentd
just fmt --base 2bc2d45fb1d138c76a51160e2e8d8b911242f66b
```

已从原 just recipe 和 run-nextest 参数透传核对多 -p 支持；命令在 source/codex-rs 执行。
首次 test 成功且原 source 保持 clean/所有 pinned bytes 不变后，才进入 fix/fmt。
fix 正常退出但 code 非0仍在组清理确认及剩余预算内保留 patch 并运行 fmt；最终门仍失败。timeout/清理未确认不冒进后续命令。
每阶段留下真实 argv、cwd、returncode、完整 stdout/stderr、组状态、快照、原字和 binary diff；任何失败原样保留。
不在 fix/fmt 后再运行测试。postprocessed_content_tested 始终 false；后处理结果必须另由 ROOT 读 patch 后决定应用。

## JUnit 与必要 fixture

原 JUnit 固定位置为 source/codex-rs/target/nextest/local/junit.xml，不随独立 CARGO_TARGET_DIR 移动；首次 test 前拒绝已有 XML，失败收尾也尽量保存实际已存在原件。
68 个 Bellman unit testcase 必须全部最终 pass 且 nonskipped；原10项必要测试和 Stage2 新4项各自按 binary classname 与唯一 leaf 精确验收。
Agentd 的完整实际数量由 XML 观察，不先猜总数；其 native_original_sink_to_bound_training_publication_load_and_current_use 必须在实际 codex-hepta-agentd unit binary 下唯一成功。
该既有真实 Fleet/Memory/签名 durable ledger fixture 内增加五次 native 请求，不把它说成五个新增 test leaf。
全部报告 testcase 不得有最终 failure/error/skipped；保留原 local profile 的 retry/ignored 规则，不称所有尝试都成功或所有未启用 feature 都获测。
classname 规则来自固定 nextest 0.9.143 源 commit 60fa45f638ffc3f35e74afa65737f45fcd32db2a、junit.rs blob 2cddcf28b090d73b33773e823e6afe74ce015285 的实际相关段，并与旧实际 Bellman XML 名称一致；未冒称本次已产生 XML。
正常 Bellman numeric fixture 的6条原行也保全，带原日志位置/hash；它们只属于本次 fc6733 观察，不能替代固定2bc门或直接借用其固定接收验收。

## 工具与资源

普通 ubuntu-24.04 runner；原45分钟 job、36分钟 gate、Rust安装最多5分钟及普通 artifact上传。
CPython3.12.16、Rust1.96.0 minimal+rustfmt+clippy、just1.51.0、nextest0.9.143；沿用原固定 checkout/setup-python/taiki/upload-artifact action SHAs。
helper 的 command admission 窗口2040秒；test1200、fix600、fmt120、short30、owned-group cleanup2、final source capture90秒。
2040限制命令准入/等待，不是严格整体 Python wall；外层 job/gate 的实际取消原件才是平台终态依据，硬取消可能无最终回执或完整上传。
独立 Cargo home/target/tmp，Cargo build jobs及测试线程各1；这不是物理CPU配额，没有宣称 cgroup、物理memory或aggregate CPU硬限制。
仅观察至少8GiB free，不称空间预约；保留 self/reaped children CPU 与各自 RSS，RSS不相加。更大的 Agentd 编译闭包不保证在原预算内通过。
拒绝继承编译执行覆盖；记录真实工具路径并显式固定 RUSTC。未新增安装渠道或环境全局写入。

## 保存与解释边界

所有57项原字、完整受影响源的每阶段 before/after、NUL状态清单、全部日志、原 XML、原 numeric JSONL/locations及完整manifest归档，work/cache/target不上传。
实际路径门只允许两声明 crate 的 src/*.rs 后处理变化，并拒绝 untracked 和范围外文件；权限、cfg、目标等语义仍须 ROOT 读真实 patch，路径门本身不是语义证明。
Gate成功表示固定测试前源通过且随后两个工具正常成功；修后内容仍未测试，dirty本身不是被隐藏或被重新测试抹去的事实。
旧owner59、旧numeric64、旧cache任务结果均不能计为这个新源测试。旧cache run50304023397 的实际编译因缺 docs/modules/MODULES.json 退出101，无JUnit、fix/fmt未开始；本门补正常源码输入，不改其科学源或原失败。
本门不关闭完整CellUpdatePort、neuron credit/frontier/mask或旧working_bytes缺测；它验收真实 native source→签名关系→private observed fit→后重验的已发布接线。
所有源码生成只做纯文本变换、hash、Git blob/readback 与本地纯IO保存；未 AST/import、编译、模型、RNG、科学运行或 ref 写入。发布与唯一实际触发仍由 ROOT 完成。
