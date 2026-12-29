# 末步支配与无目标上界：独立源码/数学审阅

结论：SOURCE_ONLY_MATHEMATICAL_ACCEPT_NO_KNOWN_DEFECT。未执行模型、候选、科学参考、H 或 Colab；未修改自然实验 V3。

原证明 b020a2e9d9d8b4d729060d94eb04feb74b3ee641 已全文审阅：10220 B / SHA256 81b1435ef5a091397f5628ce73312aa484287e4de7a5dac5dc6225b1b3775aea。最终证明 ed11c5faa61f1265aeb7ae886c5a24172b7f5988 为 10536 B / SHA256 970e4720e248f6b6acdc76ce11dc1c856ba669941df149437d01a65f1426b530。独立全文取回确认：最终版本只新增下述混合批次说明，删除原文为空，其余原字不变。

## 逐式结论

1. 由原 feature_loss 的隐藏三模态平均及新 s=768e，拼接残差目标确实为 L(r)=||r||²/(3+||r||²)。梯度范数 6ρ/(3+ρ²)² 的导数为 18(1−ρ²)/(3+ρ²)³，最大在 ρ=1，恰为 3/8。线段积分给全局上界，径向局部差商证明常数最小。谱范数或经认证 Frobenius 上界给出的单模态预测差界正确；范数和状态差计算本身仍要计费。
2. 对 κ≥0、v∈[-4,0]，Φ'κ=16exp(κ)/[4+(1−exp(κ))v]²∈[exp(−κ),exp(κ)]，且 Φκ(v)−v=(exp(κ)−1)v(4+v)/denominator≤0。全部比较值在该区间的前提不可省略。
3. 原模型 blob 440f9e61fc361c7fbbea7e62c03d90b62a0df59d 的 refine 只改变选中模态 state；decode 的每个 readout 仅读自己的 state。末步 observed refinement 因而不改任一 hidden 输出，g_o=g−c，Q_STOP−Q_o≥c>0。此前一步不能同样删，因为后续 rates 明确读取 joint state。结论不读取 hidden target。
4. 公开固定映射将 observed-refinement 概率整块移到 STOP，保持其它质量。末步增益等于 π_obs(Q_STOP−Q_obs)，至少 cπ_obs。根概率不变时，经 Φ 的导数下界得到根增益至少 cΣ_a α_a exp(−κ_a)β_a；相同时钟时为 c exp(−κ)p_dom。有限 logits 的严格正概率属于理想实数 profile；浮点下溢、saved-data 重建误差不由该定理自动认证。
5. 有效 Q 中将该动作 Q 改为 STOP 的 Q 后，softmax 局部梯度 π_j(Q_eff_j−V_tilde) 正确。共享 θ 的总导数仍要带 DQ、前级 Dπ 和可学习 clock 的 Dκ。概率折叠进入单纯形边界；它是新增公开映射，不能说原有限 softmax 参数族一定已包含它。
6. 对正确公共 cohort，该结论逐世界成立并可在共同条件 law 下聚合；它不证明原 paired-example 经验目标与条件 NDU 相同。真实反馈、不同目标分布、更新其它 hidden decoder、负费或不同终值域都需重新审定。

## 17 路径与真实 batch 计数

最终新增说明正确且必要：17 是每请求计数。原 natural B8 中混合 observed 模态；若仅在各末步分支中删除对应的行，其它行仍需执行同一 Linear，整个 batch 的 Linear 调用数仍可能 118。不能仅凭 21→17 直接写成 118→98。实际减少的矩阵行数、MAC、调度和重排开销须在新实现中各自核算。

对相同参数、相同原结果做 saved-data 概率折叠没有节省已经执行的原 21 路径工作。后续训练/因果执行/稀疏枚举须另立 source freeze 和计数合同；当前自然实验保持原样。

审阅依据为以上两份 proof 原件、固定 ref 6bb85878… 的完整原模型，以及 natural V3 fe705ef47e7cc9512872ecf3961af6e5826e88e5 内 objective/evaluation/config 源。这里提供源码与数学结论，不把旧作者或 Root 的任何实际运行记为本 peer 的新执行。
