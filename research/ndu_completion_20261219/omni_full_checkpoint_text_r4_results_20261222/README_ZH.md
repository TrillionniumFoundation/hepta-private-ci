# Omni 完整 checkpoint 文本请求：R4 实际失败记录

本次唯一 R4 已真实结束为 provider failed / exit 1；控制命令 exit 0 表示控制程序成功回收终态，不表示模型成功。固定源码发布为 `bd70df96098cfe5493dbe3e594f6476d8b7086a1`。全部原件保留，未重跑科学任务。

正式运行前，已发布的14例备份识别回归实际通过（3接受、11拒绝、0.093653868秒），没有Torch import、原生或模型调用；它只核所改文件门，不预先证明真实依赖或模型能运行。

## 实际推进与首错

R4 通过完整官方 Torch wheel 的 554,620,639 字节 SHA、12,261 个 overlay 成员及一个不参与 import 的官方入口备份身份核对。随后完成八个已安装原生分发的整官方 wheel / RECORD 核对，在导入前命中 `loaded_closure.py:113` 的 `fixed_native_version:nvidia-nvjitlink` 拒绝。

原源将该版本要求写为精确 13.0.88；这份失败记录没有保存实际安装版本，因此本报告不补填、不推测该值。八个分发已过不等于整个依赖闭包或 ABI 已通过；本次没有进入 Torch import、真实 ABI、完整模型载入、READY 或生成。

原件记录 pre-READY 前端与神经调用均 0、text_records 0、optimizer_updates 0、policy violations 0。顶层 actual_requests 和 actual_backbone_forwards 原值仍是 null；它们没有被改写为 0。

## 退出、释放与时间范围

安装子进程实际 wait 0；科学子进程实际 wait 1，WNOWAIT 终态与返回码一致，最终 ECHILD，未发现待回收后代，未超时。provider 区间为 81.3179572 秒，worker 为 60.286689036 秒；这些包括相应初始化/来源验证，均不是模型推理时延。

五个原始 provider 工件均通过官方 fetch 实际返回 0 并核字节。正常 release 实际返回 0、phase=released、一次 release 提交。此结果只属于 R4；不改变旧 R3 release 失败历史，也不解除原 metadata UNKNOWN。

## 保存范围

完整 archive 为 3,031,768 字节，SHA256 `bfd66ebc1626f37ae0db853b0ef8c9356cce0bc3853554a63f2c43b6090b4381`。独立保存字节回读核对 123 个普通成员、22,149,438 字节逻辑内容及两层 manifest，实际退出 0；没有导入候选、调用模型、重下载权重或重新枚举科学案例。源/输入首末身份相同。

公开 SUMMARY、完整成员身份表和规范化首错文本不含账号、会话 nonce 或控制能力。完整原始日志/发布回执/控制工具返回留在私有 ROG 任务目录。R4 尚未完成真实部分模态闭环，更不能作为四模态生产成功或性能证据。
