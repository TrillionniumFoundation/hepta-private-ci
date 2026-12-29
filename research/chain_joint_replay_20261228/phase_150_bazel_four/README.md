# B02 四库严格构建、Fleet 单测和跨版本输入比较

**[已验证]** 私仓独立分支的 `4d5713289010f588d1bd5bdbb463b8416384958c`，树 `02572ded0b3735ffd178161932c83fe4c7ed6b5d`。第五次构建的四项目标在同一次命令中全部通过。另一个全新目录上的 Fleet 单测实际通过 54 项。两次操作均在 ROG Linux，使用 Bazel 9.2.0、格式 28 和 `--lockfile_mode=error`。双锁、原始源码与生产设置未改。三个公仓依赖固定在 `878b8f9bbdd03b642ff9745283126232fa83210e`。

## [已验证] 五次尝试和执行边界

|尝试|原生退出|四个库中有完成事件且归档匹配的个数|结论|
|---|---|---:|---|
|build1|37|0|归档后缀丢失|
|build2|1|2|缺已锁依赖|
|build3|1|2|缺叠加文件和平台库|
|build4|未知|2|停在 12,328 / 14,135，无关闭回执|
|build5|0|4|BEP 为 SUCCESS，38 条事件，最后一条有结束标记|

第五轮在 2026-12-29 03:31:29.295–04:09:03.967 UTC 运行。两个作业、CPU 2、nice 增量 10，原机最低可用空间约 131 GiB。38 条事件中逐一绑定了目标、配置、默认输出集、文件名、长度和 SHA-256，再核对归档头尾与成员表。四个文件合计 69,020,924 字节、64 个对象文件，另各含 lib.rmeta。所有源文件和模式均按固定索引复核。

|普通库|字节|对象文件|
|---|---:|---:|
|hepta-fleet|5,607,062|16|
|hepta-neuron|11,713,494|16|
|hepta-agentd|42,850,866|16|
|hepta-infer-worker-host|8,849,502|16|

本轮继续使用先前的隔离输出根。Bazel 原生日志有 12,326 个本地动作缓存命中、46 个内部动作和 1,763 个沙箱动作。BEP 记录实际执行 1,809 个动作，合计 14,135。最后一条进度显示 14,130 / 14,135，最终以结束事件、运行器退出和四项成品的共同核对为准。保留 4 条 Bazel 警告，另有 4 条 Rust 未使用项诊断，涉及 hepta-memory 的 cognitive/mod.rs 第 274 行、Agentd 的 plasticity_learning_producer.rs 第 24 和 32 行以及 state.rs 第 245 行。未运行全仓 lint。

## [已验证] 配置分析与 Cargo 差异

原始输出已备份，随后 04:09:31–04:09:49 UTC 使用同一输出目录和 `--nofetch` 分析动作声明。原机另存 4 份原生归档和全部回执，在 aquery 前后重读哈希。13 个 Rustc 动作中按路径和配置选出 7 个目标库动作。四个顶层与三个固定公仓库的文件名、摘要和长度均匹配。7 个库之间有 9 条普通依赖，命令中路径逐条对齐到对应归档。

|目标|直接可见的 crate 特性|展开的输入文件数|
|---|---|---:|
|Fleet|空|318|
|Neuron|空|327|
|Agentd|空|1,532|
|推理 worker host|空|1,458|
|trnm-crypto-primitives|default|369|
|trnm-protocol|default|257|
|trnm-release-bundle|空|293|

输入文件可在多个动作间重复。没有将其相加当作互异文件数。配置声明与普通库宏一致，未见显式 production-cognitive-write、pq-native-openssl、pq-root-v3。历史 Cargo 记录中两种 Agentd 配置均含 production-cognitive-write，不能推定行为等价。查询结果是配置分析，不是实际执行追踪。

**[未解决 / 纯概念]** 进一步审阅 199 个参数文件引用均指向已声明的 74 个不同 .linksearchpaths。回读时这些文件及原始输出根下的 local_linux-fastbuild/bin 已不再可见，原因未确认。已核对的独立四库备份和原始构建日志仍保留。未能由参数文件内容排除其他选项，本报告限定在直接可见参数。独立 Fleet 目录里另有 3 件公仓库，较早以每块 128 KiB 核对全部字节，均与主构建的同名库一致。

## [已验证] 从 4d571328 到 56244dc2 的输入差异

三棵树各有 22,612 个索引项。读取磁盘内容和模式并核对，离线保留目录见证，可从四个 Blob 变化复算三个 Git 根。四库的 src、清单、双锁、defs.bzl 和 Fleet 的全部 24 份文件均不变。Fleet 的额外编译数据 docs/modules/MODULES.json 在三版及其独立测试副本相同。

|后续私仓版本|根树|变化范围，均相对 codex-rs/hepta-agentd/tests/|
|---|---|---|
|82798769ce5d86782c5f66b3cbe0e61ce01b45b2|c6f7d0ba7cbca8beab71411e826ddff500afba45|support/b04_local_task_tests.rs、support/b04_pon_stage_tests.rs|
|56244dc2c8df14c08186163c7ff6854e6d2eaa86|042d1f5d74e785ae20323d7aff9e69cbff641935|b04_ordinary.rs、support/b04_probe.rs|

四份文件均未出现在原版 aquery 的 3,020 个文件路径中。递归展开输入集合后，7 条目标命令均无对应路径或文本引用。普通库使用 src 范围的源文件，Fleet 单测使用 Fleet 库。未发现此差异进入所核对的普通库或 Fleet 测试源码及清单。Agentd 的 B04 集成测试输入确实发生变化。**[未解决 / 纯概念]** 上表两个新版仅用于本包输入比较，不能引用本次旧版成功作新版构建、集成资格、真实采用或生产放行证据。

## 证据和离线复核

- [初始输入与前三轮失败](INPUTS.md) 和 [第四轮中断及续跑历史](ATTEMPTS.md) 分开保留。
- [七库依赖、锁与 Cargo 特性](LINEAGE.md) 说明三份公仓包和四份私仓库的来源与限制。
- [独立 Fleet 单测](FLEET.md) 列出 54 项通过与 3 个 Windows 专用未执行声明，另核对公仓归档字节。
- `build5-complete.json` 是终态采集原始投影，`terminal-result.json` 为离线验证结果。`query5-actions.json` 与 `action-inputs.json` 保留动作筛选及输入元数据。`compared.json` 为私仓三棵树的目录见证。此包不包含私仓原始代码、完整原始事件流、归档字节和实际环境变量。

在解压后的根目录使用 Python 3.11 及以上版本和标准库。下列命令不会发起构建、测试、联网或生产操作。

```bash
sha256sum --quiet -c SHA256SUMS
python3 -IBO validate.py
```

复核程序以普通隔离模式和优化隔离模式各执行 18 项校验，逐项比较输出和留存投影。SHA-256 清单用于检查包内完整性，外部存档时还应单独保存整包摘要。离线核对不能替代重读原机文件或对后续版本重新执行。


## 离线解包

依次执行 `sha256sum --quiet -c SHA256SUMS` 和 `python3 -IBO recover.py`，得到原始归档。解压到新目录，在包含 validate.py 的目录执行 `sha256sum --quiet -c SHA256SUMS` 和 `python3 -IBO validate.py`。仅复查冻结证据，不联网编译。
