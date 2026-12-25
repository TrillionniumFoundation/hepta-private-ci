# 完整顶点 LP：真实矩阵执行 v2 原始失败记录

用户日期：2026-12-22（America/New_York）。真实 H `1a2a8a6c9c0-d253-1db2b` 返回 **1**；输出完整、持久、终态确认且 stdout/stderr 均 EOF。任务没有超时或被取消。

## 发现与含义

第一组 seed 7103 的 uniform-root 提案在 round 2 的字典消元中触发固定 `returned_fraction_32768_bit_cap`。33504 是被检查后拒绝的位长，不能称为成功返回值的位长。累计完成 711 次 pivot；registered scalar attempted 3607729、returned 3607728，差 1 对应这次拒绝。输入有理数最大 3673 位。

此前完成两次全部 2048 行的扫描、三个字典初始化、两个字典求解；当前活跃行是 512、513、514、515、1024、1034、1037、1048、1065。记录中的近似进展或中间目标不构成全约束解。第一提案没有正常返回，因此独立 checker、8207/9301 的提案、条件严格可行性求解和全部 F64 端点均未执行。

结论保持 **unresolved_incomplete**。没有得到最优性、不可行性、驻点或全局 NDU 改善结论。有限资格 25 项通过与真实矩阵的此失败同时保留；不能以有限例通过覆盖实际资源耗尽。

## 完整原件与费用口径

本目录保存原任务全部 **10 件原件、2374900 字节**，其中两个 gzip 为原二进制流。Root 对每件全文/全字节与原 MANIFEST SHA 一致性完成复核；未另行解压 gzip 重放算术。源码和运行库 BEFORE/AFTER 原件逐字节相同，输出及 cleanup errors 为空。

原 EVENTS 含 713 条事件，RESERVATIONS 含 716 条预留；没有 CHECK_PRODUCTS，因为独立 checker 尚未开始。实际输入读取 16 次、42507432 字节，只有 7103 的完整压缩矩阵被消费；该流解压返回 54484519 字节。另两组 summary 被读入，不把它们写成完整矩阵已求解。全部显式读取（包括元数据/运行库等）153616750 字节。

RESULT 写入前内部 wall 为 224.04702163906768 秒、CPU 为 218207237081 ns；stdout 前内部 wall 为 224.0601991780568 秒。这些窗口不是全 H 延迟或训练吞吐。新增 model、AD 和参数候选均为 0。

## 后继工作

保留原 uniform-root 目标、1536 条 harm 行、512 条 root 行、∞范数盒、半径和原 ε/η。下一版研究数值 proposal 与独立有理数全行验证的分离：只有精确检查支持的严格可行方向才能接原八步 F64 门；有非零原始/对偶 gap 时明确报告界，不能标为 exact optimum。固定上限不因本次失败而被静默提高。

- [RESULT.json](RESULT.json) 与 [MANIFEST.json](MANIFEST.json)
- [第一提案原始失败](S7103_primary_proposal.FAILED.json)
- [实际 H 与读取记录](ACTUAL_H_PUBLIC.json)
- [Root 核对和分类](ROOT_REVIEW.json)
