# R353 初态基线：独立实际保存数据审计

## 结论与精确边界

本次独立审计完成 **18,880 项保存数据检查，全部通过**；计数包含逐文件、逐 word、逐区间端点和逐行接合，不代表 18,880 次新的科学实验。没有导入候选，没有重算神经网络、NDU、P160 非线性核、根、sqrt、优化器、采样或模型，也没有派发 H 或写普通 Git ref。

原实际结果保持：64 个情境比较中 **32 严格正、32 未决**；32 个固定等权分组比较中 **16 严格正、16 未决**。两 arm 都是 r0/r1 的全部 8 个情境严格正，r2/r3 的全部 8 个情境未决。没有严格负或精确零分类。complete 指菜单和证据完成，不是全部方案有收益；adopt 始终为 false。

当前区间确实比较固定提案参数与原 theta0 各自的最优控制值。它没有把原保存 q 点上的分数差冒充最优值差。此结论仍限于冻结的四个公共情境、固定 law/价格/clock/targets 和解析质量系统；不构成自然媒体质量、真实费用优势或新 holdout 结论。

## 不可变输入与全原件范围

| 原件 | bytes | SHA256 / Git blob |
|---|---:|---|
| R353 源包，80 成员 | 2,408,242 | 593b39e98c492643d8c1c5f839b359e033a52611c80ed8905845c8b644bf83ec；blob 8b751a0ae2f314c1f2d8dae80ded13b9dd837362 |
| R353 完整 transfer | 557,836 | fa3d5fa463dd3e33d1f20eadf0cc3fa9268faa0aba8ca831ecf81b41fc9b0570；blob 625a8ebfc3dd590165572c5a790b57f0299384d1 |
| R353 原始 archive | 364,939 | a1ef391d349334736f3dc7220d0fba2c301253f55bf3754e030a62e30f265c51 |
| R353 原始 RESULT | 447,054 | 5c3355b464268170e49432bd1bfd755671214ef2524cf048bc6c4d8edb319b0c |
| R350 原始 saved inputs archive | 3,499,785 | e9bb0fa29f30a173b837eaf84f7900a5a4af939f76a9ecb83cbb54e5375b81bb |
| R350 原始 evidence archive | 921,536 | 9fa3eefd5cf7ad8e6f0b5cf6fca3298eb692c54a24e878e964253dd250d6ec41 |
| 本独立实际审计最终完整 JSON | 1,961,205 | 53e02ef5e95bfb1e64154277c0db4e84d63e50d04876b7f7f934f8fc90bcae17 |

两个 R350 archive 来自已存在同行包 108434d89885a104c7c1c2cea5a4d4d23d0e5772，只恢复其保存原字，没有调用旧科学。分别核完整 164/130 个成员。R353 transfer 的 6 个原页按同一 version、连续 offset、逐页 SHA、EOF 接合，再核 whole SHA 和 Git blob 身份；没有新增远端读取或执行。

新 archive 的 56 个常规成员全部回读：31 件 managed 源与启动记录、24 件输出、独立 ARCHIVE_INDEX。成员原字共 1,911,003 B，tar 展开流 1,966,080 B；gzip CRC/EOF、零尾、唯一安全路径、所有 index pins 全部核对。SOURCE_FREEZE 的 27 件、private source 的 28 件、启动后 managed 的 31 件分开计数；持久 BOOTSTRAP 的 managed 列表排除自身而为 30 件。

源审阅独立报告 SOURCE_PEER_ZH.md 保留于 actual 到达前的原文状态，末尾“待实际审计”是其历史时间范围；本文件补齐该范围。源身份/AST/菜单审计 271 项通过，25 件当前运行 Python 全文阅读和 AST，35 个包成员作全文语义阅读。80 件原字身份全核不扩称 80 件全部新语义阅读。

## 正常云执行与资源接合

真实正常请求为 ndu-initial-baseline-r353-282018-v1，Colab provider job 为 3201315a-f187-4a47-8d3d-dc1dc02bc5c0。原 plan / execution / inspection / collection 全文保留；同一 intent、digest、source SHA、私有输入列表、provider job 均接合。保存收据记录一次 run submission，provider succeeded，最终 COLLECTED，拥有的 kernel/runtime 已正常 released。没有将 router 退出成功单独当科学通过。

三份 private inputs 合计 4,667,898 B，provider attestation 前后原字相等；源码、私有 source、两个原 archive 及全部成员的 before/after metadata 和 SHA 相同。最终 stdout 4,795 B / 0189714957101bd66d51a699b4e59fdc64de6a26d0a0d77ec482f88177970a64，stderr 为空；二流保存 complete。stdout 的 RESULT pin、archive pin、实际 counters、Work、classification 与 archive 原件一致。

