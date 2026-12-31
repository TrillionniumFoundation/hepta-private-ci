# Ordinary MCP trace V2：P4 原生资格 001

这份记录对应 PR #8913 的受测候选 `72eeecfc749ac1487dff26bcbc9858fb8d5199d5`，其父为 `6ad1febc0f6c619de5faa1c130caeec5300cc27f`。本次提交包含同一次 test → scoped fix → fmt 的最终源码和原始证据，没有把旧 #8912 的资格移借给新接口。

## 实际结果

原 durable job `1a2cdc7d2aa-13a23-5991` 在正式主机 `pocket4` 已 authoritative succeeded / exit 0。原始资格回执 SHA256 为 `7d0d23e1f2d4b30fc48a3b87cf9251bdc82ee06ed7f2e8eaed0687ad269c1f1c`。

| 阶段 | exit | 子进程 wall 秒（包括该阶段编译） | 原 nextest 汇总 |
|---|---:|---:|---|
| adapter_lib_tests | 0 | 862.189 | Summary [   6.795s] 53 tests run: 53 passed, 0 skipped |
| targeted_integrations | 0 | 403.150 | Summary [   1.436s] 2 tests run: 2 passed, 188 skipped |
| host_lib_tests | 0 | 369.056 | Summary [ 366.572s] 190 tests run: 190 passed, 0 skipped |
| scoped_fix | 0 | 649.143 | 非测试阶段 |
| workspace_fmt | 0 | 1.002 | 非测试阶段 |

共有 **243 个独立库测试方法**：adapter 53 + host 190。两个真实 HTTP 集成先被单独选择执行，随后又包含在 190 项完整 host lib 内；不能把它们再相加称为 245 个独立测试。

阶段 wall 不是纯测试时间，也不是完整进程 CPU 时间。adapter cold build 后的 nextest 测试时间为 6.795 秒；两个 HTTP 控制为 1.436 秒；完整 host lib 为 366.572 秒。scoped fix 的依赖检查另行计时，不混入训练或捕获性能结论。

实际命令保留在 NATIVE_PLAN_001.json 与 RECEIPT.json。Rust 固定 1.96.0，使用仓库原 `just test`、`--lib --locked --test-threads 1 --retries 0`；没有运行 `cargo test`，没有重试失败测试，没有更改 sandbox 环境门。

## 新覆盖与历史覆盖的边界

在本次 53 项 adapter 中，10 项是 V2 新增控制：

- 冻结 typed thread/start、原 TurnStartParams、source / input 关联与漂移拒绝。
- Completed / Failed / Interrupted 只保留为观察状态，authority 始终 DENY_ALL。
- 匹配身份矛盾拒绝、合法无关 thread/turn 忽略。
- 改变的重放、无 start 的 completion、不完整 terminal 不可修复。
- 取消、撤销、过期、stream gap 后不能用晚到 terminal 导出。
- pairing / 去重元数据与最终编码 overhead 均计入预算。
- drop 未 poll 的 dispatch future 消耗请求，实际客户端不发送。
- 首次 poll 前撤销不能发送。
- 已发送后取消不能重新发送原请求。
- 延迟首次 poll 不延长单调或绝对 deadline（两个真实时钟分支）。

host 在之前 189 项基础上新增了一个旧 sidecar 字节与 digest 等价控制。既有普通 HTTP 正控现经公开 trace API 处理真实同一 event spine，再与私有 collector 核对；native model-only driver 的真实 MCP 拒绝仍保留。正控没有伪造 NativeRunOutput、settlement 或 owner row。

**本轮没有生产 cohort / input-consumption 元数据实现，其原生测试数为 0。** 另有 12 项纯参考因果顺序控制，属于单独工件，不计入这里。初始 request hash 仍不是每次 action 的真实决策前状态。

## 资源与产物身份

资格使用独立 target，硬内存 4 GiB、CPU quota 100%、Cargo job 1、nextest thread 1；6 GiB MemAvailable / 40 GiB disk 入场门与原有界执行计划没有临时降低。cgroup memory.peak **达到** 4,294,967,296 字节，memory.events 的 max 为 12,693，oom / oom_kill / oom_group_kill 均为 0。不能把达到硬上限说成“低于 4 GiB”。

