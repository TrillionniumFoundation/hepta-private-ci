# Fresh128 完整原始证据的独立核验

## 结论

独立 checker 对现存全部 1,877 个原文件核验 SHA 与长度，核验通过。所有 128 个世界、55,413 个状态均覆盖；分别核对 KEEP 与固定 0cc 候选的 110,826 条局部价值方程、同数目的 gross 与 fees 方程，以及全部精确 V=G−C 恒等式。未调用原 producer，没有新神经 forward、RN、策略 DP、优化器、世界或随机种子。

peer RESULT SHA 为 9fb83a04d1cb24fa4905b57a05f674bf5452a726505355a888268a8eddf46a35；独立源码 SHA 为 b27a4ad9cdf5b811d80981792e96da1d6b0b51e04f7da2c9262689048ca3a3d9。原候选保持 0ccddbd2fdd970af92edff537dd2fa638122703f6059f85e6da8f1bab0a05b8e。GPI2 的 0a0224 候选未在这里评估或修改。

## 原始候选与事务结果必须分开

| 固定抽样域 | 世界数 | 原始候选正根 | 负根 | 零根 | 原始候选均值增益 | 严重损失根（低于−0.05） | 存在任一负状态的世界 |
|---|---:|---:|---:|---:|---:|---:|---:|
| IID | 64 | 13 | 4 | 47 | +0.0112538299 | 2 | 41 |
| OOD | 64 | 12 | 2 | 50 | +0.0228172653 | 1 | 26 |

全部新图中有 468 个状态的候选价值低于 KEEP。执行器只接受 9 个严格提高根值且所有状态不下降的交易，其余 119 个交易返回原 KEEP 的完整原始字节。接受交易则返回资格验证中固定 0cc 的完整规范化字节。这个结论通过实际 stdout 内的完整 final checkpoint 逐字比较得到，并非只相信返回的 rollback 布尔值。

原始候选的负根与负状态仍完整保留，没有用回滚后的零增益替代。因此不能把“事务门拦住了失败修改”写成“0cc 对新环境普遍安全”，也不能把按完整图验收的事务程序视作一个事先盲选、处处改进的固定模型。

## 实际验证了哪些身份

核验从原 sealed 4096-byte entropy 文件独立重建全部 128 个已有 SHA 种子身份，检查原 16 IID、16 OOD 交替的完整顺序、所有 public schedule 与图的绑定。所有 128 个原生请求的 parent、anchor、147 词固定程序、图 wire、X85 与 state-id 序列都重建并比对。所有 8,256 个 retained-prefix 条目与最终完整结果顺序一致。

全部 native value trace 由保存的有理值独立编码为 signed odd coefficient、i64 exponent 和分层 length-framed SHA，匹配全部 110,826 个原生精确值记录。Python/NumPy 的 owner profile 跨资格、抽样和评估阶段保持同一身份；每一张新图的原生算术 fingerprint 则直接匹配两张原资格交易的 fingerprint。二者是不同 schema，没有混为一个 profile。

神经与 RN 算术没有重新执行；原 H/X/模型及原生输出通过原清单和资格绑定检查。物理特征生成的真实性、现实金融 First-Passage/Reset/Call-Put 语义不是这份核验的证明目标。

## 统计边界

原始均值、极值、事件计数、Hoeffding 区间端点以及 exact-binomial 上界的 80 步精确相邻 grid bracket 全部重新核验。IID 与 OOD 的严重损失概率上界显示值分别约 0.1209887515、0.0956119576。它们不是 1% 尾部认证，也不是部署许可。

这里只证明实际 128 张图各自满足生成阶段的支持界 admission，并核验原统计运算；未证明整个 seed pushforward law 在所有可能输入上的全局支持界，也未证明给定“成功完成”条件下的覆盖率。因此没有把算术 PASS 写成无条件已闭合的 95% 总体保证。OS entropy 独立性和不存在所有历史种子碰撞也不是文件身份核验能够证明的事实。

## 成本与存证范围

一次审计的 waited child CPU 为 4.329610 秒，wall 为 10.371749463 秒，均在冻结的 40 CPU / 60 wall 限额内。外部 owner 在收据写出前额外消耗 0.025677 CPU 秒，单列而未藏入子进程指标。最终 owner 状态为 COMPLETE_PASS_WITHIN_BUDGET，要求子进程 exit0、RESULT 为 PASS、COMPLETE_COST 存在且无 FAILURE。

准备阶段一次 profile schema 只读检查另记 0.003657 CPU 秒；源码 staging 0.001182 CPU 秒；结果打包 0.006843 CPU 秒。更早一次仅 schema-key 的查询没有单列 CPU，不能声称它为零。网络和 LLM 研究成本不在上述子进程时钟内。一次读取打包收据遇到 SSH 连接关闭，随后仅重读同一已成功 job 的日志；没有重启审计或原实验。

完整小型 peer 包 FRESH128_INDEPENDENT_COMPLETE_RAW_EVIDENCE_PEER_20261202_v1.zip 为 126,146 bytes，SHA 658116b790b8058ed909f63429f9acedca04edd8a57b95465f97082a21989477。它保存 checker、协议、结果、成本和原完整清单；原始约 474.7 MB native 大请求/响应仍留在已绑定 AI395 owner，不声称这份小包内含那些大 payload。原图和精确值另有此前完整存证。
