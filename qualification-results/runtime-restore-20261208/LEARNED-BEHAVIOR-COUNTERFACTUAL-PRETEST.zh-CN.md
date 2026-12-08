# 首次行为记录：同特征、同一个原随机字的常量 head 对照

状态：PRETEST。仅源码及纯规则测试，未执行 Rust gate、模型、程序、训练或随机抽样。V1 当前消费者仍只接受 gen2 的完整 root/trained 两祖先，未将 gen3 接入或提升为 qualified policy。

真实 cold 消费者已经核对完整 authored root 的零 weights/bias 与固定归一化，其两项输出因此均为 0.5。该基线使用本次缓存特征对应的同一完整公开候选对、同一公开 evidence SHA／candidate ID tie 规则和预先冻结的 3×2^30／2^30／0 质量；不额外 forward、dot、抽样或执行程序。新 head 的分数不同但排序未变时，两份 μ 完全相同，记录 `behavior_distribution_changed=false` 和 TV=0。

描述性 proposal/sample 新 schema v2 完整保留两份三动作 Q32 质量，精确记录 `total_variation_q32 = Σ|μ_new_raw − μ_authored_raw|/2`、分母 2^32，以及同一个原 u32 在基线 CDF 下的反事实动作和概率。排序反转时 TV=1/2，但只有原字落在 [2^30,3×2^30) 时两种动作才不同。反事实不执行，也不构成收益证据。

原始 OS 返回完成后，即使后来 current/归档门拒绝，DRAW-RETURN 也保留这项纯解释或其错误。完整原始字、两个分布和完整 proposal 仍进入签名 Decision 的 semantic source，不能通过失败重抽或事后重排选择规则。源代码／规则摘要自然更新，尚无实际 behavior 记录被改写。

新增纯规则回归覆盖分数变化但排序不变、排序反转、CDF 两端和边界同字选择，以及拒绝将非 0.5 的作者声明冒作常量基线。未运行这些测试。实际 policy 是否使用，需要后续真实 Decision/FinalUse/程序；是否改善，需要独立新结果和同预算对照；是否 qualified，仍由原正式门禁判断。
