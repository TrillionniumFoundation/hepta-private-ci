# 当前既有 runtime 的本地观察实际结果

H `1a2a8d0b8c0-d253-1e0c5` 实际退出0，complete/durable/terminal confirmed，stdout11027 B、stderr0，双EOF；没有超时或取消。STDOUT.json 保留原始完整输出字节。

当前 endpoint 的本地账本只命中 `4863f1ae-187c-401d-a8b1-8346a9dc848e`，状态 succeeded、submit_attempts=1，receipt/manifest字段存在，与既有 owner 的 profile/kernel一致；同 endpoint 的 active/unknown计数为0。旧 ba1f 及 UNKNOWN 5e 位于另一个 endpoint，5e状态仍为unknown。两业务record首末相同，20件原release源首末SHA相同。

这只是原 SQLite 的只读事务快照；receipt存在不等于已审停止回执，本地succeeded不证明远端空闲或独占。本任务没有bind、submit、provider请求、record修改，也没有获得runtime ownership。原 create 的 owned-runtime 门仍未通过。

v1 在导入和SQL之前因一个原已固定模块149178 B超过通用131072 B读取帽而失败；v2仅对该精确路径采用其已观测大小，仍要求原SHA。v1失败、原源码和账本全部保留，详见上级ROOT_REVISION_V2.json。

本次普通文件返回1169451 B/45次，SQL每1000 opcode进度回调43次；内部输出前wall628990620 ns、CPU472307392 ns。这些是本地投影的测量，不是云或模型性能，SQLite累计物理读取量未测量。