内层实际收紧 AS 为 1 GiB，父 process profile 是 16 GiB；CPU soft/hard 550/560 秒，父 wall 600 秒，source 的科学共同绝对期限 480 秒，两 seed 不重置。resource receipt 明确 cgroup_enforced=false，CPU affinity 为一个核，不宣称账户级汇总资源封顶。Python 为 3.13.18，math 是 built-in；完整运行时传递文件闭包明确 false，不能从本次源码身份推成完整环境资格。

原完成 stdout 记录 elapsed_seconds=2.5955128509999668。Work 548,741，两个 seed 各 276,640 / 272,101，分别低于 2M、合计低于 4M，最大整数 327 bits，低于 4096。Work 是冻结逻辑操作计数，不等于硬件指令、实际 MAC、端到端用户成本或分钟账单。

## 调用、theta0 与同一输入

固定菜单全数保存并核对：

| 项目 | 原实际数 |
|---|---:|
| 初态 admission | 2 |
| 初态 interval NN | 8 |
| 新 saved interval forward | 8 |
| 五根 residual 包围 | 40 |
| 只读旧 proposal case | 64 |
| 新情境比较 / 分组比较 | 64 / 32 |
| 新 control solve / root search | 0 / 0 |
| 旧 radial NN/forward 重放 | 0 |
| Torch F/B / 训练 / 采样 / adoption | 0 |

没有把这次 40 个新的残差根包围称为“没有新非线性工作”。sqrt、exp、log、tanh 等原区间核工作仍在原 Work 中；本同行审计只读这些保存结果，不再次执行这些函数。

每 seed 全部 8 个原 proposal 的 80 个初始 words 相同；16 个保存 endpoint 也按逐 word 字节拼接对回原 640 B 文件。独立解码 160 个初态 binary64 words 为 exact Fraction，核 P160 向外端点与完整 parameter binding。8 个新 NN 的 public observation words、14 节点、66 乘积、14 bias、6 trunk tanh、8 sigmoid 和两组 4 输出，以及 parameter/encoding/same-forward binding 全部接合。未从 endpoint 差分重造 theta0，也未构造零半径假 RadialRay。

8 个控制 anchor 都固定为同 seed/context 的旧 joint/r3。原 case/solve 的整个 bytes/SHA、accepted 状态、q、五个根中心、原 forward IDs、law/费用/日期/targets 逐项接合。初态 z 不扣 budget；更换 theta0 只经真实初态 NN 的 z/alpha 端口，固定环境字段逐项一致。完整 q 的 20 个 exact binary64 坐标在 P160 上可精确表示，且非负、四个共享 carry 预算全部满足。

## 支持间隙及比较的独立有理复核

对冻结完整可行集 K，支持函数为

sigma_K(g) = max(max_i gx_i, sum_j max(0,max_i gy_ji))。

审计直接从已保存 q 与 20 维梯度区间的整数端点计算该支持函数和每项 q·g 向外点积，独立核 **72 个完整支持间隙**：8 个新初态和 64 个旧 proposal。没有调用求导或参考 solver。每个最优值区间都精确接为

[value.lower, value.upper + Gamma.upper]。

这是凹性和可行 q 给出的全 K 上界；Gamma.upper 本身可含区间过估计，不能当成实际测得的精确次优差。初态最优控制不要求已由原 proposal 的 q 实现。

40 个保存根的 center 原 word、非正域、residual 的绝对上端、radius 的整数向外除法、root 的端点拼接、正 slope 及最终 outer value 接合全部核对。没有重新评价 H、logcosh、tanh、sqrt 或寻找根；对这些非线性函数的正确性依赖已完整阅读的冻结 kernel 和已执行原过程，不把本审计冒称第二个独立超越函数 oracle。

64 个情境 gain 全部按 proposal.low−initial.high 和 proposal.high−initial.low 重算。32 个 split 将两个固定 context 端点相加、分母变成 2^161；没有浮点平均、任意样本加权或选择更好的情境。全部严格符号、zero_included、分类与汇总一致。ROOT_AUDIT 的 10 行是 2 次 seed_open 和 8 次 case_attempt；40 个根明细在 8 个 case 内，不能把 10 行 trace 误报为只算 10 个根。

## 未决宽度：数据支持什么

对每一行，精确保存恒等式为

Wgain = Wvalue0 + Gamma0.upper + Wvaluep + Gammap.upper。

