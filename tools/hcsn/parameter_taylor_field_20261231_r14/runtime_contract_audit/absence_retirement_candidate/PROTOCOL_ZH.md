# 当前缺席退役候选：先审源、后限定资格

## 冻结状态

0 新候选 AST/导入/执行、0 部署、0 当前资源查询、0 提供方 mutation、0 科学重放。原 R14 科学状态和次数仍为 UNKNOWN/null。原 v1 和 a8fa 的拒绝保留。

## 源码审核范围

完整审核十份 proposed Python 文件、完整 control/runtime 清单、两份 launcher 候选及独立 scope policy。原件引用在 REUSE_MANIFEST.json。检查 source pins、私有输入/原 job/worker/账户的相等链、两个 fence 的持久顺序、absence-only 证明及 present/exception 不释放路径。

重点拒绝：错误 request/key/job/account；修改 source/input/runner；原 worker 同身份仍存在；原历史记录在前后变化；坏 decoder/坏 phase 绑定；无正常 durable fence；旧维护 envelope 转入新合同；重复 retire；manager final receipt 缺失；提供方 schema/身份/两次缺席之一不满足。

## 单独离线资格（尚未执行）

先准备标准库 source-only 检查和带假 provider 的 model 检查；不得读取实际账户会话、调用真实网络或修改实际 ledger。检查内容需包括：

- 全十源码 AST、hook 原文重建、全 manifest 与 policy 的精确身份。
- dispatcher 必须覆盖真实旧调用链：其它请求默认委托原样；原 R14 的 create/bind/reconcile/release/close-unstarted、stage continuation 及 run key/job 操作均被精确身份隔离拒绝。包括 --option=value 和前置 --provision-key。新维护命令错参数拒绝；不改变旧 registry/global-map/allowlist。
- 有效两次缺席通过，present→present、absent→present、异常/类型错/时间不足/worker未结束都不能生成终态。
- normal 与 manager fence 在第一资源观察前均已持久；此前未知只允许同 fence 的 inspect。
- 缺失最终收据不能释放 reservation；原 UNKNOWN 与原 source/input 字段逐字保持。
- 新 backend/controller 的实际调用清单不含 provider mutation。

资格脚本、假对象边界和数量应另冻结后经 root 审阅。预定单 CPU、AS256MiB、25秒外限；不运行原 R14 科学或任何旧模型资格。当前这份提案没有运行资格脚本。

## 完整包构造与注册

仅在源审通过后创建新的自有 immutable 目录，29/34 复用文件先对原 manifest hash 核验再复制；所有候选、复制品及解释器身份逐字回读。原全局 release-map 原字节必须相等；其余 scoped policy 不变。

不得就地修改旧 release。需要激活时，新的 scope policy 文件必须独占创建；两 launcher 更新使用实际旧 SHA/版本 CAS 并留原件；账户入口一经激活即隔离原 R14 的旧生命周期动作，不能待 fence 写入之后才检查。全局 release-map 与既有观察授权不允许改写。此候选未提供/执行自动安装器；根审阅的是待激活内容，不是已获授权运行的维护结果。

## 后续正式管理操作

若全部静态/离线资格及真实完整包核验通过，root 再审实际固定包与精确计划后，才允许沿原逻辑 request 做正式 plan。plan 包含原 source/input、完整 snapshot、worker身份及未来 fence 合同。

批准 plan SHA 后只允许一次正常 retire，先持久化正常 fence，再进入 manager。若任何提交状态未知，仅恢复同一管理身份、或按已存在 fence 做 inspect；不能创建新科学请求，不能把管理 exit0 当作资源退役。

高层资源读取预算沿既有合同：600秒合作限、32MiB读、8MiB写、24个高层 provider调用、最多16次inspect、最多32条保存观测。本新合同 provider mutation 上限严格为0；授权/SDK/SQLite内部成本仍另列。实际外监督、完整原件与收据必须在后续执行计划中明确并核验。任何失败均保存当前前缀，不放宽门或追加查询以挑选成功结果。

## 无可用缺席证明时

资源仍存在、正常授权不能完成、类型化观察不可得、来源/状态冲突时，继续 UNKNOWN/custody。该候选不会通过删除资源、改旧错误、抹去阶段链或推断异常原因来结束任务。历史科学未闭合这一事实将如实保留。
