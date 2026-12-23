# 真实147投影V2：启动未知，原身份已正式隔离

本次没有取得可用于判断模型质量或复用 baseline 的完整科学输出。唯一原 H job 为 `1a29ca885dc-d253-8a22`，key 为 `wsp0b80-real147-projection-once-v2-preload`，request digest 为 `3f16d41746f865a512c26515a6ac22e3ca129741384b37c5a4e71c86dc4588b8`。原启动返回 `launch_unknown`，两次同身份 status 均无法找到原 job 目录；精确 root 下的 lock 与 `real_once/RESULT.json` 也未找到。缺席观察不被解释为历史未执行证明。

## 已核实的准备与修订

冻结协议为 `77a5701b995c3b7c1aeb26e1d2ddb003096c73b28a18687327854d6e97916c91`，runner 为 8,101 字节、SHA256 `e1d2893ca1f4303e0ee4c832d351ce8d454bb2c6767e85c4cbaacd65a9d7aa50`。修订只涉及预加载 Python 3.14 `_ast_unparse`、明确旧/新 launcher 的资格身份例外及事件/审批标签；另外18件源逐字不变。

原 V1 的实际失败和合成资格完整保留。原合成仅对不变科学核心继续提供证据；没有重跑原合成，也没有把旧 runner 的资格冒充为执行过新 runner。原 V1 的 31 份文件共 426,085 字节已在 Git commit `4ed5ccf540e147dc9f9c762365a207299a5bf1a5` 全文读回相等。

V2 的31文件、146,498字节先由独立 byte-stage job `1a29ca64e5d-d253-89f7` 保存，明确 durable succeeded0。完整 stdout 4,260字节，stderr空，无截断；31件随后经文件接口再次全文读回相等。stage自身 CPU为0.002260794秒、wall为0.034398274秒，仅复制/哈希/保存，不导入模型或投影器。H 控制器及传输 CPU不包含在该子进程计时内。

## 正式同身份 fence

父审后，调用正式 `process_retire_unobserved`，只携带原 job、原 digest 与明确的 historical-unknown acknowledgement。接口于原 launch lock 下建立 future fence，返回：

- `state=retired_unobserved`，`future_original_launch_fenced=true`；
- `original_request_must_not_be_replayed=true`；
- `historical_execution_outcome=unknown`；
- `current_process_quiescence_verified=false`，`business_effects_reverted=false`；
- fence为818字节，SHA256 `aeb76efd605520097d7f5109fe10f9c1b828aff206c0a1dcc88a609847807238`。

原管理返回的 `retirement_publication_confirmed=true` 完整保留。其后同身份正式 status 标注 `authority_scope=current_fence_only`、`status_authoritative=true`、`historical_output_available=false`、`output_complete=false`、`reused_retirement=true`；该后续 status 的 `retirement_publication_confirmed=false` 也保留原字，没有覆盖初次管理回执或手改字段。两次观察的作用域按原字段区分。

fence 只隔离未来原启动，不恢复历史结果，也不证明当前进程静止。因此没有新key、新版本、重放、signal、手改registry或新真实实验。当前 H 可见能力没有另一项已确认的同身份只读 quiescence 证明；普通 host PID 分页不自动提供原作业所有后代的严格证明，cancel则会产生 signal，均未用作替代。

## 科学与成本边界

V2 的实际 head/投影/occupancy 次数及实际CPU仍未知，不能记为0。仅准备阶段的零调用有明确证据。没有 candidate质量结论，没有可交给Belief的合格 baseline，也没有生产采纳。原科学预算和请求封套未被扩大；这里记录的是授予的上限，不冒称未知运行消耗已经被测得。

Library配额已满，未反复上传或删除旧用户文件。完整源、来源修订、审批、原请求、stage读回、UNKNOWN状态、精确路径观察和正式fence回执保留在本地并随Git交付；远端固定源目录也保留。
