# 固定 677d 的 dyadic64 回合控制器：准备合同

最终 SOURCE 88071665c31c0f1c77e2c75dcc09503e9dd40dff（842行/52,681 B/SHA3b4e9e492288d4d59d9b156cdf6ba38e4a9a2d271748810f6a9983616cd55610）；INPUT39a61a89bf5835be5bcf373d5c95eda8e33b10eb（5,951 B）。

1. 本版为独立候选，源从已发布 de75c9f9e154cbeb5fd8e97ad76beeebe0d4df6e（666 行）作 13 组精确替换；旧源码、旧 32 次 rejection 的实际和失败语义均保留。作者只做纯文本/身份/有理数据核，不执行此 842 行源、AST、模型、codec、LP/DP、exp/log、真实随机源、H/CI 或 ref。ROOT 读审后才唯一正常运行本保存数据验证程序。
2. 固定 current checkpoint 为 677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8，floor checkpoint 为 95899eacdca58162927aa969033c0f032a55a12ec72583678ccc5df7b20a9ce2；η=1、原 Q32 payoff、完整 H2、费用、physical chance 和八根先验 1/8 均不变。55-pair 或其它新权重/新 kernel 不在本版，不能直接沿用这里的上下界。
3. 原 11 个 INPUT.files 角色/路径/bytes/SHA/Git 全字不变，另加入冻结概率计划 f5df6204b3589e0f1f4357a424573462fc60afd9（64,042 B）；12 原件合 5,715,574 B。原 archive 的 failed 状态不被改写。整原 ZIP/8树/608 payload/584叶、三科学源身份、64 public/40 feature alias、全部 69 policy 列及原 E/F/32 κ 继承原 21 个数据函数，未导入归档源码或重评分。
4. 数学为 16492c7fcd147b856a7f09e49ee482d397f0349d；独审 8be61c21d9cbd3e64c5d09bd5ad1d1329d42914d。六个非平凡根的完整列顺序 A/B 与原保存 basis 锁定；逐行重新推得可行混合段恰为 [p*,1]。十个单列根不需要新增 word；A 的原四条件品质均过，B 可低于某个 κ，原 per-input 均值约束不改成每 seed 约束。
5. 新 begin(root_public_key,status,word_hi,word_lo) 只消费一个已经完成的、容量受限的源结果，不调用随机源或启动超时监视器。status=0 且两个精确 u32 合法时，以 hi/lo 字典序和预冻 T=ceil(2^64 p*) 比较；1/2/3 分别为报告错误/超时/不完整，及其余 malformed 结果，均在任何动作前选完整 A。未知 root 仍 UNKNOWN；损坏计划仍拒绝，不能凭空选某隐藏 context。
6. begin_signed 只解释同一个 i64 bit pattern，负值有效；越界、bool、字符串等 malformed signed 值按预动作错误选 A。2^64 只在离线精确整数证明/区间长度中出现，运行比较不构造 u64 的 2^64，也不把阈值/字经 float 或 JSON Number 重编码。完整 signed 测试词在 JSON 中作为十进制字符串保存。
7. 新状态只保完整列号、原 public root、stage/first_action 与源结果类别等记录；原 act 函数原字未变。开始选定后整条生成路径不换列，不在节点重复原初混合，不读取 target/context 标签作选择。使用 public_history 或 actor_feature 必须显式选域；原完整观察 key、别名与有限 H2 范围保持。
8. 概率接口假设是：逐接纳公开根，条件于合法成功结果，联合 64-bit 字均匀；给定完整预动作结果及随后已观察历史，原每次 4-bit 动作票保持原条件均匀接口，且每个后来 action-conditional physical chance 核仍为原核。新 word/error 不得复用或关联后续动作票改变其分布；错误状态也不得泄漏未来物理噪声。合成边界验证不会证明这些概率假设。
9. 所有预动作报错均保留。逐根无条件 law 为 (1−ε_c) law_p64 + ε_c law_A，ε_c 可依根，且每根总质量仍 1，不筛掉失败、不重加权 1/8 先验。若平台不能提供上述源契约，可以事前明确不请求它并报告错误而始终取 A；仍需原动作随机票/physical 核和完整生成完成。preaction_source_call_cap 是 0/1 的调用上限，不是已经观察的调用次数；程序本身真实熵源调用为 0。
10. 上述处理只覆盖新增选列源的预动作结果。执行器永不返回、任意硬件故障、动作票失效、生成中途 FAIL 或未知历史不被转换成成功的 A law。中途换列不满足本合同。实际新 source 成本、source 分布、环境完整 forward 与部署结果均为 null/false。
11. verify_and_compile 原字重建原最优混合，compile_dyadic64 再分别重建 p64 和 A 两端全部 45 occupancy、73 完整叶概率、原 E/F、四个 κ、缓存 c−/c+ 以及后验行为化/alias。两个端点的品质可行与线性混合推出所有 ε_c 的原 32 floor；不从少量采样估计该结论。所有品质分数和 κ 使用原 Fraction，不量化或重设。
12. 共享已保存 408 指数区间及原四-log 翻译。以原最优混合成本下端 L>0、每列成本端点、Δ=(1/8)Σ(p'−p*)(c_A^+−c_B^−) 得新 CE 下界 J*_lo−Δ/L；log(1+x)≤x 为解析依据，不新增 log。全错误 A 为费用最坏端点，因为已逐根核 c_A^−>c_B^+。新版并不声称达到原 c− 最优 face，也不另求解 LP。
13. 顶层分别保 p64/全A 的完整成本区间、同一原 baseline CE 上端、严格 gain 界和两类附加费用界。若费用直接扣已量化 payoff，足够 fee<gain−2^-32；若原 payoff 扣费后再 Q32 量化，保守足够 fee<gain−2^-31。两域在任意 ε_c 下均严格容纳每路径附加效用费用≤1/32。这里只证明条件充分界，不把 wall/CPU 直接当效用，也不假设 RNG、错误、等待或查表免费。
14. 部署方须为新增选列与查表的真实全部费用/等待定义并满足该路径上界，同时保证它们不改变原 physical 核、原完成情况或支付口径。程序仅保存 actual_fee=null；其本地核验 CPU/wall 是核验器费用，不是部署 source 成本。若这些条件未验证，不能从本保存 law 报告直接宣布科学采用或部署。
15. 合成验证沿实际所有保存列/观察，对每节点每动作的票区间端点核持久列、终止、状态不修改；对六个阈值核 0/T−1/T/T+1、符号边界与最大字，u32/i64 路由一致。完整 word 域由两个有序半开区间的基数证明，不枚举 2^64 个字，更不用 Monte Carlo。明确错误/malformed 映射 A 与非法 root/行动票/结束后复用/计划篡改拒绝分开。
16. 一次准备执行为单进程标准库保存数据编译。AS256 MiB、CPU soft/hard60/61s、work100s、alarm110s、1CPU、nice≥15、nofile32、FSIZE4MiB，均只收紧继承限额。没有新父进程、cgroup 或 local-tool 外部 timeout 声称；仍用原 3.12.16 绝对解释器与 -I -S -B -u。
17. 原七个输出及单件/总容量不增：CONTROLLER≤2MiB、AUDIT≤512KiB、SYNTHETIC≤128KiB、source≤64KiB，其余各32KiB；sum caps2,916,352B、总接纳4MiB。所有12输入及源/INPUT全程后像原字核同，完整写入与读回后才报告通过。资源失败 UNKNOWN；字段/证据不一致 INVALID_INPUT；不能闭合出版则 UNKNOWN_PUBLICATION_PREFIX，prefix不能代成功。
18. CONTROLLER 输出绑定源/全部保存输入和完整表，但不认证未来环境或随机源；b/quality 只在离线审阅元数据中，不作为新 actor 输入。当前 Python actor 的 115 共享参数并未实现这张表。一般递归 g 的随机化/信息时点仍未等价，本版只在声明的固定 terminal entropic 目标上工作。
19. 准备中早期草稿 ee33212f 后补了64个 malformed signed case的显式记录，b5656c 后将三个计量字段收窄为 call_cap，均无算法/阈值/费用变化且未执行。原 de75 实际、旧有理 face/概率计划、已有误读/负记录均保留；无新结果预填。
