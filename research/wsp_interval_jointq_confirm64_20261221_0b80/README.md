# 区间终点修复与联合 Q：一次性新 64 世界

冻结六臂按同一批 32 IID + 32 OOD 新世界完成。无重抽、无改阈值、无缩测试；机械核验全部通过，四个候选均未通过本轮严格研究质量门。该门不是用户原始 NDU 目标；生产 NDU 未获验证。

- robust_A：两律对 E6 均 3 正根 / 0 负根、0 负状态，但 IID 全零收益；两律仍各 10 根低于 R3。
- joint_C：learned 48 正根 / 0 负根，independent 46 正根 / 2 负根；两负根均在 OOD。
- C 的平均根收益相对 E6 提高 0.1269054026 / 0.1265231483，同时两律各 21 根 CVaR95 比 E6 差、23 根比 R3 差。
- C 增加了构图、exact DP、策略表容量；这不是同容量权重编辑优于 BP 的结论。
- 57,622 次完整 Actor，64 次 C maxDP，768 次完整二元兑现 PMF，108,023 个合法 Bellman Q 见证。
- 正式运行 28.95074 child CPU 秒、29.140594162 wall 秒；所有阶段各执行一次。

完整方法、两律/IID/OOD、根调用、费用、first-hit 和每调用 break-even 见 [Hepta_Interval_Endpoint_JointQ_Confirm64_20261221_0b80_ZH.md](Hepta_Interval_Endpoint_JointQ_Confirm64_20261221_0b80_ZH.md)。DISPLAY_SUMMARY.json 仅用浮点作显示，判定与原始全状态/PMF 保留 exact Fraction。

## 冻结与数据身份

FRESH_PROTOCOL_FROZEN.json 的 SHA256 是 `a714c7bbd11135c36fcad90563dea62dd31924fabb58b5aac2b9ebd34a31b203`。排除完整 4304 条旧签名；一次生成 131072 B 熵 tape，64 proposals、384 choices，0 历史冲突、0 批内重复；新历史恰为 4368。全部 public 与两律图保存后才第一次 Actor，运行前后数值库 profile 完整相同。

原 wrapper 和仅历史常量修改 diff 均保留。研究门、候选逻辑、区间置信参数未使用本次输出调节。

## 完整证据

[Hepta_Interval_Endpoint_JointQ_Confirm64_20261221_0b80.private.zip](https://chatgpt.com/library?file_id=libfile_fde3_f-aaab500ec55c81918b29fd082597a27b_8da960a3c0b48191a74898256d846263&account_id=personal)：21,623,124 B，SHA256 `360598408e5a1cdff01e97eb2cb732018da15f0035178656a32ed8c1a3a77382`，3,797 个逻辑文件、2,720 个去重对象，全部原字恢复核验。

[Hepta_Six_Arm_Complete_Cost_Risk_Supplement_20261221_0b80.private.zip](https://chatgpt.com/library?file_id=libfile_fde3_f-f48cd710acc881918a756ac2f0ffb065_8da960a3c0b48191a74898256d846263&account_id=personal)：1,627,857 B，SHA256 `133a1831503c1a99a8555cf0a3faa747a4ce19cc3a7e6ca9a989aee994501ce6`。保存两阶段完整 rational 聚合、逐根费用/风险 CSV、报告、聚合源码与格式化失败记录。没有新 Actor/DP。

LIBRARY_RECEIPT.json 固定保存身份、版本与原字摘要。完整包包括所有固定输入、熵和签名链、公开/隐藏评价 world、全部 Actor forward、候选、C 最优见证、完整支付 PMF、全状态价值、运行日志与身份记录。

## 复现边界

官方 Library materialize 后，运行 unpack_bundle.py 验包或恢复到不存在的新目录。恢复包已经包含正式输出，不应覆盖重跑。要只复现候选及评价，另复制输入闭包及已保存 generation/actor，排除 candidate/evaluation 和原运行输出，然后在相同数值环境中依序调用 `fresh_budget_entry.py construct <新目录>`、`fresh_budget_entry.py evaluate <新目录>`；外层须保留 CPU 900s / wall 1200s / 2GiB 预算。此路径没有新 Actor，也不重画 tape。

要重新运行两个 Actor，必须另立重放记录，从已保存 ALL_GRAPHS_BEFORE_ACTOR 开始，去掉旧 actor、动态两个 input manifest 和 ACTOR_COMPLETION_BOUNDARY，再运行冻结 fresh_actor；不能调用 run_fresh 重画世界后仍叫原确认。不同 Python/NumPy/原生库或依赖路径要登记新 epoch，不能默称逐位相同。

LLM token、传输、未来执行次数及外部价格未形成完整经济账；实际 CPU/调用/费用分别报告，不把未知项当零，不宣称净经济收益或生产选中。
