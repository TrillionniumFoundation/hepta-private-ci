# 并发 source 观测修复：实际验证与 GitHub 交付

生产修复已推送 [PR #8868](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8868)，commit `b5a68431c53eaae2acaed5999be6879b583c3030`，固定父提交 `81ddffff7980820f6afde14c5afeaceb281fecd4`。本次读回时 PR 处于 open，未合并。

## 修复的实际问题

当 source 写入已经获得许可并进入执行、但数据库事务尚未提交时，恢复线程可能暂时读不到 receipt。将这种缺失作为已经拒绝，会把仍可能提交的写入提前终结。修复让生产适配器将观测时刻的缺失保持为 Indeterminate；低层 NotApplied 枚举仍保留其“当前快照未见”的含义。精确记录与相同身份冲突的查询合并在同一个 SQLite SELECT 快照中。原写入事务的 CAS 和 durable receipt 语义不变。

新增回归使用真实 durable writer、FinalUse、SQLite 与丢失确认路径，以 Notify 固定写入/观测交错。验证未提交时不会错误拒绝，提交后能恢复同一 receipt，真实冲突仍进入隔离；没有 sleep 或脱离管理的后台任务。

## 已完成的正常验证

| 阶段 | H 作业 | 结果 |
| --- | --- | --- |
| TEST | 1a2c59cb957-49c7-1df68 | 307 passed，8 skipped，1 test binary |
| FIX | 1a2c5a10e6a-49c7-1e02b | exit 0 |
| FMT | 1a2c5a5eb2b-49c7-1e111 | exit 0 |
| 最终源码收取 | 1a2c5a9bc27-49c7-1e1b6 | exit 0，全量读回 |

遵循仓库 TEST → FIX → FMT 次序。FIX/FMT 后没有重新运行测试。最终与测试前源码的变化仅为空白及尾随逗号，所有字符串常量保持原字；逐文件差异与原文随证据保存。

测试完整 stderr 为 199439 字节，SHA256 `58dfedb85db77559608992a6f8ae5cdaa21b47ff618eff3b5e8d4b14f839c3f2`，13 页收取并校验双流 EOF。H 状态均完整、持久、terminal publication confirmed；没有自动重试、超时、取消或截断。编译显示 3m05s，测试 26.855s。

8 项 skipped 是既存容量、历史、延迟、crash child/matrix、千次 SQLite stress、千次真实 child-kill soak、writer crash probe 限定项；完整源码注释随最终收取保存。本次没有将它们记作通过，也没有将本 crate 门外推到整个 workspace。

## 准备与失败记录

首次使用本机 partial/promisor 仓库作为 shared clone 来源，因上传服务不允许 lazy fetch 缺失对象而失败。原步骤、exit 1、完整 stderr 和失败目录记录保留；没有据此声称仓库损坏。

随后使用独立 v2 目录，绑定既有只读 object cache，经正常 GitHub 固定 SHA fetch 建立干净 detached checkout。15 步准备成功，完整 PREPARE_STEPS 原字收取。源码写入前核对 parent、tree、AGENTS、justfile、旧文件 pins 和新增路径不存在，写后读回严格相等。仅复用编译缓存，没有复用其他源码的测试结论。

最终收取启动后曾发生 Root 的 peer metadata 字段查找错误；该收取作业没有重发。错误记录和同一作业的完整成功结果都保留。

## 交付范围

最终 3 个源码文件、196 additions / 52 deletions，共 248 changed lines；提交后逐文件全文读回、精确 changed-path 集合与分支 ref 核验通过。修复建立并发状态和恢复语义，不构成 NDU 最优性、模型质量提升或 HIA 原生性能结果。

SOURCE_ORIGINAL.json 原字封存当时 SOURCE_ONLY 包，ACTUAL.json 单独保存后继真实执行；历史 UNRUN 状态未被改写。
