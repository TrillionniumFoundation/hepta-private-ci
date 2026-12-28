# Portable V1R2 完整原字独立读回

## 结论与实际范围

按 root 明确授权执行的唯一一次本地 **saved-data-only** 读回 exit 0，
stdout 138 B、stderr 0 B，外层 4.252852095 秒，内层 4.131692303 秒；
CPU user/system 3.237051/0.515748 秒，max RSS 27,732 KiB。
126,205 项身份、序列化、结构和保存字段检查通过。这不是另一轮科学实验，
也没有重新求值原模型、forward、DP、梯度、FD、exp/log 或候选 solver。

原科学在 **ROG** 执行，job `1a2ba953e08-49c7-3072`；四份真实 normal 原件
绑定同一 request/key，完整 266/0 B 两流、exit 0、durable/complete，无截断。
不将此前不可用的云资源或 CLI 控制成功记为本次科学在 Colab 运行。

## 全量保全链

23,530,095 B 原 ZIP 的整 SHA 为
`c672fbd4fea4b3e288ef08f8f13a8e4b8eb0bc093028b79aa2117428cd34e91e`。
18 个成员逐件完整 SHA/CRC/EOF、物理 EOCD、清单和原 receipt 均一致。
七运行源和 ENTRY 与已冻结原件一致，实际 SOURCE_BEFORE 与 SOURCE_AFTER
逐字相同；本读回器四源及其全部控制输入在读回前后也一致。

原 RETURNS.bin 为 22,294,597 B。独立读取了 11,084 个完整 frame：
5,537 request、5,537 return、10 snapshot。每个返回的 header 引用精确指向
自己的 request；所有 13,536 个 embedded receipt 由已核 index 恢复原四字段。
19 类 return 数量及实际返回的整数 work counters 均闭合到原声明，不依赖
RESULT 的单一 passed 或总数。

raw payload 总计 13,052,136 B：15,343 个 scalar F64 加 1,616,174 个 vector
F64 词。每个 8 字节原词被覆盖一次，descriptor 无空洞、重叠或额外字节；
所有原词串联 SHA 为
`63fbe58100d88f8330d7fec6ad47d0e2493fd31d23a910281955450db8b308d0`。
66,436 个 Fraction descriptor 保留原分子/分母字符串；只做类型、文本规范和
正分母检查，没有 Fraction 算术。实际保存词无非有限值，negative zero 计数为 0。
tuple/list、dict 键顺序及原字标签在 inert 表示中分开。

record 11083 的全 typed 返回被完整投影，与 103,869 B RESULT 原字相同，
SHA `8d140cf39ccc7da2a2705e94f5c562b2538fdaaa1164be3a9db409ced8418713`；
并与 external RESULT、receipt.result_original_record、store close、完整原 index、
原 typed readback 互相绑定。JSON 比较保留 bool/int 和 F64 signed-zero 区别。

## 交给后续分析的原件

`first_readback_v1/selected/` 保存 11077–11083 的完整 frame、原 header、raw、
独立 inert 表示和公开投影，其中：

| record | 原 label | frame bytes | frame SHA256 |
|---|---|---:|---|
|11078|reference.reachable_alias|18,917|81ff9df7f7aced87eb49624a8611d4f7dd0bd4181a3d9dcd0401a0078284e889|
|11080|reference.exact_rows_context_diagnostic|14,381|808b8d3531e6d5251726b7a5f8fdcc4d9e6e596895f382c0d70037b4c4138869|
|11082|reference.exact_rows_context_diagnostic|14,381|b13e7abfc8c5330938ebf8b9ef09deb1682ca2614d83f6b7ea25fa9657eb2c63|

`SAVED_UPDATES_AND_FD.json` 绑定全部 32 个 update 的完整返回、原 norms 和
clipped_indices；两臂 16 次更新的该索引均为空。最终 115 词完整 F64 原字分别
保存，普通 max(abs(saved_word)) 为 coarse 0.8039526631447892、raw_aware
0.6788385284531104。两份 FD 完整原返回为 record 881、4905，均原字导出。
这不重新验证 gradient/norm/update/FD，也不由“未夹盒”推出优化已经收敛。

## 限定

本次检查认证保存数据的字节、类型、完整性及已声明字段关系；不重新计算原科学
断言。原 context midpoint 仍是诊断量，其保存字段明确不是 strict CE enclosure，
也不是完整 IEEE regret bound。训练收益、别名不可辨识范围及泛化解释由独立分析
报告负责，不能从本 reader 的 PASS 推出。

预先固定本 reader 120 秒绝对墙钟、CPU 100/110 秒、512 MiB AS、32 MiB输出；
实际没有重试。最后 flush 后在原 timer 仍武装时直接 OS exit，未引入解释器
finalizer 的无界宽限。原候选 source/actual/旧失败均未修改。
