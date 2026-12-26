# V41：实际177世界比较、当前Pocket4及NDU原生验收推导

日期：2026-12-20，America/New_York。本版保留所有负结果、已曝光范围、原拒绝与资源成本，不将执行完成等同质量通过。

## 实际结果

固定R3、单轮native的唯一RN32末点、Adam1000步唯一末点，在同一新AI MAX Python/NumPy profile上完成177世界、76,984状态、230,952次完整Actor、1,062次精确DP。Fresh6未读，没有新训练或候选选择。

| 固定stratum | 世界 | native根（两law相同） | native状态退化：独立/learned | Adam根：独立 | Adam根：learned |
| --- | ---: | --- | --- | --- | --- |
| old33_old | 1 | 0/1/0 | 2/2 | 0/1/0 | 0/1/0 |
| old33_train | 16 | 1/13/2 | 49/49 | 3/5/8 | 4/5/7 |
| old33_validation | 16 | 0/16/0 | 12/12 | 2/7/7 | 2/7/7 |
| fresh5_exposed16_iid | 8 | 0/8/0 | 13/13 | 0/1/7 | 0/1/7 |
| fresh5_exposed16_ood | 8 | 0/8/0 | 0/0 | 1/3/4 | 1/3/4 |
| exposed128_iid | 64 | 5/58/1 | 61/63 | 12/20/32 | 13/20/31 |
| exposed128_ood | 64 | 2/62/0 | 14/14 | 4/40/20 | 4/40/20 |

根列顺序为改善/相同/退化，相对R3。两类law不是独立世界样本，不跨strata任意平均。native与Adam均未过完整价值与结构门；旧原46686拒绝保留。旧验证根全部不变仍有12个native状态退化；已曝光OOD根无退化仍有14个状态退化。

wait4子CPU16.565444秒、wall53.186834827秒、RSS110,964KiB；父总CPU1.137624秒、wall54.659519844秒。原规划/训练成本另列，评价耗时不替代构造成本比较。

完整父记录2,895件/100,946,952B及ZIP36,971,638B。root已逐字核对完整RESULT、PROCESS、两summary、ENTRY及外部terminal；全部raw的跨主机/Library保全仍由独立回执确认，不能据小摘要声称已经独立复查全部原字。

## Pocket4当前观测

20:55纽约：114完成、2失败、0运行/准入；训练资源门报告HOST_FULL_MEMORY_PSI_PRESSURE。当前采集段84次SOCKET_CONNECT_FAILED、0QUOTE。完整9,988B适配器SHA94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0与此前一致；219,353B清单SHA4e394fc98e2cce78629ca38f024b403f9fbcf236f5c521167a1dd6861e0ca6a9。只读，没有新增模型调用、编辑、训练、交易或服务操作。

资源阻塞和行情缺失不是权重缺陷的证据；旧11月5日NO_FORWARD_TRIAL不作当前绩效。完整当前汇总在pocket4/PUBLIC_SUMMARY.json，私有原始状态另保全。

## 数学与源码

- theory/保留固定评价law与部署law的精确修正、非线性有限DAG割线推导及完整v1到v2差异。
- 新dyadic证明给出有限F64整数格上界、2,112位局部差/forcing、4,224位乘积及可能4,225位乘积差边界。一般Fraction不能先舍入后借此宣称精确验收。
- 现有owner已支持编辑、验证和失败inverse；inverse输出恢复artifact，不修改live incumbent。原绑定为7 Rust源加Cargo.lock共8项。
- 新原46686消费者源码已推[0663223](https://github.com/TrillionniumFoundation/hepta-runtime/commit/0663223ca357517b67bb16e555f9dfb84a711b31)，8文件129,197B完整回读。source-only，尚未集成/编译/新owner资格；原实现和历史inverse保持。
- 累计八轮原生原实际189次、CPU27.681356秒，46条内域违规，KKT=false/R4=true。18件源/元数据见[9b44eff](https://github.com/TrillionniumFoundation/hepta-runtime/commit/9b44effdde2fc586e5a385bd6a744210514f47da)。重连后旧临时执行目录不可见；独立复现会明确记录重复189成本，不能称恢复原件。新RN32/原46686仍未运行。

## 复核文件

- fixed177/STRATIFIED_VALUE_SUMMARY.json：全部七分层、三种配对、两law、根和状态正零负及精确有理统计。
- fixed177/ORIGINAL49_PREDICATES_DIAGNOSTIC.json：全部原谓词，含R3自身未满足新目标的事实。
- fixed177/ROOT_PUBLIC_ACTUAL_SUMMARY.json：完整模型身份、真实工作量、实际wait4、原件SHA与外部terminal。
- review/：原177静审、迁移独立审阅、root最终准入、原owner和新消费者源码复核。
- native_cumulative8/：原RESULT/POSTCHECK/PROCESS和18文件Git回读；不替代遗失的完整大原件。
- literature/：WISP/CoreTab/ToolUseReasoning官方来源复查。WISP代码仍Coming soon；文献报告未写成本地复现。
- MANIFEST.json：本版所有发布文件完整字节身份，不自包含。

## 仍需闭合

新八轮端点原字持久留存和一次RN32/原门；实际退化根与内部状态的因果归因；有效的新共享Q/B/表示权重；真实own-law与未见环境质量；HIA新验收core及原46686消费者版本资格；完整原生Actor；Pocket4实时输入、资源准入与独立未来窗口。当前没有全面质量/速度优势或全blocker闭合结论。

本版主报告为../wsp_current_checkpoint_study_20261218_6016/Hepta_Weight_Space_Programming_Research_20261218_ZH.md，当前状态以其第十一节与本README为准。历史V35–V40段落作为历史观察保留。
