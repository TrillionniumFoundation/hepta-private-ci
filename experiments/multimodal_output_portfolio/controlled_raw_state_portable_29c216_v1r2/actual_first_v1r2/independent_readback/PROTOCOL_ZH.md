# Portable V1R2 原件独立只读验收 V1

本入口只读取既有 ROG 作业 `1a2ba953e08-49c7-3072` 的原件。它不导入
producer 的 records、model、experiment、exact_oracle 或 solver；不调用 H、
模型、DP、forward、reverse、梯度、FD、exp/log 或其它科学函数。四个新模块仅
使用标准库和本包的 inert decoder。原候选和原科学输出保持不变。

## 固定输入与一次运行

原科学 ZIP 为 23,530,095 B，SHA256
`c672fbd4fea4b3e288ef08f8f13a8e4b8eb0bc093028b79aa2117428cd34e91e`。
固定 source MF 为 `d1af10f8189fbb926662fc2531e655091a427411e1146154ff5cee508c80eaf2`。
绑定还包括真实正常 request/start/status/logs、receipt、完整 public RESULT、
七运行模块 manifest、完整 entry。BINDING 中每项原件有 bytes/SHA；新 reader
四份源码在运行前固定，运行后再次逐字核验。归档路径仅用 `--archive` 指定；
原 size/SHA 不随路径变化。

唯一输出目录 create-only。一个进程，120 秒绝对墙钟、CPU soft/hard 100/110 秒、
512 MiB AS、每文件及累计结果 32 MiB。墙钟从入口开始，仅 arm 一次；到期
`os._exit(124)`，不经异常 unwind 或 ZIP finalizer。成功/普通失败均在原 timer
仍武装时 flush 后直接 OS exit。超时仅保留已经 fsync 的真实前缀，禁止自动重试。
外层只捕获完整 stdout/stderr/exit，不重新执行 reader；外层 130 秒为进程回收上限。

## 完整检查

1. 全 ZIP SHA、18 成员清单、每件 SHA/CRC/EOF、EOCD 物理 EOF、原文件边界。
2. 全部 11,084 帧：每帧完整 SHA、16 字节长度头、原 UTF8 header、raw payload、
   所有 F64 descriptor 的精确无重叠覆盖。所有 raw 8 字节读作位模式；Fraction
   仅检查原分子/分母文本规范、正分母，不作 Fraction 算术或 DP。
3. 5,537 请求与 5,537 返回顺序配对；每个返回绑定其原 request；10 snapshot；
   全部 earlier receipts 均由已验 index 恢复原四字段，不以摘要替代原数据。
4. 19 类返回次数、返回中的整数工作计数及请求分类对完整冻结矩阵；576 词/21 节点
   forward、115 词梯度、32 owner update、两次 FD 的保存 ABI。这里只核原字段和
   身份；不重新验证数值方程、优化步骤或 FD 容差。
5. record 11083 全 typed 值投影与整个 RESULT 原字相同；再绑定 receipt、store close、
   typed readback、source before/after、原 normal 两流。JSON 比较保留 bool/int
   区别与 binary64 signed zero。

## 提取与含义

原返回 11078/11080/11082 连同各自 request、最终 11083 保存完整 frame/header/raw、
独立 inert 表示和公开 JSON 投影。原所有 32 update 与两份 FD 也完整复制；汇总
norms/clipped_indices、最终115词原字/SHA，并仅对最终保存词作 max(abs(x)) 比较。
不重算 norms、gradient、step、FD、DP 或收益。

所有帧生成独立读取索引。最终 PASS 只表示此保存数据验收范围通过；不把原
context midpoint 当作严格 CE 区间，不认证完整 IEEE 图、regret 或泛化结果。
原科学 5,537 calls 与本次 reader 的检查数、文件数分别列出。本次新增科学调用为零。
