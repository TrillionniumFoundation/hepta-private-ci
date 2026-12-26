# f916 主分支研究进展：完整差分与本轮工作对齐

固定主分支 `f9163e908418dad64ad150cf0931834086291fb7`，比较基点 `781e41f8f1dcfaf425004649ea9c114b1a8fdeca`。原工件 producer 日期 2026-12-22 原样保存；本轮用户日历仍采用 2026-12-20 America/New_York，不将两个时钟混成同一观察时间。

## 完整性与读取范围

Git compare 的文件清单截在300件，不能拿它当完整审计。本轮另比较完整根树、research两棵直属树、16个变化研究子树和codex-rs唯一变化子树；所有树响应均 truncated=false，得到 **503个变化文件：502新增、1修改、0删除**。唯一代码修改是 `codex-rs/hepta-plasticity/src/parameter_mutation_policy_v1.rs`，增加请求上下界倒置拒绝及相应测试。完整503路径清单和Git blob均保存在 [COMPLETE_CHANGED_PATHS.json](COMPLETE_CHANGED_PATHS.json)。这是路径完整性结论，不声称503文件的全部源码都已逐行审阅。

本轮全文读取489行综合报告，并独立取得/读取关键原结果：Pocket完整父子事件与公开汇总、保存输出proper scores、SCAN同257坐标重算、Q147精确区间见证及去裕量结果、177世界全阈值风险检查、REA接口范围。该工作没有新增模型、梯度或solver，也没有取代上游原执行与私有完整档案。

## 1. Pocket4：已有完整前向，仍然没有首选动作改进

实际父模型和当前子模型各执行72次完整encoder/PRICE/ACT，共144次；216个共同上游tensor逐位相同。旧32条PRICE均为1/32正确，旧40条ACT均为20/40正确，两类全部72行的top1改变数均为0。原对象是已曝光开发数据，不是新时间分割，也不是实际交易收益。CPU342.301082秒、wall182.450743秒，原quality SHA `8cce4fd247f67ea5922bac352a035cf7ad2edbd3cf92e78da81d6b818a3f990e`。

保存输出的后验proper score只重新计算概率诊断。PRICE NLL从2.3527062023降至2.3504296746；ACT NLL从1319.216507降至1317.799023，但ACT Brier仍为0.5，argmax未变。极端logit导致binary64 softmax下溢时，不能据保存概率相同推成真实概率严格相同。

这些结果与本轮ACT40精确半径排除相互补充：完整前向回答“现有子模型做了什么”，精确几何回答“同一小半径内还能不能改变动作”。本轮没有再跑144次模型来复验已存在事件。

来源：[完整父子事件](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/f9163e908418dad64ad150cf0931834086291fb7/research/wsp_pocket72_true_parent_child_full_forward_20261222_0b80)、[保存输出诊断](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/f9163e908418dad64ad150cf0931834086291fb7/research/wsp_pocket72_posthoc_proper_scores_20261222_0b80)。

## 2. 同257坐标训练已经完成

两学习率各300步、同2065条语法监督、八次开发查询按原规则选择，最终学习率.01的step300达到新组合2526/2568、旧任务996/1000。WSP为2563/2568、996/1000，相差37/2568，即约1.441个百分点。另一学习率为2429/2568。原耗时child CPU4836.217588秒、epoch wall2430.629310秒。

这修正旧版本“同257训练尚未完成”的状态。它也不证明端到端等信息优势：历史测试已曝光，684条属于训练/测试交集，查询与语义信息预算不同，原预测和checkpoint数组没有由这份读取事件完整恢复。不能再把历史弱训练全失败作为唯一对照。

来源：[原结果及选择重算](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/f9163e908418dad64ad150cf0931834086291fb7/research/wsp_scan_grammar257_readback_20261222_0b80)。

## 3. 精确负结果的参数域必须保留

Q147教师压缩问题使用原固定方向盒 $\theta_j=\theta_{0,j}+u_jd_j,\ 0\le u_j\le1$。一次独立对偶提案产生23个正乘子；区间有理验证给出正间隙，移去原 $2^{-40}$ 裕量后仍为正，因此连零裕量弱仿射条件也无法在该方向盒内满足。原先的bad_alloc与HiGHS infeasible均保留；真正的排除依据是之后的精确见证。

它排除固定教师与固定方向盒，不排除所有147维修改。实际F64生产者的误差桥仍有明确条件，不能把精确仿射结论升级为所有实际F64 argmax无解。本轮V97的Q147+八槽、原P196中心与固定tau合同不是这个方向盒，不能互相借用无解结论。

本次读取原 `actual/outputs/RESULT.json` 与 `margin_free/outputs/RESULT.json`，没有独立重读CSR或执行dual。后者原字段 `read_bytes=79721`，不照抄综合叙述中不同读取口径的68,072B。完整结果身份见本目录原件；上述精确间隙属于上游已有结果。

来源：[精确区间及去裕量](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/f9163e908418dad64ad150cf0931834086291fb7/research/wsp_q147_interval_farkas_20261222_0b80)。

## 4. Belief49过滤控制器拥有更强的有限域风险性质

原177世界own-law完整PMF上，filtered_Belief49全部通过所有父分布支点的hinge检查；154世界完整分布与父相同，其余23世界不同。有限支点凸性推导把这些检查扩到全部实阈值，再得到相同世界混合权重、全部尾部比例的CVaR不增。其他六个过滤臂均有23或25个世界违反这一更强性质。

这是外部安全mask控制器的风险结果，尚未压缩为49字权重patch，也不保证新的law、未见世界、调用/完成约束或逐步切换。它说明全局NDU选择必须先定义硬约束；若要求逐世界全部尾部风险不增，收益较高的PGD20不能自动进入可行集。

来源：[全阈值原结果](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/f9163e908418dad64ad150cf0931834086291fb7/research/wsp_filtered177_stoploss_order_20261222_0b80)。

## 5. 最新方法与REA接口

本轮再次打开原始论文确认 [FWSP v4](https://arxiv.org/abs/2611.34612v4)、[WSP Toolkit](https://arxiv.org/abs/2612.22773v1)、[Tool Use and Reasoning](https://arxiv.org/abs/2612.27474v1)、[Diagnosis to Repair](https://arxiv.org/abs/2612.14947v1)，并阅读12月18日的 [ASPIRE](https://arxiv.org/html/2612.29914v1) 的固定投影、保护约束、顺序重拟合和实际蒸馏设置。

ASPIRE用冗余响应的解析补偿腾出可编程单元；其局部固定特征二次最优不自动给出端到端NDU最优。多层修改要使用更新后的输入重新拟合，再检查部署精度。论文部分实验包含AdamW蒸馏，不能把全部21项都称为无训练。本轮据此强化可实现性和实际生产者门，没有声称重跑作者21项实验。

REA固定上游 `109cf43c42eaeac8b0001d46fa15977253c31b40` 的模型合同只列静态工件inspect；full读取可绑定全权重身份，但不提供数值推理、改参或质量判断。Hepta的参数patch/restore与真实NDU验收是另行实现的扩展。主分支已有客户端绑定质量拒绝的F32/F64事务；本轮V11则进一步执行新鲜Actor/PMF、独立重聚合及同owner自动inverse，不能把前者描述成不存在，也不能混成同一事件。

来源：[REA源码范围](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/f9163e908418dad64ad150cf0931834086291fb7/research/wsp_rea_scope_readback_20261222_0b80)。
