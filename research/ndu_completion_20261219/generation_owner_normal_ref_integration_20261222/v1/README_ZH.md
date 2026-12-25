# 正常分支补齐 generation owner 被动观察依赖

## 确定缺口与修复

固定研究 ref `e167b8595493fa045abe03a34f76531b1cc6248b` 的生产 worker 已调用 `codex_hepta_ndu::GenerationOwnerObservedPathV1` 与 `GenerationExecutionSessionV1::observed_path()`，同一树的 NDU crate 却未包含对应模块、方法和导出。该符号不匹配由实际完整源码与 Git 树确认；本交付没有运行编译器来制造新的失败记录。

五个目标文件恰是原 v5 隔离真实构建采用的五件完整字节。三个当前父文件的 blob、bytes、SHA 与原候选父 pin 逐字相等；两个新路径在固定 codex 完整树中缺省。原十 hunk 无偏移、无模糊精确应用并反构，三个新整文件 SHA 与 v5 SOURCE_FREEZE 相等；两个新模块也与 v5 外源 pin 相等。

不再设计 owner、神经后端、codec 或新资格框架。直接接入已审的原被动事件日志，保留原单次 solver、预算扣费、支持后继和错误路径。

## 源码交付与分组

- `OWNER_EVENT_HOOKS.patch`：原已发表 5013 B 补丁，10 hunk，+56/−1，Git blob `90e5cea776a06dfa245f6a4d942f17b45b78f63d`。可直接引用原正常路径，勿为交付重复复制整套源码。
- `ADD_OWNER_EVIDENCE.patch`：新模块完整增加，244 行。
- `ADD_OWNER_TESTS.patch`：原八例完整增加，235 行。
- 五个完整候选源码 blob、精确父 pin 与目标路径都在 `INTEGRATION.json` 和 `SOURCE_MANIFEST.json`。

生产 group 0 只增加两个源文件，实际 +479/−0；group 1 只更新三个父文件，实际 +56/−1。每组变更行均小于 500。必须两组均完成并正常 ref 全文核同后才把这处接线称为完整，不能在分组之间宣称可编译。

额外存档分组：两个 ADD patch 合计 485 行；本说明、INTEGRATION、清单与索引单列。原 OWNER_EVENT_HOOKS 复用既有发表路径，不计为新存档文件。源完整 blob 可直接用于生产文件更新，无需再发表五份相同的 research 副本。

## 实际八例的原来源

真实 H 为 `1a2ab434c79-d253-22c60`，digest `ccbbf550a53d80f37e98cfbd5a25e827558280c76c0bba555414cba78f2150fd`。原 RESULT 6025693 B，SHA256 `fd2e634383493b093d08a1d05bd1315740102445738d65adc7763eb1db2e2bdd`，完整发表 ref `16e09e53ce079916997a5bb29e9bf5956d61961f`。

本次复读原 source freeze、compile receipt、tests receipt、完整 1101 B stdout 与 H 两原件，并复用已发表的完整 RESULT 独审。八个名字与源中八个 #[test] 一一对应，原结果是 8 passed / 0 failed / 179 filtered out；没有把 179 项写为通过。

原编译命令是实际 `cargo test --locked --offline -p codex-hepta-ndu --lib --no-run --profile ci-test --target x86_64-unknown-linux-gnu -j 2 --message-format=json`；随后运行由该命令实际产出的 test executable，以 `generation_completion::execution_evidence::tests::` 过滤。命令和实际 byte pins 完整列在 INTEGRATION。

以上证明同一实现曾在真实隔离 crate 编译并通过这八例。它不代替修改后正常分支的编译，也不代替 worker-host 的真实集成及 borrow 检查。Root 当前 worker v2 使用同一已 patched parent，只能在其真实结果出来后按该来源范围陈述。

## 结果范围

日志最多 66 个成功转移；只读 plan 和失败 API 不追加成功事件。F64 原字仍是数值点，modeled units 不是实际 MAC。即使 phase=Sealed，八项 complete-policy 缺口仍保留，包含真实 decoder、物理费用、完整反事实律与有界 root moment。接口修复不宣称自然四模态生成闭合。

本交付只进行了固定 Git 读取、文本正反重构及 immutable blob 创建/完整读回。没有 H、host 写、Cargo、import、AST、模型、安装或 tree/commit/ref 更新。旧 HIA / Final Native / 科学门与旧结果不动。Root 唯一负责 normal ref 提交和后续实际执行。
