# 条件原生恢复 V2：实际执行结果独立只读审查

绑定原协议 `d537890d8bd066f48e57dfd0d4e7774e989018ed8e3dff8519d160936b9a9359`、原结果 `7ccf5b7488124bc456b0f59187178ba99c24cafc5ea6cbcee8fd75fb1fd743e1` 和真实 job `1a2c5739c87-49c7-1d8f7`。本审查只读既有文件和原始回执，没有新增 HIA、模型、parser、patch、restore 或独立远程文件读取调用。

**结论：这一次已知历史数据的隔离控制链确已完成：真实 native patch → 真实 HIA 质量拒绝 → 以本次实际 artifact ID 调用真实 native restore。** 原 H durable 终态 succeeded/exit0，未超时、未取消、没有自动重试；不是从旧无条件恢复结果推断出的条件链成功。

## 原始执行和工件证据

已经读取完整私有生命周期原件（27964 B，SHA `6902bf5255b24dd5fda96225b5f1813784788ed6421ac306bced0cc6ec3394bc`），其真实 H terminal 仅移除 launch_nonce 后与公开 EXECUTION 完全相同。没有重新发布私有字段。

两份 native 原始 JSON-RPC 分别为1084 B / `81c1d29e4255e4032556ee8fbde4df421bf46a82667ced4d94d574a0f37013e1`，1086 B / `71241fccdd6dc8f818b2b93a2f7a0ea271479e3c0a2653800207419cfa87224d`，均实际读回。它们的结果字段与公开投影和 RESULT 一致。

| 动作 | 本次 artifact ID | 9988 B 工件 SHA256 |
|---|---|---|
| patch | wa1_a67e359966b102ae1107c9b898dd60a266103b2575b636a62f0631d6ab7ab4de | 39f85685dbdbcc33a4468b330828cdf8a3be81d2176863bc9c752111f4698a68 |
| restore | wa1_2cc2cfc776f98b0ca1f186b8a5f9b261953b4a27f1615b5a5e70929fe7aeec48 | 94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0 |

两工件 reused=false、changed_bytes=3022；patch 源是原 child，restore 源是本次 patch 的候选。还从生命周期内的原始 H file_info 回执独立核对：查询路径恰为各 native receipt 返回的真实路径；全 SHA、9988 B、0600、UID/GID、版本的设备/inode/长度与执行记录一致。原执行已对恢复结果作全部9988字节相等比较，事件和最终 SHA 也一致。

这是产生反向恢复工件的 native artifact 操作，原源文件保持不变。它没有修改生产 active pointer，不是对运行中的生产模型做就地回滚。

## 15 次 HIA 调用与条件分支

独立读取43条原事件，sequence完整1–43，时间有序。使用已冻结 fixture 的 F32 words 和协议位布局，重新解码已有15次调用的全部参数及返回值；没有载入 ELF、原 harness 或模型。15/15均匹配，六行 winner依次为 `[0,5,0,0,5,0]`，两组标签均为 `[3,3,1]`，因此 child和候选均为0/3。

调用数为 group_begin 2、row_first 6、group_add 6、quality_decide 1、row_finish 0，总计15。最终实际返回 `0000000703000000`，low8=0，rows=3、classes=7，两边correct=0；其含义是合法的“未严格改善”拒绝。

事件顺序核对为：candidate_verified(6) → 全部 HIA 调用(7–36) → quality_decision(37) → restore_branch_selected(38) → restore_dispatched(39) → 原恢复回执(40) → restore_bytes_verified(41) → normal_eof(42) → terminal(43)。分支使用的 ID 与本次 patch receipt 完全一致，并以真实返回的 low8=0 进入；没有把整个非零 packed word 当布尔真，也没有预先调用 restore。

## 资源、身份和失败历史

本次实际记录五项继承限额，harness 后 FSIZE 为 soft16/hard64 MiB、CORE=0/0；旧 parser、binary、config、policy没有修改。AS/CPU继承无限、NOFILE=1024/1048576，均可容纳旧 parser 请求。原 V1 的 EPERM失败独立保留，本次成功不更改其解释。

22项原before/after身份记录逐项完全相同，包括14输入、协议、五主源、旧binary和config。实际读取的 executable SHA仍是 `ac9ff7670a861deb3fe1f88c41df8f3bb0f391c43441c83477f618c8ea350664`；原 source仍为2d6。没有借用正在 CI 的0d1源码或FirstPassage新guard资格。

本次 cgroup memory.max=536870912 B、memory.peak=51920896 B，oom/oom_kill=0，CPU quota100%、实际affinity1。harness wall为0.6957494150847197秒，子进程CPU为0.200664秒。stdio正常EOF后退出0，无强制清理信号、无同config遗留进程。

## 可以与不能据此声称的范围

本结果补齐的是一个真实但有界的控制集成回放。质量数据来自固定历史 CPU 矩阵 `ec608408…` 的三行、七候选，历史TRAIN且已被选择过程访问；本次没有新模型前向、拟合、候选搜索或新收益测量。旧CPU结果与候选/child字节身份在冻结输入和源中被核对。

调度仍由审查过的 Python harness 连接旧 Rust native artifact API 和原 HIA ELF；不能据此改写为新增正式MCP PRICE路由、可信外部质量证明或全流程纯HIA。原 receipt 的 behavior_evaluated=false、production_eligible=false 均保留，没有因外部控制器调用了 HIA 而重写。它也不证明 crash、未知传输结果、并发生产切换或所有失败分支都已验证。

可机读的本次独立只读记录为 `INDEPENDENT_LOG_READBACK.json`（15条原调用与22项身份核对）和 `INDEPENDENT_EXECUTION_READBACK.json`（原生命周期、真实receipt路径与独立H回执交叉核对）。原 HIA 数值资格9489次没有重跑，也没有将15次回放计成新模型评估。
