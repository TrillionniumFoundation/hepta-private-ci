# 单次 memory generator / 32 条件均值底线：独立协议窄审

1. 完整读取合同 57144c88db846b1fc1b88b9adf3b9eea3acf04af（52 行）、32 floor 9f25a11a0e0d1a8afb095de0cc92a9ab815aa225（5,042 B）和角色表 66a8e5b6fdd84e7d68ccdd1c06cc014d503eae6d（335 行）。本合同数学与身份范围无静态阻断；它仍是新协议，W/P/manifest/validation actual 尚未冻结或未完成时不能派发。
2. 独立正常取回 Q3 outer 62b4b1713c48fec333d6b2676cfb58632d576945、functional 77f0837a265e896a08afca5a69b6f1e3e5ccad30、当前 train interval 8fcc8747fb770b9c3d81c0d84b9bff93a71ce841 及 codec 1e6ede5207f0a41ab642e5d551460e025e1b5f97。八树名称/size/SHA 与 floor、角色表和 outer 逐项相同；32 个有理 κ 均在 [0,1]，八个 text κ 精确为 1。
3. 本轮没有重新读取八树全部叶正文来独立重算 32 个均值；floor 文件的 7,041 条作者核不计入本人记录。后继 W 在 propose 前必须从 fresh baseline 精确重算32均值并逐项等于冻结表，连同 raw/head/state/count/quality 和当前 interval 对照，才满足下述命题前提。

## 准确的有限改善命题

4. 固定八个训练初态等权 1/8、各自原输入/目标、H2、公开 history 可测策略规则、两点创新原 chance law、原合法整数 count 菜单，以及原 quality 和费用口径。对模型 j∈{0,1}，每个 context 的完整叶 count n_j,i,l≥0 且总和1024，q_j,i,l,m∈[0,1]；FAIL 的概率及原失败支付不能删除或重新归一化。
5. 令 Q_j,i,m=Σ_l n_j,i,l q_j,i,l,m/1024，κ_i,m=Q_0,i,m；R_j 为原 composite-quality 减原 depth fee，FAIL 则原固定失败净值。J_j=−log[(1/8)Σ_i E_j(exp(−R_j)|i)] 是固定 η=1 的完整有限混合 NDU。计算 CE 和各 Q 时必须使用该候选同一个完整 law；old/new law 本身可以不同。
6. 若全部32项 Q_1,i,m≥κ_i,m，且原严格区间门 L_1−U_0>2^-32 成立，则所有声明的32个条件均值非降，且 J_1>J_0。这里 L/U 是各自实际 Q32-payoff law 的严格区间，不是浮点点估计。
7. 证明：原 codec.q32 逐 payoff 检查 |R−Rhat|≤2^-33。固定 law 的 entropic CE 对 payoff sup-norm 为1-Lipschitz：Rhat−ε≤R≤Rhat+ε 的指数正序给 CE(Rhat)−ε≤CE(R)≤CE(Rhat)+ε。因此 J_1−J_0≥L_1−U_0−2^-32>0。质量结论直接由冻结 κ 和精确有理比较成立，不需要假设 soft loss 是真实 CE 的梯度。
8. 等权总体下每条 signed 行为 E[1{C=i}(q_m−κ_i,m)]=(Σ_l n_i,l q_i,l,m−1024κ_i,m)/8192。故可直接复用已审 207d4df036ed1f119b5d8920f4e9edd77f19e043 的32行解释；离线验收不要求 actor 读取 context ID，也不能用一个 pooled 四维均值替代这些行。
9. 该命题是有限训练域上的可行改善，不证明每个 context 的 CE 提高、每叶质量提高、fixed-uniform μ 非降、E[G] 非降、共享 NN 可达或自然总体改善。尤其 min 跨模态聚合受联合相关性影响，不能由四个边际均值单独推出 joint quality 改善。全局严格 CE 是独立必要验收条件。
10. 同费用指原10/15/19 over64及FAIL支付；离线搜索/反向传播 CPU 不在原 J 中。不能把数学 CE 改善说成含所有物理成本的资源净收益，也不能扩展为一般 g_y/g_z 控制验证。

