# 160-bit 流式向上聚合：六例实际资格

本组唯一科学运行完成 **6 案例、59 项检查**。H 作业 `1a2a3a279bd-d253-1415f` 实际 succeeded / exit 0，无 timeout 或 cancel；43 B stdout 与 0 B stderr 均 EOF，输出完整、持久且终态已确认。H 直接管理无子进程的 Python；这里没有 Popen / ECHILD 收据，也不虚构这些记录。公开退出投影见 [ACTUAL_EXIT.json](ACTUAL_EXIT.json)。

科学源先于运行发布于 [8ce9c517](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/8ce9c517d40e038d1b3dc01d4ffd086b04ea5521/research/ndu_completion_20261219/streaming_rounding_bound_qualification_20261222)。源冻结 SHA256 为 `b7fcdde04ca45640c47d65e703258f61948882c0fa891aeb3837bf0f79628ba1`；源码、固定输入和本协议选定运行时文件的首末身份一致。选定运行时绑定不等于全操作系统来源闭合。

## 资格范围与保留的负项

| 案例 | 检查数 | 实际范围 |
|---|---:|---|
| S1 | 8 | 网格值、零值与精确聚合 |
| S2 | 10 | 非网格有理数的向上舍入误差 |
| S3 | 12 | 512 行、分块一致性与重复／缺失拒绝 |
| S4 | 6 | 原严格正裕量被保守舍入拒绝的反例 |
| S5 | 8 | 负值、非有理输入、零分母及未知／空行域拒绝 |
| S6 | 15 | 同一组已保存 512 行，各一次原 Fraction 聚合与新聚合 |

全部命名检查保存在 [CHECKS.csv](CHECKS.csv)，六例摘要在 [CASES_SUMMARY.json](CASES_SUMMARY.json)。S4 的原裕量为正、新裕量为负；这项保守误拒仍是结果，不把新界声称为无损接受。S3 的重复、缺失、重叠分块以及 S5 的八项无效输入也全部保留。

固定 $D=2^{160}$。本资格核查逐行向上舍入后 $0\le\bar E-E<1/D$、$0\le\bar Q-Q<1/D$，因而 $T-2/D<\underline T\le T$。新裕量严格为正可以推出原裕量严格为正；反向一般不成立。分块测试是同一算法内部一致性，独立原 Fraction 聚合作为数值参照。

## S6：保存的真实 512 行

S6 使用旧 V2、种子 7103 已保存的同一组行，不重新构造提案、不读 NPZ、不做模型 forward、训练、RNG 或重新评分。原聚合与流式聚合各执行一次，按原方法在前、新方法在后的固定顺序运行。

| 保存窗口 | wall 秒 | CPU 秒 |
|---|---:|---:|
| 原 Fraction 聚合 | 5.294604217 | 5.283544728 |
| 流式向上聚合 | 0.003811709 | 0.003812041 |

这两个窗口共享已解析行，排除解析、独立比较和写出。它们是局部聚合的单次测量，不构成端到端训练或推理加速，也不是多次交错的稳健性能比较。[COSTS.json](COSTS.json) 保留原纳秒字段、全部分阶段窗口和范围。

| S6 保存的精确量 | 原分子位数 | 原分母位数 | 保守分子位数 | 保守分母位数 |
|---|---:|---:|---:|---:|
| 误差均值 E | 1,511,746 | 1,511,801 | 115 | 170 |
| 数值误差均值 Q | 165 | 204 | 121 | 161 |
| 转移裕量 T | 1,511,897 | 1,511,909 | 263 | 275 |

512 行执行 1,024 次向上整除，输入最大整数位数 8,976，累加器最大位数 130。未约分网格分母为 $512D=2^{169}$，其 **bit_length 是 170**，不是 169。T 还包含原提案下界的分母，不能把全部结果都声称为 170 位。

S6 原转移门与保守转移门均为 true，且保存了 E／Q 上界与严格 T 损失界的检查。这只复核一个保存案例的转移门，没有重新运行三种子的完整八项接受门，也不更改旧 V1／V2 失败、V3 接受结果或旧 c_accept。全部大整数及精确差值保存在原 CASES.json；小摘要中的长十六进制只列身份、符号和位数，不以显示近似参与判断。

全资格在 RESULT／MANIFEST 写出前的 wall 为 7.852116459 s、CPU 为 7.800259976 s，已包含 START 与 CASES 写出，MaxRSS 为 53,372 KiB。该窗口与 S6、各阶段相互包含，不能相加。最终文件写出及工具终态由实际 H 退出另行闭合。

## 无损原件与后处理

[Hepta_NDU_Streaming_Bound_Actual_20261222.tar.xz](Hepta_NDU_Streaming_Bound_Actual_20261222.tar.xz) 保存 run_v1 的完整四成员：CASES、RESULT、START、MANIFEST。压缩 1,186,200 B，展开 3,043,813 B，SHA256 为 `f32543d8db079a7df71243fe57a20d4799db7eb87e53162dfbc8ee36432d0ac4`；全部成员逐字回读、原清单及取回后原件身份相同。固定输入 journal 与运行环境没有装入此包，不能把它称为完整离线环境快照。

[ORIGINAL_RESULT.json](ORIGINAL_RESULT.json)、[ORIGINAL_START.json](ORIGINAL_START.json)、[ORIGINAL_MANIFEST.json](ORIGINAL_MANIFEST.json) 均为原字节副本；[SOURCE_PUBLICATION_PUBLIC.json](SOURCE_PUBLICATION_PUBLIC.json) 和 [ARCHIVE_IDENTITY.json](ARCHIVE_IDENTITY.json) 是明确标注的公开派生投影。源发布原收据还包含同批其他理论文件，不扩大本资格的科学范围。

回收阶段一次本地工具回执写入因 ENOSPC 实际 exit 1，留下 0 B 私有部分文件，保持原样；后继新目录保存完整回执与该失败记录。失败影响的是新后处理回执，不是原科学结果。归档、覆盖核查和本公开投影均仅处理已有字节与保存字段，没有第二次数学或模型执行。

