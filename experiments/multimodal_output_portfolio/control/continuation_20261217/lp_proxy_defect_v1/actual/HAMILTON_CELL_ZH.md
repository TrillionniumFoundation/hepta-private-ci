# 固定 Hamilton cell 的条件命题

本附录不改变任何分配律。N专指原allocator实际用来apportion的整数quota；不能仅凭legacy16名称便把N设为16。p必须是原实现实际消费并归一化的概率，而非未经桥接的real softmax值。

给定p_j>=0、sum p=1，Hamilton定义k_j=floor(Np_j)，余数r_j=Np_j-k_j，m=N-sum k，取m个最大的余数为winner集W。固定k与W的精确cell由以下条件给出：
\[
 k_j\le Np_j<k_j+1,\quad |W|=N-\sum_jk_j,
\]
以及所有i in W、j not in W的
\[
 N(p_i-p_j)\ge k_i-k_j,
\]
但当同余数时原tie规则优先j而不是i，必须将这一对改为严格大于。若原规则优先较小index，则i<j可用>=，i>j必须用>。m=0时跨集比较为空。

证明：第一组保证原floor完全相同；跨集比较保证每个winner在“余数、tie优先级”总序中排在每个nonwinner之前，所以top-m集合正是W。反向同理。因此每个计数k_j+1[i in W]恒定。固定minmass/混合映射也随之保持，不能趁机把它改成另一套概率。

若某候选对全物理catalog中每个节点都保持原实际整数分配，且机会核/STOP拓扑相同，则所有legacy叶概率相同，诊断中的P=sum(p_new-p_old)q_old为0。即使public分区变动，叶概率这一条件结论仍与递归NDU分区效应分开；NDU要另验收。

这些不等式是对p的条件命题，不是当前非线性参数theta路径已满足的证明。参数到state/logit/softmax/F32归一化及tie的语义必须桥接。一个端点通过不证明整条参数射线不曾离开cell；精确落在tie/floor边界也可能没有双侧严格邻域。

可将cell作为未来预定提案生成限制，但它不得成为原科学评价的隐藏新门。跨cell且原96κ/总theta0半径/text/domain等全部通过的实际候选仍是科学合格候选。本轮已冻结功能14请求只检验媒体共享链，没有计算或验证新cell。

## 原实现的精确实例化

已只读 neural_media_tree.py Git ae8ae423f7811f6b896e9da2039fe07a426b9b0f 的 integer_policy。它把实际F32 words经float送入Fraction.from_float，再在legal集合内精确归一化；quota预算为16-len(legal)，余数相同优先较小index，最终每个legal动作再加1。当前全五动作门内N=11，实际count=1+k+winner。故本命题的p应取该精确归一化表示，N取11，而不是把16直接代入。任何legal集合变化仍按原完整动作门另验收，不能沿用这个实例化偷换支持。