## 饱和文本、旧门与当前基线

11. text κ=1 时，合格候选有 Σ_l n_l(1−q_l)=0。各项非负，故每个正概率叶 n_l>0 都须 q_text=1；不能加浮点容差绕过。原文本 edit-distance 指标在有效目标下得分1意味着解码文本匹配目标。零 count 路径不由这条平均约束证明；如果所有73叶均正，结论才扩展到所有canonical叶。
12. 当前原 uniform text reference 也为1，且 quality≤1，所以历史 strict-all-B 的文本严格增量不可能为正。new_law_floor_pass 可以允许等号；它与 legacy_B_pass、legacy_CE_and_B_pass、new_protocol_commit 必须分别保存。新 COMMIT 不回写旧 HOLD，也不称旧 B 通过。
13. baseline 必须是当前 retained Q3 functional 6d982f3218a6da6edd5dc5d185b3fd4f2d3aa05f74a6b5d64e25d139dca6c664、weights 95899eacdca58162927aa969033c0f032a55a12ec72583678ccc5df7b20a9ce2、text-initial-memory-v1 及 interval 8fcc8747fb770b9c3d81c0d84b9bff93a71ce841；不是早先 ef11/current-h 模型或它的 interval。
14. 新 M fc39ac08d7fadf8fcb9d11e5c3ab8cb710e2ca7c 改训练路由但 inference 定义原字未改。完整 source hash 已变，必须显式记录实际执行模块和旧 baseline 功能身份映射；不能只凭权重相同冒称整个 functional identity 相同。HOLD 保原完整 accepted weights/source/route tuple。
15. 固定115个φ词不会固定 candidate 的 h、连续概率或整数 counts；generator 变化后必须 fresh 重建所有分支，并用其自身新 count law 对32行及 CE 同时验收。repair 的 R8 是相对 post-soft，不是相对 incumbent 的总提案距离界。

## W 接线待审的具体条件

16. 已审 M/591 验证的前置完成条件保留：正常 succeeded/完整18件/对应 source、input、结果必须真实到达；角色表目前 null 没有被猜填。模型/梯度独审见 53df8bde249a5c0a688b09a050caf01669bcc97e；不能将它当实际验证成功。
17. W 必须只调用一次 generator_only=True、factorized=False、text_route="text-initial-memory-v1" 的真实 propose；保1/8软步、4CPU/8wall repair与有限fallback，不追加第二学习率/候选/920扫描。
18. baseline八树、candidate八树必须 fresh forward/emit/decode；原完整73叶及76payload保留，源、目标、runtime、policy460B、当前floor与interval全绑定。先冻结单次决定，再创建 retained model-facing dev 数据并重建八个dev树。完整 dev 旧身份可以为完整性提前哈希，但不得把其值用于 loss/repair/floor/候选选择。
19. 被反复观察的 dev 是后验审计，不是独立确认集；本次32约束不覆盖 dev、不保证 dev CE 或质量非降。不能从本次契约排除整个研究过程的适应性选择偏差。
20. 24实际树给1,824头/codec，单soft cohort608头，repair至多48头，总上限2,480；该固定日程尚须 W/P 实码和输出表审阅。600s/1GiB/原96MiB封顶不自动保证完成，合同中的cap分配不是实际RSS或已冻结namespace。
21. 这是单步命题。若以后多步仍沿首次固定κ，只能说始终在该可行域，不能说每一步32均值都较最新incumbent非降；要主张后者必须每步按声明规则重绑最新floor。本文不追加任何新轮次。
22. 独立检查 853ddcd10ba7da8564db5c4259575c862fd84214 共72条全部成立，含正常原字身份、BigInt有理域及手推量词；没有候选/模型/codec/interval/solver/AST/H/ref 执行。后续 W/P 源级结论仍 pending，待作者一次冻结后集中独审。
