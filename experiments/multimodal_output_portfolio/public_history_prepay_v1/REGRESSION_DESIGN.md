# 下一有限参考/源码回归的预声明设计

全部为设计与手算，actual=null；本包没有 RUN 文件，没有执行下列断言。Root 如需数值参考，会独立冻结一次入口。以下不调用已 consumed 的18/201/585或其它旧参考。

## R1：随机预付 + 后续服务的早/晚披露

输入、真实费用、服务一 tick、两个等质量 worlds 严格按 PROOF_ZH.md §7。检查整个递归及独立分数真值：

- A post continuation=-8/5，B post continuation=-24/7。
- Late 的 tick1 StillPending 分支先保留 B 来源，再接2 tick prepay+1 tick service；root=-68/21。
- Early 是真实 t0 公开标签，E=1即时分支后再等待；root=-152/49。
- Early−Late=20/147；平均时间替代=-32/9，逐世界 flow 后平均错误地复现 Early。
- 两输入的(Dpre,fee,gross)联合表逐项相同，只有公开事件序列不同。
- fee只在 terminal net 扣一次；另保存每分支final C与Done fee0。
- E2是声明数学 profile，不能写入canonical P0一tick期望。

这是新组合例的手工推导，未数值执行。另一位同行仅纯符号核了这四分数及gap，未运行入口。

## R2：同公开 key 的隐藏行不能独立选动作

独立数学表，E1/fee0/同一公开 key，两个等质量隐藏行；action a 的终值(-1,-3)，action b为(-3,-1)。每个合法公开固定/随机动作的最佳均值=-2；按隐藏行各自选 action 会得到-1，但该选择器不公开可测。

准备器必须把两个隐藏行保在一个公共组，不能用private_next_state、sample_id或source行序造独立 decision。若原协议真实先公开行标签，则那是另一个事件模型，-1可以合法，但不与未披露模型混同。此例只审选择器边界，不声称当前committed evaluator实现自由max。

## R3：零 tick 不增加指数、不删除历史

同 tick 内次序：prepay确认fee1 → service start → 输出/ACK完成，原terminal gross=-2。累计C=1，正确零tick值=-3。

- 原 transport duration0 对精确-3应给identity；不得补造一tick。在R1的E2数学profile下，补一tick会变成-24/7；这个数不是canonical P0一tick的native期待，原transport的非零tick必须按其真实P尺度另核。
- 费用再扣一次得-4，是明确错误；预付后的Done fee必须0。
- 时间ordinal不同的公开事件不能只按tick/C合并，fee事件与后续输出phase都保留。
- 原V1/Cohort Complete.duration0应继续拒绝；新profile通过自己的完整事件准备器接，不改变旧测试期待。
- raw ns仍可正且有实际work；固定floor量子未改变。若agent看到rawns或其它进度，必须新绑定公开history，不能用audit-only声明遮盖。
- 同tick循环/ordinal回退、tick回退、越deadline与超事件数各自拒绝，不能无限做“免费”即时步骤。

## R4：来源、费用、失败和同账户的有区分力源码测试

这些是下一实现的测试清单，不是本次已实现用例：

1. 完整原trace跨3个age仅有一个sample/evidence；分组保留原indices，mass守恒；child重复/丢失/foreign source/zero-mass division拒绝。
2. 相同age但不同已公开mark或fee不能alias；相同mark隐藏行仍合组；分组最终比较canonical公共bytes，不只比较digest。
3. 有实际prepay return后clock/account失败：payment与journal Measured前缀保留，不能变Unknown或零支付；尚未返回的pending副作用按原Unknown边界保留。
4. 发布mark已有实际return后账户失败：保留内容、delivery/clock前缀；不生成completed trace。没有真实delivery能力只留audit，不admit部分观察profile。
5. callback中真实panic且被测试catch：原in_flight/Unwound、首错、counter/global spent镜像与partialoutput保留；再次进入不收费、不重执行，不能增加生产pub故障钩子。
6. foreign Arc、public报告篡改、第二次prepare、从detached receipt导入value、raw clock/P setter、重复payment receipt、重开Execute reservation均拒绝。
7. bounded容量/fee/clock/身份拒绝发生在provider前时无provider调用；已准入provider真实返回保留后再拒绝，不能回滚实际支付。
8. zero positive gap与原duration0数值路径接通；正gap若无任何中间观察可按semigroup拆段，若有Still/Mark则不能跳过。
9. 只有严格符合原Cohort suffix合同才调用其原prepare/partition/evaluate；OtherSignals/未知费用/未知终态仍不可包装成原Cohort。
10. 已知common Plan前缀从原ledger读入一次；若缺共同决策clock或原pending不能构造“全局Stop/Refine value”。

正式实现时把R4按真实API拆成有限有意义测试，并先给出调用数/读写/预费上界；不新增模拟成功provider宣称真实物理law。原200M/cancel/deadline约束保留，预算耗尽是可保留的真实拒绝，不用增帽让正例通过。
