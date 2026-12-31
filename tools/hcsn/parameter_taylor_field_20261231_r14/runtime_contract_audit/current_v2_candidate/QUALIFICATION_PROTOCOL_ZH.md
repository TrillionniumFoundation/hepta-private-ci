# 当前源码族恢复候选：限定复核计划

## 事前状态

本计划冻结时：0 候选导入、0 候选执行、0 新维护 plan/close/inspect、0 提供方调用、0 科学重放。原科学状态未知；下面的零计数仅描述候选操作。

## 第一段：独立源码检查

随附 `verify_source_only.py` 只用标准库读取本目录 `MANIFEST.json`、`original/`、`proposed/`，验证 16 份全文件身份、40 项精确变换的次数与顺序、8 份候选全文重建及 AST。它只从 AST 读取常量，不导入候选模块。用内存 SQLite 的 3 个已固定行检查 NULL、空串和已有错误的 COALESCE 语义；不打开真实作业数据库。

外部实际限制预定为 1 CPU、AS 256 MiB、25 秒墙钟。输出必须是调用方指定的新文件；失败保存先前已完成检查、异常类别和计数。该检查不产生运行时配置、部署、账户状态或科学数据。

成功只证明候选文字、语法及上述局部 SQL 语义；不证明完整维护可以通过，不证明当前资源缺席。

## 第二段：独立静审

审阅者应确认：

1. 原 v1 文件和命令保持原精确身份，新 v2 不把旧 envelope 转为新 envelope。
2. 只接受当前精确 adapter/runner 对；不存在“任一版本”、哈希白名单扩大或跳过来源检查。
3. 五个不变 source pins、原阶段 decoder、原 source/input/account/job/worker 关联保持。
4. 当前缺席仍来自真实提供方类型化读取及间隔条件，不能由版本兼容或本地 worker 消失代替。
5. 当前关闭不修改原科学 UNKNOWN，不重试已未知 unassign，不额外分配/上传/执行/删除 kernel。
6. 正常 execute/inspect/collect 对维护 envelope 的保护，以及 manager reconcile/release 保留路径均覆盖新版本。
7. 所有失败、原拒绝、历史未知及首错均可保留；不将首错字段当最后一次错误。

此段没有 provider 或科学调用。

## 第三段：完整注册包另行审阅

若前两段通过，构造完整的新 control closure：不变基底依赖逐字复制、只加入五个新模块并使用明确的 manager 候选；dispatcher、科学 runner、解释器和原科学注册仍精确不变。正常 compute 包也须包含新 router 与其精确依赖并有完整清单。新控制配置只能指向新的不可变目录。

现有 schema3 observation allowlist 仍保持原账户/作业/runner 限定。若其外层结构必须绑定新的 base-routing hash，需提交该机械重绑定的完整差量；不得扩大 allowlist 或改科学 registry。现有配置和旧 release 全部保留。候选目录不带自动安装器。

在该完整包审阅以前，不执行新正式维护命令。后续正式 plan 必须沿原逻辑 request，使用实际新包全文件身份；其 plan SHA 经审阅后，close 使用精确 CAS 值。未知关闭只 inspect 原新维护 envelope，不再次 close。所有当前资源观测的账户及 endpoint/kernel 身份只保存在私有原件。

## 有界成本

源码阶段不做科学，也不允许网络。正式维护继续原 contract 的 600 秒、32 MiB 读取、8 MiB 写入、24 个高层 provider call、最多 16 次 inspect 和 1 次 durable unassign 上限；这些是运行门而非已经发生的成本。完整外部派发预算与实际调用清单仍须在部署审阅时冻结。一次失败不触发扩大预算、改 source pin 或重放 R14。