终态后原 systemd unit 已 inactive/dead、MainPID=0、cgroup 消失。精确任务目录内的测试/运行可执行文件没有存活匹配；另有 15 个不可读或已消失的宿主进程，记录保留，不据此宣称完成全机进程普查，也没有清理或信号操作。

原 CLI 和 HTTP fixture 是已有 source-built interoperability 输入：旧 b2e4 + 当时 V2 host overlay 的构建产物，保留旧实际 overlay 和构建回执。CLI 正常/构建依赖闭包与本轮改动的 adapter/host 不重叠，锁文件和闭包源未变。它们**不是**一次全新 72ee 完整 CLI 构建；P4 本轮实际重编并测试的是 adapter 和 host。原 CLI SHA256：

- codex：`a4b7da18d8d4cfd60788d54ccc44c9770d0b987f5b39f3bc8a645ce38cbfa993`
- test_streamable_http_server：`f566c11cad71f0781426764976121eadb30d56195d8eb2bab376ae507e544541`

本轮两个 native test ELF 的准确路径、大小和 SHA256 保存在 NATIVE_ELF_MANIFEST.json；大二进制留在原 P4 任务目录，没有伪装成源码或塞入证据压缩包。

## 受测源码与最终源码

测试前和每个测试阶段后都核对七个候选文件、输入文件及父提交。测试期间内容保持与 72ee 相同。

按仓库 AGENTS 的顺序，测试后运行 scoped fix 与 fmt，**未在 fix/fmt 后重跑测试**。六个文件发生格式化展开、导入排序、尾逗号/块格式等机械变化；lib.rs 未变。人工逐文件审查没有发现 owner、scope、字段白名单或 deadline 逻辑变化。最终文件身份在 FINAL_SOURCE_IDENTITY.json，全部差异在 POST_TEST_FIX_FMT.patch。这里不把最终格式化字节称为已再次执行过的字节，也不声称当前 main/其它平台/完整 workspace 已通过。

## 证据内容与存储

`ordinary_mcp_v2_native_001.tar.gz` 是完整本轮原件，**145,647 字节、40 文件**，SHA256：

`d37cfe6a0c38f36aecc0637fd6aab51d55728106013294cf83ac38c095aafef7`

包内包含原始 stdout/stderr、受测/最终七文件、计划、执行器、原回执、两个进度快照、运行输入与终态资源身份。ARCHIVE_INPUT_MANIFEST.json 对每项给出大小与 SHA256。资格归档排除依赖缓存及大 ELF 内容，但保留 ELF 身份。主仓库同时保留便于阅读的关键 JSON、执行器与格式化差异。

原件继续保留：

- P4：`/home/alex/work/hepta-ordinary-mcp-v2-ed6d/native-delivery-001/`
- Mac：`/Users/qianqi/hepta-ordinary-mcp-trace-6ad1-ed6d/native_p4_001/final/`

此前 V1 stale-deadline 静审、ROG 资源阻断/零删除，以及 V3 形成前的错误“model-only driver 能正向 MCP”假设失败仍是历史原件，不因本次通过而改写。此前 V3 完整包 `owner_mcp_v3_qualified_001.tar.gz` SHA256 为 `fcf63dc14ffb4a98db8aae31a3f4d89cca29afe4a8482c203f32c605f7b9695d`，保留在原 Mac/ROG任务目录。这份新包只声称覆盖本次 P4 native-001。

## 权限与科学范围

这是普通 Remote client 的**显式**可见 MCP 捕获库入口及受控本地 fixture 资格，没有默认接进生产 TUI，没有用户收益实验，没有训练/采用/chain authority。调用者的 admission / generation 是关联声明；source digest 不升级权限。

普通 fixture 使用原身份、Never / read-only / empty-env 约束；库 API 保留调用方原权限，不将 fixture 策略冒称为所有客户端的强制策略。没有新 provider、daemon、scheduler、第二 receiver，没有读取隐藏推理、猜 propensity、构造完整动作集合或把 terminal status 当 reward。

可见响应 cohort 需要原 Core 采样所有者生成完整性明确的元数据；输入消费还需要合法 final-use 回执。没有回执保持 Unknown。此处的 243 项资格不覆盖尚未实现的 cohort，也不能支持 foundation model、全面替代 BP 或 PoUW 净收益结论。
