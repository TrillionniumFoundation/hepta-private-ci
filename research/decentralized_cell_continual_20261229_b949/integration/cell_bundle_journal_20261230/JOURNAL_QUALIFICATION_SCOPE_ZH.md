# Bundle journal 独立 13 项资格对象

## 固定范围与状态

生产对象为 `04c4b740a34e294cb0353386d0b2427889efffdc` / tree `60dd0fdfe99d8a3223d09b41683c5c86cba22dcf`，根代理已独立复核 7 个新增模块及完整原 owner/storage。资格源必须是它的直接 child，**仅新增本请求列出的 5 个 CI/说明路径**。原默认 workflow、完整七阶段 runner、nextest 配置、两个 lock、原 owner/bundle/storage 字节以及本批 8 个 Rust 路径全部按固定 blob 核验。

本次只准备独立对象。freeze 时 **0 Rust、0 新 CI、0 模型前向、0 MCP 调用**。新增 12 个 Python 控制只验证编排门和合成日志处理；它们的实际执行结果另封存，不能计入 13 个 Rust 测试。715eeac 的实际 parser 4 项通过与 Agentd 编译失败完整原件保持独立，不使用它的通过项来代替本批执行。

## 唯一原生入口

```text
just test --locked -p codex-hepta-learning-artifacts --lib cell_parameter_bundle_journal --test-threads=1
```

精确 13 个名称列于 JOURNAL_QUALIFICATION_REQUEST.json。它们来自源码实际嵌套模块：`cell_parameter_bundle_journal_codec::tests::` 的 4 项和 `cell_parameter_bundle_journal::tests::` 的 9 项。现有原始 Mac 日志 `4195f9c6841e8089a19ff9c2832b0171c151cda7` 下 `integration_20261230/native_b05b25_mac/02-learning-artifacts.log`（blob `cc63eefa8c7007645e7ce367aa09e08f87b0f767`）明确显示 binary 名为 `codex-hepta-learning-artifacts`；这里只借其名字，不迁移旧测试结果。新 Ubuntu 编排使用当前已真实验证的 65518 named_cases 解析器和原官方 local runner 输出合同。

crate 的实际 manifest 仅依赖原 hepta-types/ed25519-dalek，已有测试依赖 pretty_assertions/tempfile；hepta-types 的直接依赖为原 sha2。完整 workspace、原 Cargo.lock 及原源码仍 checkout，不修改清单，不生成替代 crate。此目标不构建 CLI、不启动 Agentd/MCP、不需要 V8 归档。实际编译失败会原样保存，不能把声明的依赖范围写成已编译通过。

拟执行范围是：
- 完整请求/独立 operation_id/expected-head/完整 receipt 的 canonical 编解码与真实旧 owner 校验。
- 原文件的连续发布、关闭后冷 open、历史 ACK、原 rollback 的新代语义。
- 两个真实文件的独占锁、限额/非法请求保持原字节、错误身份与损坏文件拒绝。
- 原真实 file witness 的 write/sync/CAS 前后受控错误，以及单个未见证完整 frame 的冷恢复。
- 已见证历史先确认后才允许截除不完整未见证尾；缺失已见证正文、篡改正文和独立重算错误 receipt 均拒绝。

这些是待运行的真实文件 fixture。close/cold open 不是实际断电或 kill-process 实验；fault wrapper 是测试内对原 file witness 的受控错误注入。**不完整 witness 需要宿主 reconciliation；recover() 不承诺每种失败都能原地修复。** 原文件名及父目录持久性、原/current witness 的保留和独立故障域仍由宿主负责。不能用新建空 witness 代替原件，也不覆盖 journal+witness 同时回滚为一对合法旧副本的情况。

## 原执行环境与门

使用独立 GitHub-hosted Ubuntu 24.04 push 对象，Rust 1.96.0、just 1.51.0、nextest 0.9.103、uv 0.11.3 沿用已支持的固定工具。原 `just test` 仍调用 `scripts/run-nextest.py`，原 local profile、重试规则和测试时限不改。一个原共享 110 分钟总预算涵盖 setup/test/fix/fmt，job 120 分钟保留归档时间；这是上限，不是要求让实验运行该时长。

复用原 `hepta_ci_exec.py` 的有界输出/进程/时间与实际 clean source 绑定，以及原 `hepta_cell_ubuntu_qualification.py` 的日志、计时、后处理封存函数。逐个 PASS、唯一 run、single binary、官方 Summary、完整 log bytes/SHA256 必须匹配全部 13 个名字。缺项、重复、无关项、错误 source、编译成功但零测试、重试/失败/超时、被更换 raw log 都拒绝准入；正常 first-attempt SLOW 仍按原实际格式处理。JUnit 仅在真实生成时保留，不用猜测 XML 契约。

只在全部实际测试门通过后运行：

```text
just fix --locked -p codex-hepta-learning-artifacts
just fmt --base 1c8fd07d2ebb044cb909b44277afbf24723068c4
```

fmt 还要求 fix 成功。base 恰为本批 journal 开始前的实际父对象；不扩大到旧 client/adoption 源。fix 原 recipe 自带 --tests，只做 clippy 后处理，不把其编译算新测试。全部后处理后的 raw patch、改变文件与锁/HEAD 身份保留，**不再测试、不自动提交/推送，也不把修改后的字节标成已获得原测试结果**。

## 仍未覆盖

本批不是整个 artifacts crate 的完整资格，不是默认七阶段资格；不构成双 owner 原子采用、Cell state 冷恢复、原 opaque Native/Memory observation 冷重建、真实在线训练或 foundation 优势。原 bundle-only API 持久化正文不会授予 Memory/source/推理权限；本批控制不得构造公开 JSON 以绕过这些 owner。生产部署的目录及 witness 生命周期仍需原宿主集成，资格对象成功也不关闭这些缺口。

## r2 后继与首次失败保持

本次实际生产父为最小 fixture 修复 `04c4b740a34e294cb0353386d0b2427889efffdc`。它相对 d18 只有一个测试 operation ID 字符串与两份说明变化；原 owner/journal/witness/codec 不变。新资格再次要求原13项全部实际准入，没有删除失败项或继承旧12项结果。

原525e/run52912415100的13项12通过1失败、原profile两次失败、未开始fix/fmt、0B patch，已完整封存在9a0611623f138964cc16c541b3ea45874cfef7f6。r2独立branch、父/tree、测试blob同步固定；旧525e与原workflow结果保持不动。
