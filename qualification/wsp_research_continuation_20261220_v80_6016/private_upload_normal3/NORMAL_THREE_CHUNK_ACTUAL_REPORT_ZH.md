# 三块正常私有输入资格：实际上传与业务核销已完成

本次仅执行一个预先冻结的合成输入请求。科学子进程成功结束，完整产物已保留；正常释放发生明确失败，随后由已安装的终态缺席核销接口解除该原业务预留。没有重新提交科学任务，也没有将原失败改写为正常释放成功。

## 1. 实际传输与资源限制

上传归档为 2,515,870 字节，SHA256 为 `118554081c822d7b485f5e10ef9ec3e03d3ebbf84b61a15f677bd9b27144ea60`。它按 1,048,576、1,048,576、418,718 字节三块上传。完整原阶段链共 37 条记录，原 source、payload 和任务身份一致；恰有三个 `archive_put` ENTER/RETURN 配对，耗时依次为 5.870737045、10.374718624、6.341488678 秒。没有阶段 RAISE；完整归档读回校验及科学 wrapper 均正常返回。

官方 after-child 回执确认 2,515,172 字节合成输入在子进程开始前经过核验，结束后未变。实际 CPU soft/hard 限制为 45/46 秒、地址空间 1 GiB、单文件 4 MiB、NOFILE 64、CORE 0、单 CPU affinity、nice 15。资源回执与实际子进程身份一致，任务源码在限制设置后导入。这些证据只支持单进程限制，不支持 cgroup、聚合 CPU 或聚合内存配额声明。

原科学状态保持 `succeeded`、`submit_attempts=1`、`cloud_execution_stopped=true`。三个产物和两份日志在 adapter cache 与 router outputs 中均完整，保存原件逐字节/SHA 核对通过；原 17 件快照和输出也完整取回。模型前向、训练、HIA 和额外科学计算均为零。

## 2. 正常释放失败与正式业务核销

原正常 collect 已保存全部输出，但 release 返回 `FIXED_RUNTIME_NOT_FOUND`。该 effect 仍为 `unknown`，没有正常 unassign 确认，故不能把结果写成 `COLLECTED`。

在正式接口要求的原 effect 老化时间满足后，对相同 business key 仅执行一次正常 `inspect`。接口同时核对原科学终态、完整 retained outputs，以及同账户 assignments 与 consumption 的新鲜一致证据；当前 assignment_count 为 0，原 endpoint 缺席。原控制器权威 exit 0，完整 stdout 为 15,269 字节。

最终业务状态为 `RETIRED_REMOTE_ABSENT`，lease 为 0；核销回执明确 `remote_mutation_performed=false` 和 `original_request_must_not_be_replayed=true`。这表示本地业务预留已解除，不等于发出了成功的云端 unassign。

基于前后两份实际保存记录，只有 `events`、`reservation_retirement`、`state`、`updated_at` 四个顶层字段改变；lease 在该原快照中已经为 0，最终仍为 0。旧事件完整保留，effects、receipts 与 outputs 逐项完全相同。因此原科学成功、费用/操作历史、原 release unknown 及全部输出均未被覆盖。

## 3. 归档字段的明确区分

早期 `ACTUAL_TRANSPORT_VERIFICATION.json` 中，`archive_bytes` 指上传归档的 2,515,870 字节，而 `archive_sha256` 指本地 retained 证据 ZIP；这两个旧字段不应当被配成同一文件的身份。本次保留原结果，并在 `FINAL_PROVENANCE_AND_RETIREMENT_V2.json` 中显式分开两类归档。

上传归档身份见第 1 节。retained 证据 ZIP 则为 25,380 字节，SHA256 为 `99e235aa3ea843a2994ca1f17b84033fc289adecd903b221692312850eec0a71`。两个文件均已与真实保存字节核对；这个澄清没有改变原阶段验证、输入回执、科学结果或业务核销结论。

## 4. 已闭合与仍未覆盖的范围

当前源版本对这一个正常三块合成输入，已经实际完成上传、完整读回、隔离子进程、before/after 输入回执、资源回执、完整 retained outputs，以及原失败后的正式终态缺席核销。

这不解释此前旧任务 `ConnectionError` 的根因，不证明部分上传恢复、任意网络条件、取消或崩溃路径，不代表正常 release 已通过。没有进行故障注入或修改旧任务、账号策略、守卫及限额。实际模型质量、3072 原生权重工件事务和 HIA owner 的质量证明是另外的资格边界，不能从本传输成功推出。

所有原请求、派发前意图、控制器身份、完整 RPC、科学回执、阶段链、历史失败与最终核销原件均保存于私有证据包；公开摘要只投影必要字段，不替代原始证明。
