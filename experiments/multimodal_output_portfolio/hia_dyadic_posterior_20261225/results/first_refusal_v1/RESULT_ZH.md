# HIA 二元对称后验：首次资格的真实拒绝记录

本次 `e74d2fe73e964be910208f6a4ae668811f572fe9` / `e16ac49c…` 首次资格完成了源保留、Core 准入、共享 ELF 生成、编码检查和独立原生 lowering 证明。唯一评价请求随后返回 `E_HIA_BUDGET`，阶段为 `context`，原因是 `context total wall budget has expired`。这不是 345 组实际数值评价通过，也不是后验数值反例。

服务的完整原返回、原请求和原 key 都保留，未自动重投。原工作进程已终止，814 字节完整 stdout 只包含这次应用层拒绝；进程 exit 0 表示正常返回拒绝，并不表示研究资格成功。没有返回 measurements 或完整 evaluation cost ledger，因此实际 native/VM 调用计数字段保持未知；目前保留的实际数值返回均为 0 条。不能把缺少账本误写成所有成本为 0。

## 已完成部分

实际 canonical Core 为单函数、3 个 block、56 个 operation，ABI 是两个 `u8` 输入、一个 `u32` 输出。共享 ELF 为 13,720 字节，SHA256 `a10834dea5fee7ebc34e2fa7ef99e2e9939c6a18fe1969a948cc8ca57676a117`。独立 safe-core machine validation 的五项结果依次为 SAT、UNSAT、UNSAT、UNSAT、UNSAT，实际耗时 1.6443245889386162 秒；5 份原 SMT query 已逐 SHA 取回。

该证明的范围是已声明独立 Core/x86/ELF 模型及其假设下的返回、abort、调用者字节、栈和 ABI 保持。它不证明 Python checker 或完整硬件 ISA，也不授予执行或采用权限。Core 自反等价和同实现编码重导出各自保留，未冒充独立 Bayes 定理或实测数值矩阵。

## 时间与成本边界

服务 context manifest 的 sampled 时间为 `2026-12-25T19:39:52.242816+00:00`，首次评价提交于 `2026-12-25T19:43:20.204Z`，差 207.961184 秒。context 最初提交至评价提交相隔 209.646 秒。原预算总墙钟只有 180 秒，包含交互和编排间隔；lowering 结果被观察完成后，至评价提交还有 71.115 秒的回读与编排间隔。不能把这些时间称为后验算子的计算时延。

精确 context 数据库 created_ns、服务端截止点、编译费用和完整费用账本未获得，保持 null。两次只读源码身份核查均在进入 SQL 前拒绝：找到的相邻目录没有匹配实际 worker 身份。它们的原输出完整保存；不以这些目录替代实际服务身份，也未修改服务、凭据、限额或存储。

## 原件与下一修订

26 份原服务 artifact 共 189,874 字节，完整 SHA 校验通过。母档含 334 个 payload 与 1 个 MANIFEST，共 335 个 ZIP 成员，全部成员 SHA 和 CRC 通过；完整原始私有控制信息留在 Library，公开文件仅派生必要结果、来源和时间字段。独立只读对账不执行 HIA、ELF、VM、solver、oracle 或模型。

后续只拟定独立 v2 资源合同：context 总墙钟由 180000 改为 600000 ms；native 30000 ms、1 candidate、345 固定矩阵、源算法与全部 oracle 原字节保持。所有请求使用新的 v2 身份，重新发布并获执行授权前不开始。v1 的失败不会被覆盖、删掉或改写成成功。
