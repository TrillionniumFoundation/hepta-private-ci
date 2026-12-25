# Worker RESULT 的严格 JSON snapshot 修复

SOURCE ONLY。只读固定源码、纯文本差分与不可变 blob 全文读回；0 H、Cargo、下载、模型、import、AST、host 写入或 ref 写入。原 H 1a2abe23064-d253-23c4a 的 Cargo 磁盘失败与收尾失败均保留；本包不重派原 key，也不把旧运行标记成已修复。

## 缺口与真实字段

原 finish 先用 inputs.metadata 序列化，随后 json.loads(raw)==result。Python tuple 序列化成 JSON array，回读为 list，与原 tuple 不等，因而合法保存也会报 whole_result_readback。

固定 byte_inputs.read_file 的 metadata 返回值实际已是 list(stamp(before))，不能把新缓存 metadata 说成 tuple。已核确定来源为 worker_disk.WorkerDisk.new_link_identity['link']=stamp(st)，经 report() 进入 RESULT.disk_accounting.new_license_identity.link。嵌套对象的同类问题在统一保存边界处理。

## 最小改动

worker_build.py 的 finish 内两个 hunks，15 增 / 6 删；函数外所有字节完全相同。JSON dump 使用原 sort_keys/separators/newline/UTF-8，显式 allow_nan=False；先检查原累计 metadata 剩余额度，再解析为独立 snapshot。将 snapshot 交原 create-only metadata writer。回读要求 raw==serialized AND json.loads(raw)==snapshot，两条件均保留。

stdout、返回码和后续收尾失败所引用的 first_error 都取同一 snapshot；冻结尚未完成时保留原 result 的首错。原 inventory、全成员 SHA、末次磁盘门、FINALIZATION_FAILED、时间门和非零返回语义不变。既不删除 tuple 字段，也不删字段后比较或只验 JSON 可解析。原 metadata 返回的字节计费、写入、fsync、close 和完整 read EOF 继续走既有 helper。

新增的是一次 JSON 序列化与一次解析；没有新增文件读取/写入。冻结字节仍受原 8 MiB 累计 metadata 帽，执行仍受原 build 的 600/540/580 秒及 4 GiB/CPU200 总门。本补丁不修复或放宽原磁盘 2 GiB 帽；runtime 作者负责另一个明确后继。新增 snapshot 的 Python 对象分配计入原进程内存上限，不声称只有 UTF-8 字节大小的峰值。

## 五个真实文件有限回归

regression_result_snapshot.py 复用已有 copy regression 的正常固定源 loader、原 byte_inputs 读写和最终保存；导入的是完整原 worker_build 与完整候选 worker_build，不截取或重写 finish，不构造替身生产模块。仅调用 finish，meter=None 明示不执行原磁盘扫描。各例创建独立新目录与真实 anchor 文件，实际 lstat 产生 tuple stamp；所有构建结果值明确是 fixture，不冒充 Rust 成功。

| 例 | 指定预期 |
|---|---|
| 原 finish + 嵌套 tuple | 复现 whole_result_readback，返回 1，原 RESULT 保留 |
| 新 finish + 真实 stat tuple 与多层 tuple/list/dict | 返回 0，完整 RESULT 原字节、字段与 manifest 相符 |
| 新 finish + 原主错误 + compile incomplete/borrow与runtime not_run | 返回 1，主错误及未运行状态保存，正常生成 manifest，不追加虚假 late_error |
| 写后只追加一个空格 | JSON 对象仍相同，但原字节不同；必须拒绝，原主错不被 whole_result_readback 替换 |
| JSON 不支持的非有限浮点 | 严格序列化在 RESULT 写前拒绝；保存原主错与独立 ValueError，不生成 RESULT/manifest |

每例均核原输入 tuple 未被就地改成 list。改字节夹具只改本例刚创建的文件，随后检查实际保存字节；不会触碰旧运行。新增源码本身尚未执行，因此五例实际结果为 null。

计划继续采用原 stdlib fixture 20 秒工作/27 秒收尾/外 H30 秒，512 MiB/CPU100；bootstrap 4 MiB/64 次，普通读 28 MiB/1024 次、写 128 KiB，源首末核对与完整 fixture RESULT 回读。计数按真实读写累积，案例的 synthetic result 与实际文件 IO 分列。请求只有 Root 可审核并派发；当前文件仅存在不可变 Git blob，拟用的 ROG 路径尚未创建。

## 接合

FINISH_JSON_SNAPSHOT.patch 必须以 SOURCE_BINDINGS 所列原 worker_build 完整 SHA 为父件，零模糊应用。若与新磁盘合同合并，Root/作者需重新核完整源 freeze/请求；本候选不会自动覆盖其它新修改，也不要求重建已经完成的依赖库。旧运行源码、日志、费用和失败身份始终不改。
