# 原 v4 provider 的一次当前只读观察

## 新事实与边界

2026-12-20 **12:44:13.944339–12:44:17.285663 UTC**，通过当前已安装 SDK 对原账户调用一次 `list_assignments()`，返回列表总数 **0**，原 endpoint 的精确匹配数 **0**。原业务 `ndu-adapter-train-cbdf-20261219-v4`、provision `hc-3e7ddac0429a22b7d7c7ba4d19e01fbe99e0c632`、原 endpoint/kernel/path/profile 和账户绑定已先核对。详见 [OBSERVATION.json](OBSERVATION.json)。

这说明本次查询没有返回原 assignment。它不能把 05:52 的历史 `FIXED_RUNTIME_NOT_FOUND` 解释成当时也为零：旧错误只表示匹配数不等于一，旧时点的精确数量仍未回收。更不能由当前空列表推出训练从未执行、历史费用为零、资源曾被成功释放，或缺失 checkpoint 的科学得分应为零。

本次 observer 成功完成与原训练成功是两件不同的事。**原训练历史仍未决，已回收合格 checkpoint 仍为零；实际训练步数、GPU 时间、费用、释放证明仍未知。**

## 原身份与实际执行

新只读 observer 为 `rog/1a2937b0b7f-774e-c4cf`，操作 key 为 `ndu-v4-provider-readonly-20261220-42f4-01`。这是独立观察身份，原业务/provision key 没有改变。[PROCESS_TERMINAL.json](PROCESS_TERMINAL.json) 保留必要的 launch 投影及终态：exit 0、output complete/durable、terminal publication confirmed、没有取消、超时或自动重试。stdout 原件 5,524 B、stderr 0 B；已按 process-read 的原始十六进制字节重建，并核对文本、长度、EOF 与终态字节数。

payload 的单调耗时为 11.619754885090515 秒，包含身份验证、认证、只读查询与文件身份检查。这是基础设施观察耗时，不是新的模型实验或训练时间。

实际 provider 方法调用为一次 assignments，session GET 为零。原 endpoint 没有唯一匹配，因此没有取得经过当前 assignment 验证的 runtime proxy，也没有调用 Jupyter、读取 checkpoint/manifest、执行 kernel 或扩大到其他任务。后续 artifact 读取的前提没有成立。

## 当前安装契约与只读范围

先通过当前 dispatcher 的 `make_plan` 校验完整 control closure 和其 SDK interpreter，再使用既有 `account_launcher.configure` 选择已配置账户、既有 `Backend` 做非交互身份校验。当前 control 是 `private-inputs-process-control-v1`；历史 launcher 已变化，不能假定旧路由仍在使用。当前 dispatcher、closure、相关模块及 SDK 客户端的身份记录在 [SOURCE_AND_SCOPE.json](SOURCE_AND_SCOPE.json)。

已直接检查所用 SDK `list_assignments` 源码：它对 `/tun/m/assignments` 使用默认 GET，解析 `ListedAssignments` 后返回列表，没有进入 allocate/assign/reconcile/unassign 或循环重试路径。没有实例化 `Journal`，没有调用 `Manager`，也没有修改任何账户配置、白名单、安装源或 native target。认证沿用现有模块；其 issuer 查询或凭据刷新不等同于模型调用，凭据值没有输出到日志。

SQLite 仅使用 `mode=ro`、`PRAGMA query_only=ON` 和限定原 request 的参数化 `SELECT`。读到的 controller 行仍为 `RECONCILIATION_REQUIRED`，更新时间仍是 05:39:09.390622 UTC，原行 SHA 与 11:40 读取相同。这是重新读取历史缓存行，不能冒充 provider 当前状态。

原 provision、原 profile、session state、job ledger 及其既有 sidecar 的前后身份均已核对：现存文件 bytes/SHA 一致，三个 sidecar 前后均未发现。相关文件内容没有导出，只保留身份；多个文件的读取不是原子快照。原 provision 本身仍保存历史 `bound`，并不与这次 provider 空列表合成“已释放”的结论。

## 旧 inventory observer 与原件

先对原 inventory observer `rog/1a29202e9c3-774e-b690` 做了一次同身份 status/read，没有重新启动它。status 返回 SSH deadline 超时，read 返回原目录不存在，未收回旧输出。[OLD_INVENTORY_READBACK.json](OLD_INVENTORY_READBACK.json) 保留时间、类别和私有原始表示身份。这个失败与新的成功只读观察分开记录。

完整工具返回表示、原始 stdout/stderr、实际执行的两份源码和安装源读回均保留为私有原件；公开文件是明确标注的投影或重新序列化表示。两份 `.redacted.py.txt` 仅用于审阅：路径、账户、endpoint、kernel ID 已替换，不能把其字节或 SHA 当作实际执行源码，也不能直接作为原冻结 payload 的替代品运行。公开与私有身份在清单中分列。

本次没有重新训练、重新评分、发起分配/提交/对账/释放，也没有用新的训练 key 重试。当前观察数量的歧义已消除；原训练的历史效果与结果缺口没有被虚构为闭合。