32 个未决行的最大单项 **全部是初态 value 区间宽度**。初态两项合计占 gain 宽度的 0.999972296746552506 至 0.999995369076930336；该范围是保存整数的精确比值作显示近似，JSON 同时保留完整有理分子分母。Gamma0.upper 占比仅为 0.220666318865677154 至 0.377914978292419946。8 个初态的 value 宽度都大于其 Gamma 上端。

| seed/context | 初态 value 宽度（显示） | Gamma0 上端（显示） |
|---|---:|---:|
| 34101/public_0 | 0.000290675559419 | 0.000176585935444 |
| 34101/public_1 | 0.000252259707344 | 0.000132715267682 |
| 34101/public_2 | 0.000195567132405 | 0.000103271554682 |
| 34101/public_3 | 0.000215598616718 | 0.0000610470019328 |
| 34102/public_0 | 0.000282663799732 | 0.000128723559905 |
| 34102/public_1 | 0.000253871955132 | 0.000123507101500 |
| 34102/public_2 | 0.000254017540905 | 0.000115078039009 |
| 34102/public_3 | 0.000271975518131 | 0.000119633461061 |

这与源码机制一致：以旧 joint/r3 的根中心，计算新 theta0 的 RHS，然后用绝对残差 / 全局正斜率作对称包围。保存 40 个 residual 中 39 个严格正、1 个严格负，没有 root 被上端零截断；这些是已存整数的符号，不是新增求根。完整 40 行在 ROOT_40_SAVED_WIDTHS.json。

更强的保守诊断是：仅在纸面宽度分解中去掉 Gamma0.upper 后，32 个未决保存“可行控制值之差”区间仍全部跨零。该去项不是合法替代最优值证书，也没有写回正式结果；它只说明“全由初态 q 未优化造成”这个解释不成立。当前保存区间不能决定这些真实最优差的正负。不能把 source complete、原 proposal 的正方向或较小半径自动当成初态收益。

新中心方法可作为独立 SOURCE_ONLY 后继：保持 theta0、q、public input、原 64 proposal 区间不变，仅改进同一五根的中心和严格残差包围，然后重新计算同一 full20 gap 上界。当前报告没有计算新中心、新根、新分类或新收益。是否仍需控制优化，要在该后继独立结果后再判断。

## 三次审计器停止与最终修正

没有隐藏不成功的本地审计。保存数据 auditor 共四次调用，前三次因审计器对历史 schema/编码的假设停止，第四次完成；四次都没有科学入口。

1. attempt01：2,262 项后访问 append attempt 的 close_confirmed 触发 KeyError。原源码的 append 关闭状态在独立 cleanup 的 close-trace 行，create 才在 attempt 中。后继同时核 10 次 append/fsync/独立 close 与每行原字长度。
2. attempt02：2,822 项后访问原 V2 case 的可选 original_failure_retained 触发 KeyError。原科学源码按 get() 读取，缺件表示该历史 schema 不含字段；新 receipt 正确保存 null。按同一语义核对并保留原字段缺失，未补造历史失败。
3. attempt03：2,824 项时 fixed_q hash 不等。固定 anchor 元数据的 canonical 文件含末尾换行，runtime 参数/编码 binding 不含换行。policy/center 原数据已经相等；后继只在 anchor 元数据 hash 处加入被原 SHA 明确证明的末换行，runtime binding 保持原算序。

三个原脚本和完整 AUDIT_RESULT、对应工具输出原样保留。没有修改候选 source、输入 archive、实际 case、门限或比较规则；没有因检查停止重新运行任何科学程序。最终 attempt04 首错 null、cleanup 空、13 个逻辑输入前后整 SHA/metadata 相等。

## 交付与限制

ALL_64_CONTEXTS.csv、ALL_32_SPLITS.csv 保留每行精确整数和显示近似；INITIAL_8_BOUNDS.json、ROOT_40_SAVED_WIDTHS.json、WIDTH_DIAGNOSIS.json 给出全部宽度分解。完整 source/read ledger、271 项源检查、18,880 项实际检查、四次 audit 原件、两个原父 archive、R353 source/transfer/archive/56 成员/provider 收据都在完整同行归档内。

既有负面自然输出、静音/均值/bigram/STOP 强基线和 omitted-denominator 的历史训练排序没有被本结论改写。这里完成的是原解析系统的实数网络、固定 law、完整 20D 最优控制值区间与真实 Colab 执行之间的接合；外部质量标定、物理成本、真实生成部署与实际采用仍是另外的任务。
